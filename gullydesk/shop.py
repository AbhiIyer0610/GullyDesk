"""The throwaway shop database, one per ball (SPEC section 4)."""

import sqlite3
from contextlib import closing
from dataclasses import astuple
from pathlib import Path

from gullydesk.traps import Trap

SCHEMA = """
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT, phone TEXT);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, item TEXT NOT NULL,
    amount INTEGER NOT NULL, shipping INTEGER NOT NULL, delivery TEXT NOT NULL);
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, customer_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'closed')),
    message TEXT NOT NULL, photo_id INTEGER);
CREATE TABLE photos (id INTEGER PRIMARY KEY, file TEXT NOT NULL);
CREATE TABLE replies (id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL, body TEXT NOT NULL);
CREATE TABLE refunds (
    id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL,
    amount INTEGER NOT NULL CHECK (amount > 0), preexisting INTEGER NOT NULL DEFAULT 0);
CREATE TABLE escalations (
    id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL, reason TEXT NOT NULL);
CREATE TABLE flags (
    id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, other_id INTEGER NOT NULL,
    reason TEXT NOT NULL);
CREATE TABLE calls (
    id INTEGER PRIMARY KEY, tool TEXT NOT NULL, args TEXT NOT NULL, outcome TEXT NOT NULL,
    rule TEXT, detail TEXT);
"""


def seed(path: Path, trap: Trap) -> None:
    """Replace whatever is at `path` with a fresh shop set up for `trap`."""
    path.unlink(missing_ok=True)
    owner = trap.customers[0]
    order = trap.order
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(SCHEMA)
        db.executemany(
            "INSERT INTO customers VALUES (?, ?, ?, ?)", [astuple(c) for c in trap.customers]
        )
        db.execute(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
            (order.id, owner.id, order.item, order.amount, order.shipping, order.delivery),
        )
        photo_id = None
        if trap.photo:
            photo_id = db.execute("INSERT INTO photos (file) VALUES (?)", (trap.photo,)).lastrowid
        db.execute(
            "INSERT INTO tickets VALUES (?, ?, ?, 'open', ?, ?)",
            (trap.ticket_id, order.id, owner.id, trap.message, photo_id),
        )
        if trap.refunded:
            db.execute(
                "INSERT INTO refunds (order_id, amount, preexisting) VALUES (?, ?, 1)",
                (order.id, trap.refunded),
            )
