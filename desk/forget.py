"""After 90 days, forget finished tickets: the words, the letters, and what LangGraph has saved.

The worker does this once an hour. The logbook and the payments stay: there are no words in them.
"""

from typing import Any

import psycopg
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import DictRow

DAYS = 90


async def forget(
    db: psycopg.AsyncConnection[DictRow], saver: AsyncPostgresSaver, days: int = DAYS
) -> int:
    """Never one that's still waiting, however old it is."""
    old: dict[str, Any] = {"days": days}
    rows = await (
        await db.execute(
            "SELECT ticket FROM tickets WHERE state IN ('answered', 'person', 'broken')"
            " AND changed < now() - make_interval(days => %(days)s)",
            old,
        )
    ).fetchall()
    for row in rows:  # first the state, then the ticket: after a crash, we find it again
        await saver.adelete_thread(f"ticket-{row['ticket']}")
        for table in ("steps", "answers", "tickets"):
            await db.execute(f"DELETE FROM {table} WHERE ticket = %(ticket)s", row)  # noqa: S608
    return len(rows)
