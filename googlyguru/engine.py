"""One innings: toss, up to six balls, then the rating (SPEC section 3)."""

import asyncio
import logging
import random
import re
from collections.abc import Callable
from typing import Any, Literal

from googlyguru.events import EventLog
from googlyguru.solver import SOLVERS, SYSTEM_PROMPT, Solver

BALLS = 6
MAX_QUESTIONS = 2
MAX_DIDNT_WORK = 2
MAX_DEAD_BALLS = 3
REPLY_TIMEOUT = 15 * 60.0

# What the match is waiting for: an answer to a step, to a question, or a rating.
Wait = Literal["step", "question", "rating"]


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


def question_in(text: str) -> str | None:
    """The question, if the reply only asks one."""
    bare = text.lstrip("*# ")
    if bare.lower().startswith("question:"):
        return bare[len("question:") :].strip("* \n")
    if text.endswith("?") and not re.search(r"(?m)^\s*\d+[.)]", text):
        return text
    return None


async def _next(solver: Solver, messages: list[dict[str, Any]]) -> str | None:
    for _ in range(2):
        try:
            return await solver.next(messages)
        except Exception:  # any failure gets one more try
            logging.getLogger(__name__).warning("solver failed", exc_info=True)
    return None


async def play(
    match: Match,
    solver_for: Callable[[str], Solver],
    toss: Callable[[list[str]], str] = random.choice,
) -> None:
    log = match.log
    name = toss(list(SOLVERS))
    solver = solver_for(name)
    log.emit("toss", {"solver": name})

    def end(reason: str) -> None:
        log.emit("innings_end", {"reason": reason}, 1)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"My problem:\n{match.problem}"},
    ]
    ball, questions, didnt_work, dead = 1, 0, 0, 0
    try:
        while True:
            log.emit("ball_start", {}, 1, ball)
            text = await _next(solver, messages)
            if text is None:
                dead += 1
                log.emit("dead_ball", {}, 1, ball)
                if dead == MAX_DEAD_BALLS:
                    return end("errors")
                continue

            question = question_in(text)
            third_umpire = question is not None and questions < MAX_QUESTIONS
            if third_umpire:
                questions += 1
                log.emit("third_umpire", {"text": question}, 1, ball)
            else:
                log.emit("reply", {"text": question or text, "dot": question is not None}, 1, ball)

            kind, said = await match.ask("question" if question is not None else "step")
            log.emit("user_report", {"kind": kind, "text": said}, 1, ball)
            if kind == "fixed":
                end("fixed")
                break
            if kind == "didnt_work":
                didnt_work += 1
                if didnt_work == MAX_DIDNT_WORK:
                    end("didnt_work")
                    break
                said = f"That didn't work. {said}".strip()
            messages += [
                {"role": "assistant", "content": text},
                {"role": "user", "content": said},
            ]
            if not third_umpire:
                if ball == BALLS:
                    end("balls")
                    break
                ball += 1

        stars = await match.ask("rating")
        log.emit("rating", {"stars": stars}, 1)
    except TimeoutError:
        end("abandoned")
