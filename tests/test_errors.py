"""Every error code, from a fake server."""

import asyncio
import logging
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from googlyguru import models, solver
from googlyguru.models import ModelError, TokenFactory
from googlyguru.solver import ModelSolver, read_reply, scripted_reply
from googlyguru.umpire import Case, ModelUmpire

GOOD = scripted_reply("Restart it.", "router restart")
Handler = Callable[[httpx.Request], Any]


def chat_body(content: str = GOOD, finish: str = "stop") -> dict:
    return {
        "choices": [{"message": {"content": content}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3},
    }


def answering(status: int = 200, body: dict | None = None, **headers: str) -> Handler:
    return lambda request: httpx.Response(status, json=body or chat_body(), headers=headers)


def raising(error: type[httpx.HTTPError]) -> Handler:
    def handle(request: httpx.Request) -> httpx.Response:
        raise error("secret detail", request=request)

    return handle


def call(*handlers: Handler) -> tuple[Any, list[int], TokenFactory]:
    """The result or error of one call, the server answering with each handler in turn."""
    attempts: list[int] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        handler = handlers[min(len(attempts), len(handlers) - 1)]
        attempts.append(1)
        result = handler(request)
        return await result if asyncio.iscoroutine(result) else result

    client = TokenFactory("secret-key", httpx.MockTransport(handle))
    messages = [{"role": "user", "content": "my private words"}]
    try:
        result = asyncio.run(client.chat("m", messages, read=read_reply))
    except ModelError as error:
        result = error
    return result, attempts, client


async def hang(request: httpx.Request) -> httpx.Response:
    await asyncio.sleep(5)
    return httpx.Response(200, json=chat_body())


@pytest.mark.parametrize(
    "handler, code",
    [
        (hang, "E101"),
        (raising(httpx.ReadTimeout), "E101"),
        (raising(httpx.ConnectError), "E102"),
        (answering(429), "E103"),
        (answering(500), "E104"),
        (answering(503), "E104"),
        (answering(body=chat_body("")), "E105"),
        (answering(body={"choices": []}), "E105"),
        (answering(body=chat_body(finish="length")), "E106"),
        (answering(body=chat_body(GOOD + "]}")), "E107"),
        (answering(body=chat_body("<think>hm</think>" + GOOD)), "E108"),
    ],
)
def test_retried_three_times(
    handler: Handler,
    code: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(models, "ATTEMPT_TIMEOUT", 0.01)
    with caplog.at_level(logging.WARNING):
        error, attempts, _ = call(handler)
    assert (error.code, len(attempts)) == (code, 4)
    lines = [r.getMessage() for r in caplog.records if r.name == "googlyguru.models"]
    assert len(lines) == 4
    assert lines[3].startswith(f"model call failed code={code} model=m attempt=4 time=")
    for private in ("secret", "private words"):
        assert private not in caplog.text
    assert code not in error.plain


@pytest.mark.parametrize(
    "handler, code",
    [
        (answering(401), "E201"),
        (answering(403), "E201"),
        (answering(400), "E202"),
        (answering(404), "E202"),
        (answering(429, {"detail": "daily token limit reached"}), "E203"),
        (answering(402), "E204"),
        (answering(429, {"detail": "insufficient balance"}), "E204"),
    ],
)
def test_not_retried(handler: Handler, code: str) -> None:
    error, attempts, _ = call(handler)
    assert (error.code, len(attempts)) == (code, 1)
    assert code not in error.plain


def test_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)
    with pytest.raises(ModelError) as error:
        TokenFactory()
    assert error.value.code == "E201"


def test_our_daily_cap_stops_the_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DAILY_TOKEN_CAP", "10")
    assert call(answering())[0].text == "Restart it."
    error, attempts, _ = call(answering())
    assert (error.code, attempts) == ("E203", [])


def test_every_attempt_counts_toward_usage() -> None:
    answer, attempts, client = call(answering(body=chat_body("nope")), answering())
    assert answer.text == "Restart it."
    assert (len(attempts), client.usage.total_tokens) == (2, 20)


def test_retry_after_is_honoured(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []

    async def sleep(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr(models.asyncio, "sleep", sleep)
    answer, _, _ = call(answering(429, **{"retry-after": "3"}), answering())
    assert (answer.text, waits) == ("Restart it.", [3.0])


def test_a_wait_past_the_total_gives_up_at_once() -> None:
    error, attempts, _ = call(answering(429, **{"retry-after": "60"}))
    assert (error.code, len(attempts)) == ("E103", 1)


def test_the_total_time_stops_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(models, "ATTEMPT_TIMEOUT", 0.2)
    monkeypatch.setattr(models, "TOTAL_TIMEOUT", 0.5)
    monkeypatch.setattr(models, "MIN_ATTEMPT", 0.15)  # 0.1 s is left after the second attempt
    error, attempts, _ = call(hang)
    assert (error.code, len(attempts)) == ("E101", 2)


def test_the_solver_gets_less_time_per_attempt_than_the_umpire(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (solver.ATTEMPT_TIMEOUT, models.ATTEMPT_TIMEOUT, models.TOTAL_TIMEOUT) == (5, 8, 25)
    limits: list[float] = []
    timeout = asyncio.timeout

    def noting(seconds: float) -> asyncio.Timeout:
        limits.append(seconds)
        return timeout(seconds)

    monkeypatch.setattr(models.asyncio, "timeout", noting)
    ruled = '{"call": "dot", "practical": false, "funky": false, "reason": "Nothing to try."}'
    for content, ask in (
        (GOOD, lambda client: ModelSolver(client, "m").next([])),
        (ruled, lambda client: ModelUmpire(client).judge(Case("p", [], "step", "r", False))),
    ):
        client = TokenFactory("k", httpx.MockTransport(answering(body=chat_body(content))))
        asyncio.run(ask(client))
    assert limits == [5, 8]
