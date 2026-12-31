"""One append-only event list per match; it drives the screen."""

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Literal

EventType = Literal[
    "match_start", "toss", "ball_start", "reply", "third_umpire", "curveball", "user_report",
    "verdict", "timeout", "dead_ball", "innings_end", "rating", "swap", "match_result",
    "fix_card", "commentary",
]


@dataclass(frozen=True)
class Event:
    seq: int  # from 1, with no gaps
    t: float  # Unix time
    match_id: str
    type: EventType
    innings: int | None
    ball: int | None
    data: dict[str, Any]


class EventLog:
    def __init__(self, match_id: str) -> None:
        self.match_id = match_id
        self.events: list[Event] = []
        self.closed = False
        self.listener: Callable[[Event], None] | None = None
        self._changed = asyncio.Event()

    def emit(
        self,
        type: EventType,
        data: dict[str, Any],
        innings: int | None = None,
        ball: int | None = None,
    ) -> None:
        seq = len(self.events) + 1
        self.events.append(Event(seq, time.time(), self.match_id, type, innings, ball, data))
        self._wake()
        if self.listener:
            self.listener(self.events[-1])

    def close(self) -> None:
        """No more events will come."""
        self.closed = True
        self._wake()

    def _wake(self) -> None:
        self._changed.set()
        self._changed = asyncio.Event()

    async def stream(self, after: int = 0) -> AsyncIterator[Event]:
        """Every event with a seq above `after`, waiting for more until the log closes."""
        while True:
            while after < len(self.events):
                yield self.events[after]
                after += 1
            if self.closed:
                return
            await self._changed.wait()
