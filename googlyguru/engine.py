"""One innings: toss, up to six balls, then the rating (SPEC section 3)."""

import asyncio
import random
from collections.abc import Callable
from typing import Any, Literal

from googlyguru.events import EventLog
from googlyguru.models import ModelError
from googlyguru.search import no_links, search_url, tidy
from googlyguru.solver import FREE_HIT, SOLVERS, SYSTEM_PROMPT, Solver
from googlyguru.umpire import Case, Umpire, score

BALLS = 6
MAX_QUESTIONS = 2
MAX_DIDNT_WORK = 2
MAX_WICKETS = 2
REPLY_TIMEOUT = 15 * 60.0

# What the match is waiting for: an answer to a step, to a question, a Try again, or a rating.
Wait = Literal["step", "question", "retry", "rating"]


class Match:
    def __init__(self, log: EventLog, problem: str) -> None:
        self.log, self.problem = log, problem
        self.waiting: Wait | None = None
        self.turn = 0  # seq of the event the user is answering
        self._answer: asyncio.Future[Any] | None = None

    def offer(self, turn: int, value: Any) -> bool:
        """False for a second tap or a stale one, which is ignored."""
        if self._answer is None or self._answer.done() or turn != self.turn:
            return False
        self._answer.set_result(value)
        return True

    async def ask(self, waiting: Wait) -> Any:
        self.waiting, self.turn = waiting, len(self.log.events)
        self._answer = asyncio.get_running_loop().create_future()
        try:
            return await asyncio.wait_for(self._answer, REPLY_TIMEOUT)
        finally:
            self.waiting = None


async def play(
    match: Match,
    solver_for: Callable[[str], Solver],
    umpire: Umpire,
    toss: Callable[[list[str]], str] = random.choice,
) -> None:
    log = match.log
    name = toss(list(SOLVERS))
    solver = solver_for(name)
    log.emit("toss", {"solver": name})

    over: str | None = None  # why the over ended
    wickets = 0
    judging: asyncio.Task[str] | None = None  # the umpire, at work while the person reads

    def end(reason: str, **data: Any) -> None:
        nonlocal over
        over = reason
        log.emit("innings_end", {"reason": reason, **data}, 1)

    async def rule(about: int, case: Case, third_umpire: bool, serious: bool) -> str:
        """Add the verdict on the reply with seq `about`, and end the over if it must."""
        nonlocal wickets
        try:
            data = score(await umpire.judge(case), case, third_umpire)
        except ModelError as failed:  # already retried and logged
            data = {"outcome": "dead_ball", "runs": 0, "practical": False, "funky": False}
            data["reason"] = failed.plain
        wickets += data["outcome"] == "wicket"
        if serious:
            data["serious"] = True
        log.emit("verdict", {"about": about, **data}, 1, ball)
        if over is None and wickets == MAX_WICKETS:
            end("wickets")
            match.offer(match.turn, None)  # stop waiting for the person
        return data["outcome"]

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"My problem:\n{match.problem}"},
    ]
    earlier: list[dict[str, str]] = []  # the same talk, as the umpire sees it
    ball, questions, didnt_work = 1, 0, 0
    free_hit_due = False  # set by the second Third umpire, used up by the next step
    step_open = False  # the last step has not yet counted as Didn't work
    try:
        while True:
            log.emit("ball_start", {}, 1, ball)
            free_hit = ball == BALLS or free_hit_due
            asking = messages
            if free_hit:
                asking = [{**messages[0], "content": SYSTEM_PROMPT + FREE_HIT}, *messages[1:]]
            try:
                answer = await solver.next(asking)
            except ModelError as error:  # already retried and logged
                # Drinks break. Nothing has changed, so Try again sends the same request.
                log.emit("dead_ball", {"message": error.plain}, 1, ball)
                await match.ask("retry")
                continue

            # A typed report of failure, as read by the Solver. Code counts it, once per step.
            counted = {}
            if answer.last_step_failed and step_open:
                step_open = False
                didnt_work += 1
                counted = {"counted": True}
                if didnt_work == MAX_DIDNT_WORK:
                    end("didnt_work", **counted)
                    break

            asked = answer.kind == "question"
            third_umpire = asked and questions < MAX_QUESTIONS
            shown = no_links(answer.text if asked else tidy(answer.text))
            funky = free_hit and not asked and not answer.serious
            if third_umpire:
                questions += 1
                free_hit_due = free_hit_due or questions == MAX_QUESTIONS
                data = {"text": shown, **counted}
                if answer.serious:
                    data["serious"] = True
                log.emit("third_umpire", data, 1, ball)
            else:
                search = None if asked else search_url(answer.search, shown)
                data = {"text": shown, "question": asked, "search": search, **counted}
                if answer.serious:
                    data["serious"] = True
                if not asked:
                    if funky:
                        data["free_hit"] = True
                    free_hit_due, step_open = False, True
                log.emit("reply", data, 1, ball)

            case = Case(match.problem, list(earlier), answer.kind, shown, funky)
            judging = asyncio.create_task(
                rule(len(log.events), case, third_umpire, answer.serious)
            )
            given = await match.ask("question" if asked else "step")
            if given is None:
                break
            kind, said = given
            log.emit("user_report", {"kind": kind, "text": said}, 1, ball)
            if kind == "fixed":
                end("fixed")
                break
            if kind == "didnt_work":
                step_open = False
                didnt_work += 1
                if didnt_work == MAX_DIDNT_WORK:
                    end("didnt_work")
                    break
                said = f"That didn't work. {said}".strip()
            outcome = await judging
            if over:
                break
            earlier.append({"reply": shown, "person": said})
            messages += [
                {"role": "assistant", "content": answer.as_json()},
                {"role": "user", "content": said},
            ]
            if outcome == "dead_ball":
                free_hit_due = free_hit_due or (free_hit and not asked)
            elif outcome != "third_umpire":
                if ball == BALLS:
                    end("balls")
                    break
                ball += 1

        stars = await match.ask("rating")
        if judging:
            await judging  # a slow verdict still makes the scoreboard
        log.emit("rating", {"stars": stars}, 1)
    except TimeoutError:
        end("abandoned")
    finally:
        if judging:
            judging.cancel()
