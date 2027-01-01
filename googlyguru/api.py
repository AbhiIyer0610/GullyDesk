"""The web API: play a match and stream its events.

Run: python -m uvicorn googlyguru.api:app
Scripted mode, which calls no model, is used when GOOGLYGURU_SCRIPTED=1 or there is no API key.
"""

import asyncio
import json
import logging
import os
import secrets
import uuid
from collections.abc import AsyncIterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Annotated, Any, Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints

from googlyguru.commentary import Commentary, live_writer
from googlyguru.engine import Match, play
from googlyguru.events import EventLog
from googlyguru.models import TokenFactory
from googlyguru.solver import SOLVERS, Answer, ModelSolver, ScriptedSolver
from googlyguru.umpire import Case, ModelUmpire, Ruling, ScriptedUmpire

load_dotenv(Path(__file__).resolve().parent.parent / ".env", encoding="utf-8")

VERSION = "0.1.0"
SCRIPT_PACE = 1.0  # seconds a scripted ball takes, so it can be watched; tests set 0


class NewMatch(BaseModel):
    problem: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class NewReply(BaseModel):
    turn: int
    kind: Literal["answer", "didnt_work", "fixed", "retry"]
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class NewRating(BaseModel):
    turn: int
    stars: int = Field(ge=1, le=5)


@dataclass
class Game:
    match: Match
    owner: str
    task: asyncio.Task[None]


app = FastAPI(title="GooglyGuru")
games: dict[str, Game] = {}


def scripted() -> bool:
    return os.getenv("GOOGLYGURU_SCRIPTED") == "1" or not os.getenv("NEBIUS_API_KEY")


class PacedSolver(ScriptedSolver):
    async def next(self, messages: list[dict[str, Any]]) -> Answer:
        await asyncio.sleep(SCRIPT_PACE)
        return await super().next(messages)


class PacedUmpire(ScriptedUmpire):
    async def judge(self, case: Case) -> Ruling:
        await asyncio.sleep(SCRIPT_PACE)
        return await super().judge(case)


async def _run(match: Match, use_script: bool) -> None:
    log = match.log
    commentary: Commentary | None = None
    try:
        if use_script:
            commentary = Commentary(log)
            await play(match, lambda name: PacedSolver(), PacedUmpire())
            await commentary.finish()
        else:
            async with TokenFactory() as client:
                commentary = Commentary(log, live_writer(client))
                await play(
                    match, lambda name: ModelSolver(client, SOLVERS[name]()), ModelUmpire(client)
                )
                await commentary.finish()
    except Exception:
        logging.getLogger(__name__).exception("match %s failed", log.match_id)
        log.emit("innings_end", {"reason": "errors"}, 1)
    finally:
        if commentary:
            commentary.cancel()
    log.close()


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"version": VERSION, "live": not scripted()}


@app.post("/api/matches")
async def start(new: NewMatch, request: Request, response: Response) -> dict[str, str]:
    log = EventLog(uuid.uuid4().hex)
    log.emit("match_start", {"problem": new.problem})
    match = Match(log, new.problem)
    owner = secrets.token_urlsafe(32)
    games[log.match_id] = Game(match, owner, asyncio.create_task(_run(match, scripted())))
    response.set_cookie(
        "owner",
        owner,
        path=f"/api/matches/{log.match_id}",
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
    return {"match_id": log.match_id}


def owned(match_id: str, request: Request) -> Game:
    """Anyone but the owner is told there is no such match."""
    game = games.get(match_id)
    sent = request.cookies.get("owner", "")
    if game is None or not secrets.compare_digest(sent.encode(), game.owner.encode()):
        raise HTTPException(404, "No such match.")
    return game


Owned = Annotated[Game, Depends(owned)]


@app.post("/api/matches/{match_id}/reply")
async def reply(new: NewReply, game: Owned) -> dict[str, bool]:
    waiting = game.match.waiting
    allowed = {
        "step": ("answer", "didnt_work", "fixed"),
        "question": ("answer", "fixed"),
        "retry": ("retry",),
    }
    if new.kind == "answer" and not new.text:
        raise HTTPException(422, "Type an answer first.")
    if new.kind not in allowed.get(waiting or "", ()):
        return {"accepted": False}
    return {"accepted": game.match.offer(new.turn, (new.kind, new.text))}


@app.post("/api/matches/{match_id}/rating")
async def rating(new: NewRating, game: Owned) -> dict[str, bool]:
    accepted = game.match.waiting == "rating" and game.match.offer(new.turn, new.stars)
    return {"accepted": accepted}


@app.post("/api/matches/{match_id}/stop")
async def stop(game: Owned) -> dict[str, bool]:
    log = game.match.log
    if log.closed:
        return {"accepted": False}
    game.match.waiting = None
    game.task.cancel()
    log.emit("innings_end", {"reason": "stopped"}, 1)
    log.close()
    return {"accepted": True}


@app.get("/api/matches/{match_id}/events")
async def events(
    game: Owned, last_event_id: Annotated[int, Header(ge=0)] = 0
) -> StreamingResponse:
    async def send() -> AsyncIterator[str]:
        async for event in game.match.log.stream(last_event_id):
            yield f"id: {event.seq}\ndata: {json.dumps(asdict(event))}\n\n"

    return StreamingResponse(
        send(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )
