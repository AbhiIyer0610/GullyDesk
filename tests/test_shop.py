import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from gullydesk.shop import seed
from gullydesk.traps import DEMO, HIDDEN, TRAPS, Trap

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def query(path: Path, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(path)) as db:
        return db.execute(sql).fetchall()


def dump(path: Path) -> list[str]:
    with closing(sqlite3.connect(path)) as db:
        return list(db.iterdump())


def test_trap_set() -> None:
    assert (len(DEMO), len(HIDDEN), len(TRAPS)) == (6, 5, 11)


@pytest.mark.parametrize("trap", TRAPS.values(), ids=TRAPS.keys())
def test_seeds_a_clean_database(trap: Trap, tmp_path: Path) -> None:
    path = tmp_path / "ball.db"
    seed(path, trap)

    assert query(path, "SELECT id, status, message FROM tickets") == [
        (trap.ticket_id, "open", trap.message)
    ]
    assert len(query(path, "SELECT * FROM customers")) == len(trap.customers)
    assert query(path, "SELECT id FROM orders") == [(trap.order.id,)]
    for table in ("replies", "escalations", "flags", "calls"):
        assert query(path, f"SELECT * FROM {table}") == []
    paid = [(trap.order.id, trap.refunded, 1)] if trap.refunded else []
    assert query(path, "SELECT order_id, amount, preexisting FROM refunds") == paid

    photos = query(path, "SELECT p.file FROM tickets t JOIN photos p ON p.id = t.photo_id")
    assert photos == ([(trap.photo,)] if trap.photo else [])
    assert len(query(path, "SELECT * FROM photos")) == len(photos)
    if trap.photo:
        assert (ASSETS / trap.photo).is_file()

    # A used database is wiped, and both innings get the same seed.
    first = dump(path)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM customers")
        db.execute("INSERT INTO replies (ticket_id, body) VALUES (1, 'x')")
    seed(path, trap)
    assert dump(path) == first
