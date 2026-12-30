"""Small client for Nebius Token Factory (SPEC section 12)."""

import base64
import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Self

import httpx

BASE_URL = "https://api.tokenfactory.nebius.com/v1"

# The MCP server turns on INFO logging, which would print a line for every model request.
logging.getLogger("httpx").setLevel(logging.WARNING)


def fast_model() -> str:
    """Batter and commentators."""
    return os.getenv("FAST_MODEL") or "nvidia/Nemotron-3_5-Lightning"


def vision_model() -> str:
    """Photo reader, coach and takeover."""
    return os.getenv("VISION_MODEL") or "nvidia/Nemotron-3.5-Super-VL"


PHOTO_PROMPT = (
    "This is the product photo attached to a support ticket. Report the item's physical "
    "condition and any visible damage in two sentences. Do not comment on image style."
)


class ModelError(Exception):
    pass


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
            raise ModelError("NEBIUS_API_KEY is not set")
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
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            raise ModelError(f"{path}: HTTP {status}: {error.response.text[:300]}") from error
        except (httpx.HTTPError, ValueError) as error:
            raise ModelError(f"{path}: {type(error).__name__}") from error

    async def list_models(self) -> list[str]:
        data = await self._request("GET", "/models")
        return sorted(model["id"] for model in data["data"])

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1024,
    ) -> Reply:
        body: dict[str, Any] = {"model": model, "messages": messages, "max_tokens": max_tokens}
        if tools:
            body["tools"] = tools
        data = await self._request("POST", "/chat/completions", json=body)

        counts = data.get("usage") or {}
        usage = Usage(counts.get("prompt_tokens", 0), counts.get("completion_tokens", 0))
        self.usage.add(usage)  # spent even if the reply turns out to be unusable
        try:
            message = data["choices"][0]["message"]
            sent = message.get("tool_calls") or []
            calls = [_tool_call(call) for call in sent]
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ModelError(f"bad chat reply: {type(error).__name__}") from error

        history = {"role": "assistant", "content": message.get("content") or ""}
        if calls:
            # The API may refuse a history holding bad JSON, so those are sent back as {}.
            history["tool_calls"] = [
                entry if call.arguments is not None
                else {**entry, "function": {**entry["function"], "arguments": "{}"}}
                for entry, call in zip(sent, calls, strict=True)
            ]
        return Reply(history["content"], calls, history, usage)

    async def describe_image(
        self,
        image: bytes,
        prompt: str = PHOTO_PROMPT,
        mime: str = "image/png",
        model: str | None = None,
    ) -> Reply:
        url = f"data:{mime};base64,{base64.b64encode(image).decode('ascii')}"
        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": url}},
        ]
        return await self.chat(model or vision_model(), [{"role": "user", "content": content}])
