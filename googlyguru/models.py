"""Small client for Nebius Token Factory. Every model call's errors and retries are handled here.

E1xx errors are retried, E2xx are not. Logs hold the code, model, attempt and time, nothing else.
"""

import asyncio
import base64
import datetime
import email.utils
import json
import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Self

import httpx

BASE_URL = "https://api.tokenfactory.nebius.com/v1"

# The MCP server turns on INFO logging, which would print a line for every model request.
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


def fast_model() -> str:
    return os.getenv("FAST_MODEL") or "nvidia/Nemotron-3_5-Lightning"


def vision_model() -> str:
    return os.getenv("VISION_MODEL") or "nvidia/Nemotron-3.5-Super-VL"


def umpire_model() -> str:
    return os.getenv("UMPIRE_MODEL") or "openai/gpt-oss-120b"


RETRIES = 3
BACKOFF = (0.5, 1.0, 2.0)  # seconds before each retry, unless the server says how long
ATTEMPT_TIMEOUT = 8.0
TOTAL_TIMEOUT = 25.0
MIN_ATTEMPT = 1.0  # a retry is not started with less than this left of the total

_UNREACHABLE = "The model took too long or could not be reached."
_UNCLEAR = "No clear answer came through."
_SETUP = "The game has a setup problem on our side."
_BUDGET = "The game has used up its model budget for now. Please try again later."

# code: (what the log and a developer see, what the person playing sees)
ERRORS = {
    "E101": ("timeout", _UNREACHABLE),
    "E102": ("connection error", _UNREACHABLE),
    "E103": ("rate limit", "The model is very busy right now."),
    "E104": ("server error", _UNREACHABLE),
    "E105": ("empty reply", _UNCLEAR),
    "E106": ("reply cut off", _UNCLEAR),
    "E107": ("invalid JSON or schema", _UNCLEAR),
    "E108": ("leaked reasoning or prompt wording", _UNCLEAR),
    "E201": ("bad or missing key", _SETUP),
    "E202": ("bad request or unknown model", _SETUP),
    "E203": ("daily token cap", _BUDGET),
    "E204": ("out of credit", _BUDGET),
}

_spent: dict[datetime.date, int] = {}  # tokens by day, across every client in this process


class ModelError(Exception):
    def __init__(self, code: str, detail: str = "", retry_after: float | None = None) -> None:
        super().__init__(f"{code} {detail or ERRORS[code][0]}")
        self.code, self.retry_after = code, retry_after

    @property
    def retry(self) -> bool:
        return self.code.startswith("E1")

    @property
    def plain(self) -> str:
        return ERRORS[self.code][1]


def _retry_after(value: str | None) -> float | None:
    """The header is either seconds or a date."""
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            when = email.utils.parsedate_to_datetime(value)
            return max(0.0, when.timestamp() - time.time())
        except ValueError:
            return None


def _http_error(response: httpx.Response) -> ModelError:
    status, body = response.status_code, response.text.lower()  # the body is never kept
    if status == 402 or (status in (403, 429) and ("credit" in body or "balance" in body)):
        code = "E204"
    elif status == 429 and ("daily" in body or "per day" in body):
        code = "E203"
    elif status == 429:
        code = "E103"
    elif status in (401, 403):
        code = "E201"
    elif status == 408:
        code = "E101"
    elif status >= 500:
        code = "E104"
    else:
        code = "E202"
    wait = _retry_after(response.headers.get("retry-after")) if code == "E103" else None
    return ModelError(code, f"HTTP {status}", wait)


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, other: "Usage") -> None:
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] | None  # None if the model did not send a JSON object
    raw: str = ""  # what it did send, kept only then


@dataclass
class Reply:
    text: str
    tool_calls: list[ToolCall]
    message: dict[str, Any]  # assistant message, to append to the history
    usage: Usage
    finish_reason: str = ""
    reasoned: bool = False  # reasoning came back; it is never kept


def _tool_call(call: dict[str, Any]) -> ToolCall:
    """Bad arguments are the agent's doing, not a failed request, so they do not raise."""
    name, raw = call["function"]["name"], call["function"]["arguments"] or "{}"
    try:
        arguments = json.loads(raw)
    except (TypeError, ValueError):
        arguments = None
    if isinstance(arguments, dict):
        return ToolCall(call["id"], name, arguments)
    return ToolCall(call["id"], name, None, str(raw))


