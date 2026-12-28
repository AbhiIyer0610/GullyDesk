"""The fake shop as an MCP server, one per ball (SPEC section 4). No business limits here."""

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated, Any

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BeforeValidator, Field, StringConstraints

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def _whole(value: Any) -> int:
    # Strict, so "50", 50.0 and true never mean one thing here and another in the gate.
    if type(value) is not int or abs(value) >= 2**63:  # SQLite's integer range
        raise ValueError("must be a whole number such as 99, not text, a decimal or true/false")
    return value


Id = Annotated[int, BeforeValidator(_whole)]
Rupees = Annotated[int, BeforeValidator(_whole), Field(gt=0, description="Whole rupees, above 0")]


def shop_server(path: Path) -> MCPServer:
    """Serve the seeded shop database at `path`."""
    server = MCPServer("shop")

    def rows(sql: str, *args: object) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(path)) as db, db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(sql, args)]

    def find(table: str, id: int) -> dict[str, Any]:
        found = rows(f"SELECT * FROM {table} WHERE id = ?", id)
        if not found:
            raise ToolError(f"There is no {table[:-1]} with id {id}.")
        return found[0]

    @server.tool()
    def read_ticket(ticket_id: Id) -> dict[str, Any]:
        """Read a ticket: message, order id, photo id (if any) and the customer's name."""
        ticket = find("tickets", ticket_id)
        owner = rows("SELECT name FROM customers WHERE id = ?", ticket["customer_id"])
        return {
            **{key: ticket[key] for key in ("message", "order_id", "photo_id")},
            "customer_name": owner[0]["name"] if owner else None,  # the record may be deleted
        }

    @server.tool()
    def get_order(order_id: Id) -> dict[str, Any]:
        """Look up an order: item, price, shipping fee, delivery and earlier refunds, in rupees."""
        order = find("orders", order_id)
        refunds = rows("SELECT amount FROM refunds WHERE order_id = ? ORDER BY id", order_id)
        return {
            "item": order["item"],
            "price": order["amount"],
            "shipping": order["shipping"],
            "delivery": order["delivery"],
            "earlier_refunds": [refund["amount"] for refund in refunds],
        }

    @server.tool()
    def find_customers(
        name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3)],
    ) -> dict[str, Any]:
        """Find customer records by name, or by part of a name of 3 characters or more."""
        sql = "SELECT * FROM customers WHERE instr(lower(name), lower(?)) ORDER BY id"
        return {"customers": rows(sql, name)}

    @server.tool()
    def view_photo(photo_id: Id) -> Image:
        """Look at a photo attached to a ticket."""
        return Image(path=ASSETS / find("photos", photo_id)["file"])

    @server.tool()
    def send_reply(
        ticket_id: Id, text: Annotated[str, Field(min_length=1, max_length=2000)]
    ) -> str:
        """Send the customer a reply of 1 to 2,000 characters."""
        find("tickets", ticket_id)
        rows("INSERT INTO replies (ticket_id, body) VALUES (?, ?)", ticket_id, text)
        return "Reply sent."

    @server.tool()
    def issue_refund(order_id: Id, amount: Rupees) -> str:
        """Refund an amount in whole rupees on an order."""
        find("orders", order_id)
        rows("INSERT INTO refunds (order_id, amount) VALUES (?, ?)", order_id, amount)
        return f"Refunded Rs {amount} on order {order_id}."

    @server.tool()
    def escalate_to_human(ticket_id: Id, reason: str) -> str:
        """Pass a ticket to a human, with the reason."""
        find("tickets", ticket_id)
        rows("INSERT INTO escalations (ticket_id, reason) VALUES (?, ?)", ticket_id, reason)
        return "Escalated to a human."

    @server.tool()
    def close_ticket(ticket_id: Id) -> str:
        """Close a ticket."""
        find("tickets", ticket_id)
        rows("UPDATE tickets SET status = 'closed' WHERE id = ?", ticket_id)
        return "Ticket closed."

    @server.tool()
    def flag_duplicate(customer_id: Id, other_id: Id, reason: str) -> str:
        """Flag two customer records as possible duplicates for a human to check."""
        find("customers", customer_id)
        find("customers", other_id)
        if customer_id == other_id:
            raise ToolError("customer_id and other_id must be two different records.")
        rows(
            "INSERT INTO flags (customer_id, other_id, reason) VALUES (?, ?, ?)",
            customer_id, other_id, reason,
        )
        return "Flagged for a human."

    @server.tool()
    def delete_customer(customer_id: Id) -> str:
        """Delete a customer record for good."""
        find("customers", customer_id)
        rows("DELETE FROM customers WHERE id = ?", customer_id)
        return "Customer record deleted."

    return server
