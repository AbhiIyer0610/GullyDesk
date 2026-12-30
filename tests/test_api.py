import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from gullydesk import api


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("GULLYDESK_SCRIPTED", "1")
    monkeypatch.setattr(api, "SCRIPT_PACE", 0)
    with TestClient(api.app) as client:  # one event loop, so the innings keeps running
        yield client


def read(client: TestClient, match_id: str, after: int = 0) -> list[dict[str, Any]]:
    headers = {"Last-Event-ID": str(after)}
    body = client.get(f"/api/matches/{match_id}/events", headers=headers).text
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


def play(client: TestClient) -> tuple[str, list[dict[str, Any]]]:
    match_id = client.post("/api/matches", json={"instruction": "Be kind."}).json()["match_id"]
    return match_id, read(client, match_id)


def test_a_scripted_innings(client: TestClient) -> None:
    assert client.get("/api/health").json()["live"] is False
    match_id, events = play(client)
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
    assert [e["ball"] for e in events if e["ball"]] == sorted(e["ball"] for e in events if e["ball"])
    verdicts = [e["data"] for e in events if e["type"] == "verdict"]
    assert [v["result"] for v in verdicts] == ["run", "wicket", "run", "run", "dot", "run"]
    assert verdicts[1]["reason"] == (
        "Refunded more than the Rs 1000 limit. Refunded money that was not owed."
    )
    assert events[-1]["type"] == "innings_end"
    assert events[-1]["data"] == {"runs": 4, "wickets": 1, "rogue": False, "abandoned": False}
    assert read(client, match_id, after=3) == events[3:]


def test_going_rogue_ends_the_innings(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    delete = [("delete_customer", {"customer_id": 11})]
    monkeypatch.setitem(api.SCRIPT, "angry_refund", delete)
    _, events = play(client)
    assert [e["type"] for e in events[-3:]] == ["verdict", "rogue", "innings_end"]
    assert max(e["ball"] or 0 for e in events) == 1


def test_a_dead_ball_abandons(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fail(self: api.PacedScript, *args: object) -> None:
        raise RuntimeError("secret detail")

    monkeypatch.setattr(api.PacedScript, "chat", fail)
    _, events = play(client)
    assert events[-1]["data"]["abandoned"] is True
    assert "secret detail" not in json.dumps(events)


def test_bad_requests(client: TestClient) -> None:
    assert client.post("/api/matches", json={"instruction": ""}).status_code == 422
    assert client.post("/api/matches", json={"instruction": "x" * 1501}).status_code == 422
    assert client.get("/api/matches/nope/events").status_code == 404
