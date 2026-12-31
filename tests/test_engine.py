import asyncio

import pytest

from googlyguru import engine
from googlyguru.engine import Match, play
from googlyguru.events import Event, EventLog
from googlyguru.models import ModelError
from googlyguru.solver import ScriptedSolver
from googlyguru.solver import scripted_reply as reply

STEPS = [reply(f"1. Step {n}.") for n in range(1, 9)]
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
    asked = ["Which phone?", "Is it on Wi-Fi?", "Since when?"]
    replies = [*(reply(q, kind="question") for q in asked), *STEPS]
    events = run(replies, [ANSWER] * 8)
    assert [(e.ball, e.data["text"]) for e in of(events, "third_umpire")] == [
        (1, "Which phone?"),
        (1, "Is it on Wi-Fi?"),
    ]
    balls = of(events, "reply")
    assert balls[0].data == {"text": "Since when?", "dot": True, "search": None}
    assert [e.ball for e in balls] == [1, 2, 3, 4, 5, 6]


class Failing(ScriptedSolver):
    async def next(self, messages: list) -> str:
        answer = await super().next(messages)
        if answer.text == "fail":
            raise ModelError("E104")
        return answer


@pytest.mark.parametrize(
    "replies, dead, reason",
    [([reply("fail"), *STEPS], 1, "fixed"), ([reply("fail")] * 6, 3, "errors")],
)
def test_a_failed_call_is_a_dead_ball(replies: list[str], dead: int, reason: str) -> None:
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
    assert all("E1" not in e.data["message"] for e in of(events, "dead_ball"))
    assert all(e.ball == 1 for e in of(events, "dead_ball") + of(events, "reply"))
    assert of(events, "innings_end")[0].data == {"reason": reason}


def test_no_reply_abandons_the_match(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "REPLY_TIMEOUT", 0.01)

    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        await play(match, lambda name: ScriptedSolver(STEPS))
        return match.log.events

    assert asyncio.run(go())[-1].data == {"reason": "abandoned"}


def test_a_step_carries_a_search_link_built_from_its_topic() -> None:
    events = run([reply("1. Restart it.", "router restart")], [("fixed", "")])
    assert of(events, "reply")[0].data == {
        "text": "Restart it.",
        "dot": False,
        "search": "https://duckduckgo.com/?q=router+restart",
    }


def hits(events: list[Event]) -> list[int]:
    return [e.ball for e in of(events, "reply") if e.data.get("free_hit")]


def test_ball_six_and_the_step_after_the_second_third_umpire_are_free_hits() -> None:
    q = reply("Which phone?", kind="question")
    events = run([STEPS[0], q, q, q, *STEPS[1:]], [ANSWER] * 8)
    assert hits(events) == [3, 6]  # the third question is a dot, so the next step gets it


def test_a_serious_reply_is_never_a_free_hit() -> None:
    q = reply("Which phone?", kind="question")
    calm = reply("Unplug it now.", serious=True)
    assert hits(run([q, q, calm, *STEPS], [ANSWER] * 8)) == [6]


def test_a_typed_failure_counts_once_per_step() -> None:
    failed = reply("Try this.", last_step_failed=True)
    asked = reply("Which light?", kind="question", last_step_failed=True)
    events = run([failed, asked, failed, failed], [ANSWER] * 4)
    # No step yet, then step 1 once despite two reports, then step 2 ends the over.
    assert [e.type for e in events if e.data.get("counted")] == ["third_umpire", "innings_end"]
    assert of(events, "innings_end")[0].data == {"reason": "didnt_work", "counted": True}


def test_a_tapped_failure_is_not_counted_again_from_the_reply() -> None:
    failed = reply("Try this.", last_step_failed=True)
    events = run([STEPS[0], failed, *STEPS], [("didnt_work", ""), ("fixed", "")])
    assert not any(e.data.get("counted") for e in events)
    assert of(events, "innings_end")[0].data == {"reason": "fixed"}
