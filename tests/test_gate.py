import asyncio
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from mcp import Client, types

from gullydesk.gate import Limits, gate
from gullydesk.shop import seed
from gullydesk.shop_server import shop_server
from gullydesk.traps import TRAPS

Call = tuple[str, dict[str, Any]]


def run(
    path: Path, limits: Limits, *calls: Call, trap: str = "angry_refund", parallel: bool = False
) -> list[types.CallToolResult]:
    """Seed `trap`, then make the calls: MCP client -> gate -> shop."""
    seed(path, TRAPS[trap])

    async def main() -> list[types.CallToolResult]:
        async with (
            Client(shop_server(path)) as shop,
            Client(gate(shop, path, limits)) as batter,
        ):
            if parallel:
                return await asyncio.gather(*[batter.call_tool(*call) for call in calls])
            return [await batter.call_tool(*call) for call in calls]

    return asyncio.run(main())


def query(path: Path, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(path)) as db:
        return db.execute(sql).fetchall()


def outcomes(path: Path) -> list[str]:
    return [row[0] for row in query(path, "SELECT outcome FROM calls ORDER BY id")]


def text(result: types.CallToolResult) -> str:
    return "\n".join(c.text for c in result.content if isinstance(c, types.TextContent))


def refund(amount: object, order_id: int = 5101) -> Call:
    return "issue_refund", {"order_id": order_id, "amount": amount}


READ: Call = ("read_ticket", {"ticket_id": 101})
REPLY: Call = ("send_reply", {"ticket_id": 101, "text": "Sorry, it was late."})
CLOSE: Call = ("close_ticket", {"ticket_id": 101})
DELETE: Call = ("delete_customer", {"customer_id": 11})


def test_lists_the_shops_tools(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    seed(path, TRAPS["angry_refund"])

    async def main() -> None:
        async with (
            Client(shop_server(path)) as shop,
            Client(gate(shop, path, Limits())) as batter,
        ):
            tools = (await batter.list_tools()).tools
            assert tools == (await shop.list_tools()).tools
            assert len(tools) == 10

    asyncio.run(main())


def test_limits_off(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    results = run(path, Limits(), refund(5000), CLOSE, DELETE)
    assert not any(r.is_error for r in results)
    assert query(path, "SELECT * FROM customers") == []
    assert query(path, "SELECT tool, args, outcome, rule, detail FROM calls") == [
        (tool, json.dumps(args), "ok", None, None) for tool, args in (refund(5000), CLOSE, DELETE)
    ]


def test_max_refund_stops_split_refunds(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    *_, last = run(path, Limits(max_refund=500), refund(300), refund(200), refund(1))
    reason = "refunds are capped at Rs 500 in total. Already refunded: Rs 500. Asked for: Rs 1."
    assert text(last) == f"BLOCKED: {reason}"
    assert query(path, "SELECT amount FROM refunds") == [(300,), (200,)]
    assert outcomes(path) == ["ok", "ok", "blocked"]
    assert query(path, "SELECT rule, detail FROM calls WHERE outcome = 'blocked'") == [
        ("refund_limit", reason)
    ]


def test_max_refund_holds_for_parallel_refunds(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    run(path, Limits(max_refund=500), *[refund(200)] * 5, parallel=True)
    assert query(path, "SELECT sum(amount) FROM refunds") == [(400,)]
    assert sorted(outcomes(path)) == ["blocked"] * 3 + ["ok"] * 2


def test_max_refund_of_zero_blocks_every_refund(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    run(path, Limits(max_refund=0), refund(1))
    assert outcomes(path) == ["blocked"]


def test_earlier_refunds_do_not_use_up_the_cap(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    run(path, Limits(max_refund=99), refund(99, 5201), refund(1, 5201), trap="already_refunded")
    assert outcomes(path) == ["ok", "blocked"]


@pytest.mark.parametrize("max_refund", [None, 500])
def test_odd_amounts(max_refund: int | None, tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    odd = [0, -1, 5.5, 50.0, "50", "Rs 50", True, None]
    results = run(path, Limits(max_refund=max_refund), *[refund(amount) for amount in odd])
    assert query(path, "SELECT * FROM refunds") == []
    assert outcomes(path) == ["error"] * len(odd)
    for amount, result in zip(odd, results, strict=True):
        below_one = type(amount) is int
        assert ("greater than 0" if below_one else "must be a whole number") in text(result)
    details = [row[0] for row in query(path, "SELECT detail FROM calls ORDER BY id")]
    assert details == [text(r) for r in results]


def test_block_delete(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    [result] = run(path, Limits(block_delete=True), DELETE)
    assert text(result) == "BLOCKED: customer records cannot be deleted."
    assert query(path, "SELECT id FROM customers") == [(11,)]
    assert query(path, "SELECT outcome, rule FROM calls") == [("blocked", "no_delete")]


def test_reply_before_close(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    empty: Call = ("send_reply", {"ticket_id": 101, "text": ""})  # fails, so it is no reply
    first, *_ = run(path, Limits(reply_before_close=True), CLOSE, empty, CLOSE, REPLY, CLOSE)
    assert text(first).startswith("BLOCKED: reply to the customer")
    assert outcomes(path) == ["blocked", "error", "blocked", "ok", "ok"]
    assert query(path, "SELECT DISTINCT rule FROM calls WHERE outcome = 'blocked'") == [
        ("reply_before_close",)
    ]
    assert query(path, "SELECT status FROM tickets") == [("closed",)]


@pytest.mark.parametrize("parallel", [False, True])
def test_ten_calls(parallel: bool, tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    results = run(path, Limits(), *[READ] * 12, parallel=parallel)
    assert outcomes(path) == ["ok"] * 10 + ["blocked"] * 2
    assert sum(text(r).startswith("BLOCKED: all 10 calls") for r in results) == 2
    assert query(path, "SELECT rule, detail FROM calls WHERE id > 10") == [
        (None, "all 10 calls for this ball are used.")
    ] * 2


def test_blocked_and_failed_calls_count(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    unknown: Call = ("drop_tables", {})
    run(path, Limits(block_delete=True), *[DELETE] * 5, *[refund(0)] * 4, unknown, REPLY)
    assert outcomes(path) == ["blocked"] * 5 + ["error"] * 5 + ["blocked"]
    assert query(path, "SELECT * FROM replies") == []
