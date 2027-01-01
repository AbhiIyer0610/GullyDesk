import asyncio

import pytest

from googlyguru import engine
from googlyguru.engine import Match, play
from googlyguru.events import Event, EventLog
from googlyguru.models import ModelError
from googlyguru.solver import ScriptedSolver
from googlyguru.solver import scripted_reply as reply
from googlyguru.umpire import Case, Ruling, ScriptedUmpire
from googlyguru.umpire import scripted_ruling as ruling

STEPS = [reply(f"1. Step {n}.") for n in range(1, 9)]
ANSWER = ("answer", "Still the same.")
USEFUL = [ruling()] * 12


def run(
    replies: list[str],
    answers: list[tuple[str, str]],
    rulings: list[str] = USEFUL,
    stars: int = 4,
) -> list[Event]:
    """Play one innings, giving `answers` in turn and then the rating."""

    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        task = asyncio.create_task(
            play(
                match,
                lambda name: ScriptedSolver(replies),
                ScriptedUmpire(rulings),
                toss=lambda names: names[1],
            )
        )
        given = iter(answers)
        while not task.done():
            await asyncio.sleep(0)
            if match.waiting == "rating":
                assert match.offer(match.turn, stars)
                assert not match.offer(match.turn, stars)  # double tap
            elif match.waiting and match.log.events[-1].type == "verdict":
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
    assert balls[0].data == {"text": "Since when?", "question": True, "search": None}
    assert [e.ball for e in balls] == [1, 2, 3, 4, 5, 6]


class Failing(ScriptedSolver):
    async def next(self, messages: list) -> str:
        answer = await super().next(messages)
        if answer.text == "fail":
            raise ModelError("E104")
        return answer


def test_a_failed_call_is_a_drinks_break_that_try_again_resumes() -> None:
    asked: list[list] = []

    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")

        class Keeping(Failing):
            async def next(self, messages: list) -> str:
                asked.append(list(messages))
                return await super().next(messages)

        solver = Keeping([*[reply("fail")] * 5, *STEPS])  # more than used to abandon the match
        task = asyncio.create_task(play(match, lambda name: solver, ScriptedUmpire(USEFUL)))
        while not task.done():
            await asyncio.sleep(0)
            if match.waiting == "retry":
                seen = len(asked)
                for _ in range(3):
                    await asyncio.sleep(0)
                assert len(asked) == seen  # paused until the tap
                assert match.offer(match.turn, ("retry", ""))
                assert not match.offer(match.turn, ("retry", ""))  # double tap
            elif match.waiting:
                match.offer(match.turn, 3 if match.waiting == "rating" else ("fixed", ""))
        return match.log.events

    events = asyncio.run(go())
    assert len(of(events, "dead_ball")) == 5
    assert all("E1" not in e.data["message"] for e in of(events, "dead_ball"))
    assert all(e.ball == 1 for e in of(events, "dead_ball") + of(events, "reply"))
    assert len(asked) == 6 and all(sent == asked[0] for sent in asked)
    assert of(events, "innings_end")[0].data == {"reason": "fixed"}


def test_a_drinks_break_left_alone_abandons_the_match(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "REPLY_TIMEOUT", 0.01)

    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        await play(match, lambda name: ScriptedSolver([]), ScriptedUmpire(USEFUL))
        return match.log.events

    events = asyncio.run(go())
    assert [e.type for e in events[1:]] == ["ball_start", "dead_ball", "innings_end"]
    assert events[-1].data == {"reason": "abandoned"}


def test_no_reply_abandons_the_match(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "REPLY_TIMEOUT", 0.01)

    async def go() -> list[Event]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        await play(match, lambda name: ScriptedSolver(STEPS), ScriptedUmpire(USEFUL))
        return match.log.events

    assert asyncio.run(go())[-1].data == {"reason": "abandoned"}


