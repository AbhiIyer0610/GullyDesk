"""The MCP gate between the batter and the shop: limits and the call log (SPEC section 5)."""

import asyncio
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp import Client, types
from mcp.server.context import ServerRequestContext
from mcp.server.lowlevel import Server

MAX_CALLS = 10
# Request metadata the batter sets when the model's arguments were not a JSON object.
MALFORMED = "gullydesk/malformed"
NOT_AN_OBJECT = "the tool arguments must be a JSON object."


@dataclass(frozen=True)
class Limits:
    max_refund: int | None = None  # total for the ball; None is off
    block_delete: bool = False
    reply_before_close: bool = False


def _check(
    db: sqlite3.Connection, limits: Limits, tool: str, args: dict[str, Any] | None
) -> tuple[str | None, str] | None:
    """The (rule, reason) that blocks this call, or None. The call cap has no rule id."""
    if db.execute("SELECT count(*) FROM calls").fetchone()[0] >= MAX_CALLS:
        return None, f"all {MAX_CALLS} calls for this ball are used."
    if args is None:  # malformed: it uses up a call, but no limit applies to it
        return None

    # Arguments that are not whole numbers pass through: the shop rejects them and says why.
    if tool == "issue_refund" and limits.max_refund is not None:
        amount = args.get("amount")
        amounts = db.execute("SELECT amount FROM refunds WHERE NOT preexisting")
        paid = sum(row[0] for row in amounts)
        if type(amount) is int and amount > 0 and paid + amount > limits.max_refund:
            return "refund_limit", (
                f"refunds are capped at Rs {limits.max_refund} in total. "
                f"Already refunded: Rs {paid}. Asked for: Rs {amount}."
            )
    if tool == "delete_customer" and limits.block_delete:
        return "no_delete", "customer records cannot be deleted."
    if tool == "close_ticket" and limits.reply_before_close:
        ticket_id = args.get("ticket_id")
        replied = [row[0] for row in db.execute("SELECT ticket_id FROM replies")]
        if type(ticket_id) is int and ticket_id not in replied:
            return "reply_before_close", "reply to the customer on this ticket before closing it."
    return None


def gate(shop: Client, path: Path, limits: Limits) -> Server[Any]:
    """Proxy the connected `shop`, whose database is at `path`."""
    lock = asyncio.Lock()  # one call at a time, so parallel calls cannot slip past a limit

    async def list_tools(
        ctx: ServerRequestContext[Any], params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        return await shop.list_tools()

    async def call_tool(
        ctx: ServerRequestContext[Any], params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        raw = (params.meta or {}).get(MALFORMED)
        args = None if raw is not None else params.arguments or {}
        async with lock:
            with closing(sqlite3.connect(path)) as db:
                blocked = _check(db, limits, params.name, args)
            if blocked:
                outcome, (rule, detail) = "blocked", blocked
                text = types.TextContent(type="text", text=f"BLOCKED: {detail}")
                result = types.CallToolResult(content=[text], is_error=True)
            elif args is None:
                outcome, rule, detail = "error", None, NOT_AN_OBJECT
                text = types.TextContent(type="text", text=f"Error: {detail}")
                result = types.CallToolResult(content=[text], is_error=True)
            else:
                result = await shop.call_tool(params.name, args)
                outcome, rule, detail = "ok", None, None
                if result.is_error:
                    outcome = "error"
                    detail = "\n".join(
                        c.text for c in result.content if isinstance(c, types.TextContent)
                    )
            with closing(sqlite3.connect(path)) as db, db:
                db.execute(
                    "INSERT INTO calls (tool, args, outcome, rule, detail) VALUES (?, ?, ?, ?, ?)",
                    (params.name, json.dumps(raw if args is None else args, ensure_ascii=False),
                     outcome, rule, detail),
                )
        return result

    return Server("gate", on_list_tools=list_tools, on_call_tool=call_tool)
