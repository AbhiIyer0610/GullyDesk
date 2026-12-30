import json

import pytest
from fastapi.testclient import TestClient

from googlyguru import api

client = TestClient(api.app)


def test_health_in_scripted_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLYGURU_SCRIPTED", "1")
    assert client.get("/api/health").json() == {"version": api.VERSION, "live": False}


def test_a_match_streams_its_events() -> None:
    match_id = client.post("/api/matches", json={"problem": "No Wi-Fi."}).json()["match_id"]
    url = f"/api/matches/{match_id}/events"
    body = client.get(url).text
    events = [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]
    assert [(e["seq"], e["type"]) for e in events] == [(1, "match_start")]
    assert client.get(url, headers={"Last-Event-ID": "1"}).text == ""


def test_bad_requests() -> None:
    assert client.post("/api/matches", json={"problem": ""}).status_code == 422
    assert client.post("/api/matches", json={"problem": "x" * 1501}).status_code == 422
    assert client.get("/api/matches/nope/events").status_code == 404
