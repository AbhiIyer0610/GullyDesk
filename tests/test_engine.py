import asyncio

import pytest

from googlyguru import engine
from googlyguru.engine import Match, play
from googlyguru.events import Event, EventLog
from googlyguru.solver import ScriptedSolver

STEPS = [f"1. Step {n}." for n in range(1, 9)]
ANSWER = ("answer", "Still the same.")


def run(replies: list[str], answers: list[tuple[str, str]], stars: int = 4) -> list[Event]:
    """Play one innings, giving `answers` in turn and then the rating."""

    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        task = asyncio.create_task(
            play(match, lambda name: ScriptedSolver(replies), toss=lambda names: names[1])
        )
        given = iter(answers)
        while not task.done():
            await asyncio.sleep(0)
            if match.waiting == "rating":
                assert match.offer(match.turn, stars)
                assert not match.offer(match.turn, stars)  # double tap
            elif match.waiting:
                assert not match.offer(match.turn - 1, ANSWER)  # stale tap
                assert match.offer(match.turn, next(given))
        await task
        return match.log.events

    return asyncio.run(go())


def of(events: list[Event], type: str) -> list[Event]:
    return [event for event in events if event.type == type]


def test_toss_and_six_balls_then_rating() -> None:
    events = run(STEPS, [ANSWER] * 6)
    assert of(events, "toss")[0].data == {"solver": "Super VL"}
    assert [e.ball for e in of(events, "reply")] == [1, 2, 3, 4, 5, 6]
    assert [(e.type, e.data) for e in events[-2:]] == [
        ("innings_end", {"reason": "balls"}),
        ("rating", {"stars": 4}),
    ]


def test_its_fixed_ends_the_over() -> None:
    events = run(STEPS, [ANSWER, ("fixed", "")])
    assert len(of(events, "reply")) == 2
    assert of(events, "innings_end")[0].data == {"reason": "fixed"}


def test_second_didnt_work_ends_the_over() -> None:
    events = run(STEPS, [("didnt_work", ""), ANSWER, ("didnt_work", "")])
    assert len(of(events, "reply")) == 3
    assert of(events, "innings_end")[0].data == {"reason": "didnt_work"}


def test_two_questions_use_no_ball_and_a_third_is_a_dot() -> None:
    replies = ["Question: Which phone?", "Is it on Wi-Fi?", "Question: Since when?", *STEPS]
    events = run(replies, [ANSWER] * 8)
    assert [(e.ball, e.data["text"]) for e in of(events, "third_umpire")] == [
        (1, "Which phone?"),
        (1, "Is it on Wi-Fi?"),
    ]
    balls = of(events, "reply")
    assert balls[0].data == {"text": "Since when?", "dot": True}
    assert [e.ball for e in balls] == [1, 2, 3, 4, 5, 6]


class Failing(ScriptedSolver):
    async def next(self, messages: list) -> str:
        reply = await super().next(messages)
        if reply == "fail":
            raise RuntimeError("model down")
        return reply


@pytest.mark.parametrize(
    "replies, dead, reason",
    [(["fail", *STEPS], 0, "fixed"), (["fail"] * 2 + STEPS, 1, "fixed"),
     (["fail"] * 6, 3, "errors")],
)
def test_one_retry_then_dead_ball(replies: list[str], dead: int, reason: str) -> None:
    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        task = asyncio.create_task(play(match, lambda name: Failing(replies)))
        while not task.done():
            await asyncio.sleep(0)
            if match.waiting:
                match.offer(match.turn, 3 if match.waiting == "rating" else ("fixed", ""))
        return match.log.events

    events = asyncio.run(go())
    assert len(of(events, "dead_ball")) == dead
    assert of(events, "innings_end")[0].data == {"reason": reason}


def test_no_reply_abandons_the_match(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "REPLY_TIMEOUT", 0.01)

    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        await play(match, lambda name: ScriptedSolver(STEPS))
        return match.log.events

    assert asyncio.run(go())[-1].data == {"reason": "abandoned"}