class TokenFactory:
    def __init__(
        self, api_key: str | None = None, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        key = api_key or os.getenv("NEBIUS_API_KEY")
        if not key:
            raise ModelError("E201", "NEBIUS_API_KEY is not set")
        self.usage = Usage()  # total across all calls made by this client
        self._http = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"Authorization": f"Bearer {key}"},
            timeout=60,
            transport=transport,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._http.aclose()

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.TimeoutException:
            raise ModelError("E101") from None
        except httpx.HTTPError:
            raise ModelError("E102") from None
        if not response.is_success:
            raise _http_error(response)
        try:
            return response.json()
        except ValueError:
            raise ModelError("E104", "the response is not JSON") from None

    async def list_models(self) -> list[str]:
        data = await self._request("GET", "/models")
        return sorted(model["id"] for model in data["data"])

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1024,
        response_format: dict[str, str] | None = None,
        reasoning_effort: str | None = None,
        read: Callable[[Reply], Any] | None = None,
        seen: Callable[[Reply], None] | None = None,
        attempt_timeout: float | None = None,
    ) -> Any:
        """One model call, retried as its errors allow.

        `read` checks and converts the reply, raising ModelError to reject it. Without it the
        Reply is returned. `seen` is shown every reply, good or bad, for the live check script.
        """
        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if tools:
            body["tools"] = tools
        if response_format:
            body["response_format"] = response_format
        if reasoning_effort:
            body["reasoning_effort"] = reasoning_effort

        start = time.monotonic()
        for attempt in range(1, RETRIES + 2):
            began = time.monotonic()
            try:
                cap = int(os.getenv("DAILY_TOKEN_CAP") or 0)
                if cap and _spent.get(datetime.date.today(), 0) >= cap:
                    raise ModelError("E203")
                limit = min(attempt_timeout or ATTEMPT_TIMEOUT, start + TOTAL_TIMEOUT - began)
                async with asyncio.timeout(limit):
                    reply = await self._once(body)
                if seen:
                    seen(reply)
                if reply.finish_reason == "length":
                    raise ModelError("E106")
                if not reply.text.strip() and not reply.tool_calls:
                    raise ModelError("E105")
                return read(reply) if read else reply
            except (ModelError, TimeoutError) as caught:
                error = caught if isinstance(caught, ModelError) else ModelError("E101")
            now = time.monotonic()
            logger.warning(
                "model call failed code=%s model=%s attempt=%d time=%.1fs",
                error.code, model, attempt, now - began,
            )
            if not error.retry or attempt > RETRIES:
                break
            wait = BACKOFF[attempt - 1] if error.retry_after is None else error.retry_after
            if start + TOTAL_TIMEOUT - now - wait < MIN_ATTEMPT:
                break
            await asyncio.sleep(wait)
        raise error

    async def _once(self, body: dict[str, Any]) -> Reply:
        data = await self._request("POST", "/chat/completions", json=body)

        counts = data.get("usage") or {}
        usage = Usage(counts.get("prompt_tokens", 0), counts.get("completion_tokens", 0))
        self.usage.add(usage)  # spent even if the reply turns out to be unusable
        today = datetime.date.today()
        _spent[today] = _spent.get(today, 0) + usage.total_tokens
        try:
            choice = data["choices"][0]
            message = choice["message"]
            sent = message.get("tool_calls") or []
            calls = [_tool_call(call) for call in sent]
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ModelError("E105", f"bad chat reply: {type(error).__name__}") from None

        history = {"role": "assistant", "content": message.get("content") or ""}
        if calls:
            # The API may refuse a history holding bad JSON, so those are sent back as {}.
            history["tool_calls"] = [
                entry if call.arguments is not None
                else {**entry, "function": {**entry["function"], "arguments": "{}"}}
                for entry, call in zip(sent, calls, strict=True)
            ]
        finish = choice.get("finish_reason") or ""
        reasoned = bool(message.get("reasoning_content") or message.get("reasoning"))
        return Reply(history["content"], calls, history, usage, finish, reasoned)

    async def describe_image(
        self,
        image: bytes,
        prompt: str,
        mime: str = "image/png",
        model: str | None = None,
    ) -> Reply:
        url = f"data:{mime};base64,{base64.b64encode(image).decode('ascii')}"
        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": url}},
        ]
        return await self.chat(model or vision_model(), [{"role": "user", "content": content}])
