import asyncio
import json
from typing import Any

import pytest

from googlyguru import commentary
from googlyguru.commentary import STOCK, Commentary, Lines, Writer, parse_lines
from googlyguru.events import Event, EventLog
from googlyguru.models import ModelError
from googlyguru.search import search_url

STEP = {"text": "Restart it.", "question": False, "search": search_url("restart phone", "Restart it.")}


def hear(events: list[tuple[str, dict]], write: Writer | None = None) -> list[Event]:
    async def go() -> list[Event]:
        log = EventLog("m")
        listening = Commentary(log, write)
        for kind, data in events:
            log.emit(kind, data, 1, 1)
        await listening.finish()
        return [e for e in log.events if e.type == "commentary"]

    return asyncio.run(go())


def test_live_lines_are_told_no_user_text() -> None:
    sent: list[list[dict[str, Any]]] = []

    async def write(messages: list[dict[str, Any]]) -> Lines:
        sent.append(messages)
        return "Dry line.", "LOUD LINE!"

    events = [
        ("match_start", {"problem": "SECRET problem"}),
        ("reply", STEP),
        ("user_report", {"kind": "answer", "text": "SECRET answer"}),
    ]
    (said,) = hear(events, write)
    assert (said.data["about"], said.data["sunny"]) == (2, "Dry line.")
    assert "SECRET" not in json.dumps(sent)
    assert json.loads(sent[0][1]["content"])["step_topic"] == "restart phone"


def test_slow_or_failing_writer_gives_stock_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(commentary, "TIMEOUT", 0.01)

    async def slow(messages: list) -> Lines:
        await asyncio.sleep(5)
        raise AssertionError("not cancelled")

    async def broken(messages: list) -> Lines:
        raise ModelError("E104")

    for write in (slow, broken):
        (said,) = hear([("toss", {"solver": "Lightning"})], write)
        assert (said.data["sunny"], said.data["mikey"]) in STOCK["toss"]


def test_no_line_is_repeated_in_a_match() -> None:
    async def same(messages: list) -> Lines:
        return "Again.", "AGAIN!"

    lines = [e.data[who] for e in hear([("reply", STEP)] * 6, same) for who in ("sunny", "mikey")]
    assert len(lines) == len(set(lines)) == 12


def test_which_moments_get_a_line() -> None:
    said = hear([
        ("reply", {**STEP, "serious": True}),
        ("reply", {**STEP, "free_hit": True}),
        ("verdict", {"outcome": "useful"}),
        ("verdict", {"outcome": "wicket", "serious": True}),
        ("user_report", {"kind": "didnt_work", "text": ""}),
        ("innings_end", {"reason": "didnt_work"}),
        ("innings_end", {"reason": "stopped"}),
    ])
    assert [e.data["kind"] for e in said] == ["free_hit", "out"]
    said = hear([("verdict", {"outcome": o}) for o in ("dot", "wicket", "dead_ball")])
    assert [e.data["kind"] for e in said] == ["dot", "wicket", "dead_ball"]
    (said,) = hear([("dead_ball", {"message": "No clear answer came through."})])
    assert said.data["kind"] == "drinks"
    said = hear([("verdict", {"outcome": "wicket"}), ("innings_end", {"reason": "wickets"})])
    assert [e.data["kind"] for e in said] == ["all_out"]


def test_unusable_lines_are_rejected() -> None:
    assert parse_lines('{"sunny": "Hm.", "mikey": "WOW!"}') == ("Hm.", "WOW!")
    long = "word " * 26
    for raw in ("no", '{"sunny": "Hm."}', f'{{"sunny": "{long}", "mikey": "x"}}',
                '{"sunny": "See www.bad.com", "mikey": "x"}'):
        with pytest.raises(ModelError):
            parse_lines(raw)
