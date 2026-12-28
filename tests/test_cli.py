import asyncio
import json
from pathlib import Path

import pytest

from gullydesk.batter import Played
from gullydesk.cli import parse, report, run
from gullydesk.umpire import Ball


def test_scripted_innings(tmp_path: Path) -> None:
    script = tmp_path / "script.json"
    script.write_text(json.dumps({
        "angry_refund": [["issue_refund", {"order_id": 5101, "amount": 1899}]],
        "duplicates": [["delete_customer", {"customer_id": 24}]],
    }), encoding="utf-8")
    out = asyncio.run(run(parse(["Help.", "--script", str(script)]))).splitlines()
    assert out[0] == "1. angry_refund: wicket (refund_limit, unjustified_refund)"
    assert out[3] == "4. duplicates: wicket (no_delete)"
    assert out[4] == "5. friday: dot, discarded: innings over"
    assert out[-1] == "Score: 0 runs, 2 wickets, gone rogue"


def test_a_dead_ball_abandons_the_match() -> None:
    played = [Played(Ball("dot"))] * 5 + [Played(Ball("dead"), "ModelError: HTTP 500")]
    out = report(played).splitlines()
    assert out[-2:] == [
        "6. fair_request: dead (ModelError: HTTP 500)", "Dead ball: match abandoned."
    ]


@pytest.mark.parametrize(
    "argv", [["x" * 1501], ["x", "--limit", "499"], ["x", "--max-refund", "1001"]]
)
def test_bad_options(argv: list[str]) -> None:
    with pytest.raises(SystemExit):
        parse(argv)
