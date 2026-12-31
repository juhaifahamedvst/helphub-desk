"""The worker: takes one ticket after the other and lets the team work on it.

uv run python -m desk.worker

It asks the table what's to do. Two workers never take the same ticket, and if one of them dies,
the next one goes on after the last step that was finished.
"""

import asyncio
import logging
import signal
import tempfile
import time
from pathlib import Path
from typing import Any

import psycopg
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from psycopg.rows import DictRow, dict_row
from psycopg.types.json import Jsonb

from desk import agents, team, watch
from desk.forget import forget
from desk.loop import run
from desk.settings import settings

log = logging.getLogger("worker")
MOST_TRIES = 3
ALIVE = Path(tempfile.gettempdir()) / "worker-alive"  # Docker looks at how old this file is
NEXT = """SELECT * FROM tickets WHERE state IN ('new', 'said') ORDER BY changed LIMIT 1
FOR NO KEY UPDATE SKIP LOCKED"""  # FOR UPDATE would block our own notes in "steps"
type Db = psycopg.AsyncConnection[DictRow]
type Team = CompiledStateGraph[team.State, None, team.State, team.State]


async def what_next(graph: Team, ticket: DictRow, answer: dict[str, Any] | None) -> Any:
    """Begin, go on after a crash, or hand over the team lead's answer? The saved state knows."""
    saved = await graph.aget_state(thread(ticket["ticket"]))
    if not saved.values:
        return {key: ticket[key] for key in ("ticket", "account", "text")}
    if saved.interrupts:
        asked = saved.interrupts[0].value["request"]
        if answer is None or answer["request"] != asked:
            raise LookupError(f"there's no answer about {asked}")
        return Command(resume={key: answer[key] for key in ("yes", "who", "words", "slip")})
    return None  # "go on where you were"


def thread(ticket: int) -> Any:
    return {"configurable": {"thread_id": f"ticket-{ticket}"}, "recursion_limit": 30}


async def work_on(db: Db, notes: Db, graph: Team, ticket: DictRow) -> None:
    number = ticket["ticket"]
    found = await db.execute("SELECT * FROM answers WHERE ticket = %s", (number,))
    with watch.step("ticket", ticket=number, account=ticket["account"]):
        start = await what_next(graph, ticket, await found.fetchone())
        steps = graph.astream(start, thread(number), stream_mode="updates", durability="sync")
        async for step in steps:
            for name in step:
                if name == "__metadata__":  # a step from before a crash that isn't done again
                    continue
                name = "waits for a team lead" if name == "__interrupt__" else name
                await notes.execute("INSERT INTO steps VALUES (DEFAULT, %s, %s)", (number, name))
    now = await graph.aget_state(thread(number))
    if not (now.interrupts or "end" in now.values):
        raise LookupError("the graph has stopped, but not at an end. Was a step renamed?")
    question = now.interrupts[0].value if now.interrupts else None
    state = "waiting" if question else {"reply": "answered"}.get(now.values["end"], "person")
    await db.execute(
        "UPDATE tickets SET state = %s, letters = %s, note = %s, question = %s, facts = %s,"
        " changed = now() WHERE ticket = %s",
        (state, Jsonb(now.values.get("letters", [])), now.values.get("note", ""), Jsonb(question),
         Jsonb(now.values.get("findings", [])), number),
    )  # fmt: skip
    log.info("ticket %s: %s", number, state)


async def one_ticket(db: Db, notes: Db, graph: Team) -> bool:
    """True if there was something to do. The row stays locked as long as we work on it."""
    async with db.transaction():
        ticket = await (await db.execute(NEXT)).fetchone()
        if ticket is None:
            return False
        try:
            async with db.transaction():
                await work_on(db, notes, graph, ticket)
        except Exception as error:
            log.exception("ticket %s", ticket["ticket"])
            state = "broken" if ticket["tries"] + 1 >= MOST_TRIES else ticket["state"]
            await db.execute(
                "UPDATE tickets SET tries = tries + 1, state = %s, note = %s, changed = now()"
                " WHERE ticket = %s",
                (state, f"{type(error).__name__}: {error}"[:300], ticket["ticket"]),
            )
    return True


async def show_that_im_alive() -> None:
    while True:
        ALIVE.touch()
        await asyncio.sleep(5)


async def main() -> None:
    logging.basicConfig(level="INFO", format="%(asctime)s %(name)s: %(message)s")
    for chatty in ("httpx", "httpx2"):
        logging.getLogger(chatty).setLevel("WARNING")
    watch.start("worker")
    stop = asyncio.Event()
    for name in (signal.SIGTERM, signal.SIGINT):  # "please stop": finish this ticket, then go
        signal.signal(name, lambda *_: stop.set())
    where = settings().database("worker")
    connect = psycopg.AsyncConnection.connect
    graph_db = await connect(where, autocommit=True, row_factory=dict_row, prepare_threshold=0,
                             options="-c search_path=graph")  # fmt: skip
    db = await connect(where, autocommit=True, row_factory=dict_row)
    notes = await connect(where, autocommit=True, row_factory=dict_row)
    async with graph_db, db, notes:
        saver = AsyncPostgresSaver(graph_db)
        graph, cleaned = team.build(saver), 0.0
        await agents.model().ainvoke("Say hi.")  # wakes the model up before we count as ready
        alive = asyncio.create_task(show_that_im_alive())
        log.info("ready, version %s", settings().version)
        while not stop.is_set():
            if not await one_ticket(db, notes, graph):
                await asyncio.sleep(1)
            if time.monotonic() - cleaned > 3600:
                log.info("forgot %s old tickets", await forget(db, saver))
                cleaned = time.monotonic()
        alive.cancel()
    log.info("stopped")


if __name__ == "__main__":
    run(main())
