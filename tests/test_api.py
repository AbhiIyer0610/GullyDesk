import json
import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from googlyguru import api
from googlyguru.models import ModelError


@pytest.fixture(autouse=True)
def scripted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLYGURU_SCRIPTED", "1")
    monkeypatch.setattr(api, "SCRIPT_PACE", 0)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(api.app) as client:  # one event loop, so the match keeps playing
        yield client


def start(client: TestClient) -> str:
    return client.post("/api/matches", json={"problem": "No Wi-Fi."}).json()["match_id"]


def send(client: TestClient, match_id: str, path: str, waiting: str, **body: object) -> bool:
    match = api.games[match_id].match
    deadline = time.monotonic() + 5
    while match.waiting != waiting:
        assert time.monotonic() < deadline
        time.sleep(0.01)
    url = f"/api/matches/{match_id}/{path}"
    return client.post(url, json={"turn": match.turn, **body}).json()["accepted"]


def read(client: TestClient, match_id: str, after: int = 0) -> list[dict]:
    headers = {"Last-Event-ID": str(after)}
    body = client.get(f"/api/matches/{match_id}/events", headers=headers).text
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


def test_health_in_scripted_mode(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"version": api.VERSION, "live": False}


def test_an_innings_from_problem_to_rating(client: TestClient) -> None:
    match_id = start(client)
    # The script opens with a question, which has no Didn't work.
    assert not send(client, match_id, "reply", "question", kind="didnt_work")
    assert send(client, match_id, "reply", "question", kind="answer", text="Today.")
    assert send(client, match_id, "reply", "step", kind="fixed")
    assert send(client, match_id, "rating", "rating", stars=5)
    events = read(client, match_id)
    spoken = [e["data"]["kind"] for e in events if e["type"] == "commentary"]
    assert sorted(spoken) == ["fixed", "question", "step", "toss"]
    rulings = [e["data"] for e in events if e["type"] == "verdict"]
    assert [(r["outcome"], r["runs"]) for r in rulings] == [("third_umpire", 0), ("useful", 2)]
    assert [e["type"] for e in events if e["type"] not in ("commentary", "verdict")] == [
        "match_start", "toss", "ball_start", "third_umpire", "user_report",
        "ball_start", "reply", "user_report", "innings_end", "rating",
    ]
    assert "nvidia" not in json.dumps(events)
    last = len(events)
    assert [e["seq"] for e in read(client, match_id, after=last - 2)] == [last - 1, last]


def test_try_again_after_a_drinks_break(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Stumbling(api.PacedSolver):
        failed = False

        async def next(self, messages: list) -> api.Answer:
            if not self.failed:
                self.failed = True
                raise ModelError("E101")
            return await super().next(messages)

    monkeypatch.setattr(api, "PacedSolver", Stumbling)
    match_id = start(client)
    assert not send(client, match_id, "reply", "retry", kind="fixed")
    turn = api.games[match_id].match.turn
    assert send(client, match_id, "reply", "retry", kind="retry")
    again = {"turn": turn, "kind": "retry"}
    assert client.post(f"/api/matches/{match_id}/reply", json=again).json() == {"accepted": False}
    assert send(client, match_id, "reply", "question", kind="fixed")
    assert send(client, match_id, "rating", "rating", stars=4)
    events = read(client, match_id)
    assert "drinks" in [e["data"]["kind"] for e in events if e["type"] == "commentary"]


def test_stop(client: TestClient) -> None:
    match_id = start(client)
    assert client.post(f"/api/matches/{match_id}/stop").json() == {"accepted": True}
    assert read(client, match_id)[-1]["data"] == {"reason": "stopped"}
    assert client.post(f"/api/matches/{match_id}/stop").json() == {"accepted": False}


def test_only_the_owner_sees_a_match(client: TestClient) -> None:
    match_id = start(client)
    client.cookies.clear()
    url = f"/api/matches/{match_id}"
    assert client.get(f"{url}/events").status_code == 404
    assert client.post(f"{url}/stop").status_code == 404


def test_bad_requests(client: TestClient) -> None:
    for problem in ("", "   ", "x" * 2001):
        assert client.post("/api/matches", json={"problem": problem}).status_code == 422
    match_id = start(client)
    url = f"/api/matches/{match_id}"
    assert client.post(f"{url}/reply", json={"turn": 1, "kind": "answer"}).status_code == 422
    assert client.post(f"{url}/rating", json={"turn": 1, "stars": 6}).status_code == 422
    assert client.get("/api/matches/nope/events").status_code == 404