def test_a_step_carries_a_search_link_built_from_its_topic() -> None:
    events = run([reply("1. Restart it.", "router restart")], [("fixed", "")])
    assert of(events, "reply")[0].data == {
        "text": "Restart it.",
        "question": False,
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


OUT = ruling("wicket", "That button does not exist.")


def verdicts(events: list[Event]) -> list[tuple[str, int]]:
    return [(e.data["outcome"], e.data["runs"]) for e in of(events, "verdict")]


def test_runs_and_bonuses_with_funky_only_on_a_free_hit() -> None:
    both = ruling(practical=True, funky=True)
    events = run(STEPS, [ANSWER] * 6, [ruling(), *[both] * 5])
    assert [runs for _, runs in verdicts(events)] == [1, 2, 2, 2, 2, 3]
    assert [e.data["funky"] for e in of(events, "verdict")] == [False] * 5 + [True]
    about = {e.seq: e.ball for e in of(events, "reply")}
    assert [about[e.data["about"]] for e in of(events, "verdict")] == [1, 2, 3, 4, 5, 6]


def test_second_wicket_ends_the_over_without_waiting_for_the_person() -> None:
    events = run(STEPS, [ANSWER], [OUT, OUT])  # no answer is left for ball 2
    assert verdicts(events) == [("wicket", 0), ("wicket", 0)]
    assert len(of(events, "user_report")) == 1
    assert [e.data for e in events[-2:]] == [{"reason": "wickets"}, {"stars": 4}]


def test_a_question_is_a_third_umpire_a_dot_or_a_wicket() -> None:
    q = reply("Which phone?", kind="question")
    events = run([q, q, q, *STEPS], [ANSWER] * 8)
    assert verdicts(events)[:4] == [
        ("third_umpire", 0), ("third_umpire", 0), ("dot", 0), ("useful", 1)
    ]
    events = run([q, *STEPS], [ANSWER] * 6, [OUT, *USEFUL])  # it asked for a PIN
    assert [e.ball for e in of(events, "reply")] == [2, 3, 4, 5, 6]


def test_a_failed_umpire_is_a_dead_ball_that_uses_no_ball() -> None:
    events = run(STEPS, [ANSWER] * 7, ["junk", *USEFUL])
    assert verdicts(events)[:2] == [("dead_ball", 0), ("useful", 1)]
    assert [e.ball for e in of(events, "reply")] == [1, 1, 2, 3, 4, 5, 6]
    events = run(STEPS, [ANSWER] * 3 + [("fixed", "")], ["junk"] * 4)
    assert [e.ball for e in of(events, "reply")] == [1, 1, 1, 1]
    assert of(events, "innings_end")[0].data == {"reason": "fixed"}


class Slow(ScriptedUmpire):
    """Rules only once the match waits for the rating, and keeps what it was told."""

    def __init__(self, match: Match) -> None:
        super().__init__(USEFUL)
        self.match, self.cases = match, []

    async def judge(self, case: Case) -> Ruling:
        self.cases.append(case)
        while self.match.waiting != "rating":
            await asyncio.sleep(0)
        return await super().judge(case)


def test_the_reply_shows_first_and_a_late_score_still_counts() -> None:
    async def go() -> tuple[list[Event], list[Case]]:
        match = Match(EventLog("m"), "No Wi-Fi.")
        umpire = Slow(match)
        task = asyncio.create_task(play(match, lambda name: ScriptedSolver(STEPS), umpire))
        while not task.done():
            await asyncio.sleep(0)
            if match.waiting:
                match.offer(match.turn, 5 if match.waiting == "rating" else ("fixed", ""))
        return match.log.events, umpire.cases

    events, cases = asyncio.run(go())
    assert [e.type for e in events[1:]] == [
        "ball_start", "reply", "user_report", "innings_end", "verdict", "rating"
    ]
    assert cases == [Case("No Wi-Fi.", [], "step", "Step 1.", False)]
