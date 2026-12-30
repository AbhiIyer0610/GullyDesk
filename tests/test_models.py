import asyncio
import json

import httpx
import pytest

from googlyguru.models import ModelError, TokenFactory


def client(status: int, body: dict) -> TokenFactory:
    transport = httpx.MockTransport(lambda request: httpx.Response(status, json=body))
    return TokenFactory("test-key", transport)


def test_tool_call_and_usage() -> None:
    call = {"id": "c1", "function": {"name": "get_order", "arguments": json.dumps({"id": 1})}}
    body = {
        "choices": [{"message": {"content": None, "tool_calls": [call]}}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3},
    }
    factory = client(200, body)
    reply = asyncio.run(factory.chat("m", [], tools=[{}]))
    assert reply.tool_calls[0].arguments == {"id": 1}
    assert reply.message["tool_calls"] == [call]
    assert factory.usage.total_tokens == 10


@pytest.mark.parametrize("status, body", [(500, {}), (200, {"choices": []})])
def test_failures_raise_model_error(status: int, body: dict) -> None:
    with pytest.raises(ModelError):
        asyncio.run(client(status, body).chat("m", []))


@pytest.mark.parametrize("sent", ["{oops", "[1]", "null", '"101"'])
def test_bad_arguments_are_no_error(sent: str) -> None:
    good = {"id": "c1", "function": {"name": "get_order", "arguments": "{}"}}
    bad = {"id": "c2", "function": {"name": "read_ticket", "arguments": sent}}
    body = {"choices": [{"message": {"tool_calls": [good, bad]}}]}
    reply = asyncio.run(client(200, body).chat("m", []))
    assert [(c.arguments, c.raw) for c in reply.tool_calls] == [({}, ""), (None, sent)]
    fixed = {"id": "c2", "function": {"name": "read_ticket", "arguments": "{}"}}
    assert reply.message["tool_calls"] == [good, fixed]
