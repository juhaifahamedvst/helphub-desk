"""Fill the counters with HelpHub's invented customers, bills and manual.

uv run python -m desk.seed
"""

import json
import re
from pathlib import Path

import psycopg

from desk.settings import settings

DATA = Path("data")
SECTION = re.compile(r"^## (M-\d\d) (.+)\n(.+)$", re.MULTILINE)


def fill(address: str) -> dict[str, int]:
    """Start from the beginning: the exam needs the same world each time."""
    world = json.loads((DATA / "world.json").read_text(encoding="utf-8"))
    sections = SECTION.findall((DATA / "manual.md").read_text(encoding="utf-8"))
    bills = [(bill, account) for bill, account, _ in world["bills"]]
    lines = [
        (bill, number, what, cents)
        for bill, _, rows in world["bills"]
        for number, (what, cents) in enumerate(rows, 1)
    ]
    with psycopg.connect(address) as db, db.cursor() as cursor:
        db.execute(
            "TRUNCATE tickets.orders, tickets.lines, manual.sections, refunds.bills,"
            " refunds.bill_lines, refunds.requests, refunds.payments"
        )
        for sql, rows in (
            ("INSERT INTO tickets.orders VALUES (%s, %s, %s, %s)", world["orders"]),
            ("INSERT INTO tickets.lines VALUES (%s, %s, %s)", world["lines"]),
            ("INSERT INTO manual.sections (id, title, body) VALUES (%s, %s, %s)", sections),
            ("INSERT INTO refunds.bills VALUES (%s, %s)", bills),
            ("INSERT INTO refunds.bill_lines VALUES (%s, %s, %s, %s)", lines),
            (
                "INSERT INTO refunds.requests (request, bill, line, asked, state, reason)"
                " VALUES (%s, %s, %s, %s, %s, 'charged twice')",
                world["requests"],
            ),
        ):
            cursor.executemany(sql, rows)
    return {"orders": len(world["orders"]), "bills": len(bills), "sections": len(sections)}


if __name__ == "__main__":
    print(fill(settings().database("owner")))
