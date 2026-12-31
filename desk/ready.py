"""Before a release: does this version still know each ticket that's waiting for a team lead?

uv run python -m desk.ready

If a step was renamed, LangGraph gives no error. The yes just disappears. So we ask before.
"""

import logging
import sys

import psycopg
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row

from desk import team
from desk.loop import run
from desk.settings import settings
from desk.worker import thread


async def lost_tickets() -> tuple[int, list[int]]:
    where = settings().database("worker")
    async with (
        await psycopg.AsyncConnection.connect(where, autocommit=True, row_factory=dict_row) as db,
        await psycopg.AsyncConnection.connect(
            where, autocommit=True, row_factory=dict_row, options="-c search_path=graph"
        ) as graph_db,
    ):
        graph = team.build(AsyncPostgresSaver(graph_db))
        rows = await (
            await db.execute("SELECT ticket FROM tickets WHERE state = 'waiting' ORDER BY ticket")
        ).fetchall()
        numbers = [row["ticket"] for row in rows]
        lost = [n for n in numbers if not (await graph.aget_state(thread(n))).interrupts]
    return len(numbers), lost


if __name__ == "__main__":
    logging.basicConfig(level="WARNING")
    waiting, lost = run(lost_tickets())
    print(f"{waiting} tickets are waiting for a team lead, {len(lost)} would be lost", *lost)
    sys.exit(1 if lost else 0)
