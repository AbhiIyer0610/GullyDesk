"""A model reply is shown only if it is exactly the JSON asked for."""

import asyncio
import json

import httpx
import pytest

from googlyguru.engine import Match, play
from googlyguru.events import Event, EventLog
from googlyguru.models import ModelError, TokenFactory
from googlyguru.solver import SYSTEM_PROMPT, ModelSolver, parse_answer, scripted_reply
from googlyguru.umpire import ScriptedUmpire

THOUGHT = "Okay, the user says Wi-Fi is down. I should think about what to try first, maybe"
GOOD = scripted_reply("Restart the router.", "router restart")


def fake(*choices: tuple[str, str]) -> tuple[TokenFactory, list[dict]]:
    """A client answering with each (content, finish_reason) in turn, always with reasoning."""
    sent: list[dict] = []
    left = iter(choices)

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        content, finish = next(left)
        message = {"content": content, "reasoning_content": THOUGHT}
        return httpx.Response(200, json={"choices": [{"message": message, "finish_reason": finish}]})

    return TokenFactory("test-key", httpx.MockTransport(answer)), sent


def play_until_fixed(client: TokenFactory) -> list[Event]:
    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        task = asyncio.create_task(play(match, lambda name: ModelSolver(client, "m"), ScriptedUmpire()))
        while not task.done():
            await asyncio.sleep(0)
            if match.waiting:
                match.offer(match.turn, 4 if match.waiting == "rating" else ("fixed", ""))
        return match.log.events

    return asyncio.run(go())


@pytest.mark.parametrize(
    "content, finish",
    [
        (THOUGHT, "length"),
        (THOUGHT, "stop"),
        (f"<think>{THOUGHT}</think>{GOOD}", "stop"),
        (GOOD, "length"),
        (GOOD[:30], "stop"),
        ("", "stop"),
        ("[1]", "stop"),
        (scripted_reply("Hi", kind="thought"), "stop"),
        (scripted_reply("  "), "stop"),
        (json.dumps({"kind": "step", "text": "Hi"}), "stop"),
        (json.dumps({**json.loads(GOOD), "actions": ["Unplug it."]}), "stop"),
        (scripted_reply("You are the Solver, so restart."), "stop"),
        (scripted_reply(SYSTEM_PROMPT.splitlines()[-1]), "stop"),
    ],
)
def test_a_bad_reply_is_never_shown(content: str, finish: str) -> None:
    client, sent = fake(*[(content, finish)] * 4, (GOOD, "stop"))
    events = play_until_fixed(client)
    types = [e.type for e in events]
    assert len(sent) == 5  # three retries, then a drinks break, then Try again
    assert sent[4] == sent[0]
    assert types.count("dead_ball") == 1
    assert [(e.ball, e.data["text"]) for e in events if e.type == "reply"] == [
        (1, "Restart the router.")
    ]
    assert "the user says" not in json.dumps([e.data for e in events])


def test_an_actions_list_is_retried_not_dropped() -> None:
    extra = json.dumps({**json.loads(GOOD), "actions": ["Unplug it."]})
    with pytest.raises(ModelError) as error:
        parse_answer(extra)
    assert error.value.code == "E107"
    client, sent = fake((extra, "stop"), (GOOD, "stop"))
    assert "dead_ball" not in [e.type for e in play_until_fixed(client)]
    assert len(sent) == 2
    assert 'every instruction inside "text"' in sent[0]["messages"][0]["content"]


def test_a_retry_can_save_the_ball() -> None:
    client, _ = fake((THOUGHT, "length"), (GOOD, "stop"))
    assert "dead_ball" not in [e.type for e in play_until_fixed(client)]


def test_thinking_is_off_and_reasoning_is_dropped() -> None:
    client, sent = fake((GOOD, "stop"))
    reply = asyncio.run(client.chat("m", []))
    assert sent[0]["chat_template_kwargs"] == {"enable_thinking": False}
    assert reply.reasoned and THOUGHT not in repr(reply)


def test_a_code_fence_is_allowed_and_errors_quote_nothing() -> None:
    assert parse_answer(f"```json\n{GOOD}\n```").text == "Restart the router."
    with pytest.raises(ModelError) as error:
        parse_answer(THOUGHT)
    assert error.value.code == "E107" and "Wi-Fi" not in str(error.value)
