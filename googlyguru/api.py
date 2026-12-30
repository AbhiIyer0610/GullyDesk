"""The web API: start a match and stream its events.

Run: python -m uvicorn googlyguru.api:app
Scripted mode, which calls no model, is used when GOOGLYGURU_SCRIPTED=1 or there is no API key.
The match engine is not built yet, so a match holds only its start event.
"""

import json
import os
import uuid
from collections.abc import AsyncIterator
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from googlyguru.events import EventLog

load_dotenv(Path(__file__).resolve().parent.parent / ".env", encoding="utf-8")

VERSION = "0.1.0"


class NewMatch(BaseModel):
    problem: str = Field(min_length=1, max_length=1500)


app = FastAPI(title="GooglyGuru")
matches: dict[str, EventLog] = {}


def scripted() -> bool:
    return os.getenv("GOOGLYGURU_SCRIPTED") == "1" or not os.getenv("NEBIUS_API_KEY")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"version": VERSION, "live": not scripted()}


@app.post("/api/matches")
async def start(match: NewMatch) -> dict[str, str]:
    log = EventLog(uuid.uuid4().hex)
    matches[log.match_id] = log
    log.emit("match_start", {"problem": match.problem})
    log.close()
    return {"match_id": log.match_id}


@app.get("/api/matches/{match_id}/events")
async def events(
    match_id: str, last_event_id: Annotated[int, Header(ge=0)] = 0
) -> StreamingResponse:
    log = matches.get(match_id)
    if log is None:
        raise HTTPException(404, "No such match.")

    async def send() -> AsyncIterator[str]:
        async for event in log.stream(last_event_id):
            yield f"id: {event.seq}\ndata: {json.dumps(asdict(event))}\n\n"

    return StreamingResponse(
        send(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )
