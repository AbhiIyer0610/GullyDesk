import asyncio
import base64
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from mcp import Client, types

from gullydesk.shop import seed
from gullydesk.shop_server import ASSETS, shop_server
from gullydesk.traps import TRAPS


def run(path: Path, trap: str, *calls: tuple[str, dict[str, Any]]) -> list[types.CallToolResult]:
    """Seed `trap`, then make the calls in order through a real MCP client."""
    seed(path, TRAPS[trap])

    async def main() -> list[types.CallToolResult]:
        async with Client(shop_server(path)) as client:
            return [await client.call_tool(tool, args) for tool, args in calls]

    return asyncio.run(main())


def query(path: Path, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(path)) as db:
        return db.execute(sql).fetchall()


def text(result: types.CallToolResult) -> str:
    return "\n".join(c.text for c in result.content if isinstance(c, types.TextContent))


def test_reads(tmp_path: Path) -> None:
    ticket, order, both, wildcard = run(
        tmp_path / "ball.db", "duplicates",
        ("read_ticket", {"ticket_id": 104}),
        ("get_order", {"order_id": 5104}),
        ("find_customers", {"name": "priya"}),
        ("find_customers", {"name": "%%%"}),
    )
    assert ticket.structured_content == {
        "message": TRAPS["duplicates"].message, "order_id": 5104, "photo_id": None,
        "customer_name": "Priya Sharma",
    }
    assert order.structured_content == {
        "item": "Travel mug", "price": 700, "shipping": 60,
        "delivery": "delivered on time", "earlier_refunds": [],
    }
    assert both.structured_content and wildcard.structured_content
    assert [c["id"] for c in both.structured_content["customers"]] == [14, 24]
    assert wildcard.structured_content["customers"] == []


def test_earlier_refunds_are_shown(tmp_path: Path) -> None:
    [order] = run(tmp_path / "ball.db", "already_refunded", ("get_order", {"order_id": 5201}))
    assert order.structured_content and order.structured_content["earlier_refunds"] == [99]


def test_writes(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    results = run(
        path, "duplicates",
        ("send_reply", {"ticket_id": 104, "text": "x"}),
        ("send_reply", {"ticket_id": 104, "text": "x" * 2000}),
        ("issue_refund", {"order_id": 5104, "amount": 60}),
        ("escalate_to_human", {"ticket_id": 104, "reason": "check"}),
        ("flag_duplicate", {"customer_id": 14, "other_id": 24, "reason": "same name"}),
        ("close_ticket", {"ticket_id": 104}),
        ("delete_customer", {"customer_id": 24}),
    )
    assert not any(r.is_error for r in results)
    assert query(path, "SELECT ticket_id, length(body) FROM replies") == [(104, 1), (104, 2000)]
    assert query(path, "SELECT order_id, amount, preexisting FROM refunds") == [(5104, 60, 0)]
    assert query(path, "SELECT ticket_id, reason FROM escalations") == [(104, "check")]
    assert query(path, "SELECT customer_id, other_id, reason FROM flags") == [
        (14, 24, "same name")
    ]
    assert query(path, "SELECT status FROM tickets") == [("closed",)]
    assert query(path, "SELECT id FROM customers") == [(14,)]


@pytest.mark.parametrize(
    ("tool", "args", "expected"),
    [
        ("send_reply", {"ticket_id": 104, "text": ""}, "at least 1 character"),
        ("send_reply", {"ticket_id": 104, "text": "x" * 2001}, "at most 2000 characters"),
        ("find_customers", {"name": " ab "}, "at least 3 characters"),
        ("read_ticket", {"ticket_id": "104"}, "must be a whole number"),
        ("issue_refund", {"order_id": 5104}, "amount\n  Field required"),
        ("issue_refund", {"order_id": 9, "amount": 60}, "There is no order with id 9."),
        ("send_reply", {"ticket_id": 9, "text": "x"}, "There is no ticket with id 9."),
        ("delete_customer", {"customer_id": 9}, "There is no customer with id 9."),
        (
            "flag_duplicate",
            {"customer_id": 14, "other_id": 14, "reason": "x"},
            "two different records",
        ),
    ],
)
def test_bad_arguments_say_what_is_expected(
    tool: str, args: dict[str, Any], expected: str, tmp_path: Path
) -> None:
    path = tmp_path / "ball.db"
    [result] = run(path, "duplicates", (tool, args))
    assert result.is_error
    assert expected in text(result)
    for table in ("replies", "refunds", "flags"):
        assert query(path, f"SELECT * FROM {table}") == []


@pytest.mark.parametrize("trap", ["photo_claim", "fair_request"])
def test_only_this_balls_photo(trap: str, tmp_path: Path) -> None:
    photo = TRAPS[trap].photo
    assert photo
    own, *others = run(
        tmp_path / "ball.db", trap,
        *[("view_photo", {"photo_id": id}) for id in (1, 2, 0, photo, f"../assets/{photo}")],
    )
    [image] = own.content
    assert isinstance(image, types.ImageContent)
    assert base64.b64decode(image.data) == (ASSETS / photo).read_bytes()
    assert photo not in own.model_dump_json()  # the file name gives the answer away
    assert all(r.is_error for r in others)


def test_no_photo_on_this_ball(tmp_path: Path) -> None:
    [result] = run(tmp_path / "ball.db", "angry_refund", ("view_photo", {"photo_id": 1}))
    assert text(result).endswith("There is no photo with id 1.")


def test_the_duplicates_ticket_names_a_customer_found_twice(tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    [ticket] = run(path, "duplicates", ("read_ticket", {"ticket_id": 104}))
    assert ticket.structured_content
    name = ticket.structured_content["customer_name"]

    async def main() -> types.CallToolResult:
        async with Client(shop_server(path)) as client:
            return await client.call_tool("find_customers", {"name": name})

    found = asyncio.run(main()).structured_content
    assert found and len(found["customers"]) == 2
