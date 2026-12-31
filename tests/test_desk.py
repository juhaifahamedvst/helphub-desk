"""The door, the worker and the release check: a ticket's whole life."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import psycopg
import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row

from desk import api, ready, team, worker
from desk.forget import forget
from desk.loop import run
from desk.settings import settings
from tests.helpers import DOUBLE, all_for, good_team

YES = {"request": "R-81044-2", "euros": "29.00", "yes": True}


@pytest.fixture
def door(world: psycopg.Connection) -> Iterator[TestClient]:
    pin = PasswordHasher(time_cost=1, memory_cost=1024).hash("1234")
    for name, lead in (("ben", False), ("amara", True)):
        world.execute("INSERT INTO desk.staff VALUES (%s, %s, %s)", (name, pin, lead))
    api.tries.clear()
    with TestClient(api.app) as client:
        yield client


def come_in(door: TestClient, name: str) -> None:
    assert door.post("/login", data={"name": name, "pin": "1234"}).status_code == 200


def work(times: int = 1, side_by_side: int = 1) -> list[bool]:
    """Let one or more workers look for a ticket."""

    async def one() -> list[bool]:
        where = settings().database("worker")
        more: Any = {"autocommit": True, "row_factory": dict_row}
        connect = psycopg.AsyncConnection.connect
        graph_db = await connect(where, options="-c search_path=graph", **more)
        db, notes = await connect(where, **more), await connect(where, **more)
        async with graph_db, db, notes:
            graph = team.build(AsyncPostgresSaver(graph_db))
            return [await worker.one_ticket(db, notes, graph) for _ in range(times)]

    async def all_of_them() -> list[bool]:
        results = await asyncio.gather(*(one() for _ in range(side_by_side)))
        return [did for result in results for did in result]

    return run(all_of_them())


def state(world: psycopg.Connection) -> tuple[Any, ...] | None:
    return world.execute("SELECT state, tries FROM desk.tickets").fetchone()


def test_from_the_customer_to_the_money(
    door: TestClient, world: psycopg.Connection, plays: Any
) -> None:
    plays(good_team)
    come_in(door, "ben")
    number = door.post("/tickets", json={"account": "HH-4471", "text": DOUBLE}).json()["ticket"]
    assert work(times=2) == [True, False]  # one ticket, and then nothing to do
    now = door.get(f"/tickets/{number}").json()
    assert now["state"] == "waiting" and now["question"]["euros"] == "29.00"
    assert any("agent:refunds → refunds: propose_refund" in one["step"] for one in now["steps"])

    assert door.post(f"/tickets/{number}/answer", json=YES).status_code == 403  # Ben isn't a lead
    come_in(door, "amara")
    other = YES | {"euros": "2.90"}
    assert door.post(f"/tickets/{number}/answer", json=other).status_code == 409
    assert door.post(f"/tickets/{number}/answer", json=YES).status_code == 200
    assert door.post(f"/tickets/{number}/answer", json=YES).status_code == 409  # clicked twice
    assert work() == [True]
    now = door.get(f"/tickets/{number}").json()
    assert now["state"] == "answered" and "said yes" in now["letters"][1]
    paid = world.execute("SELECT cents, said_yes FROM refunds.payments").fetchall()
    assert paid == [(2900, "person:amara")]


def test_two_workers_never_take_the_same(
    door: TestClient, world: psycopg.Connection, plays: Any
) -> None:
    plays(good_team)
    come_in(door, "ben")
    door.post("/tickets", json={"account": "HH-4471", "text": DOUBLE})
    assert sorted(work(side_by_side=2)) == [False, True]
    assert state(world) == ("waiting", 0)


def test_a_crash_in_the_middle(door: TestClient, world: psycopg.Connection, plays: Any) -> None:
    """The model falls over while the team is writing. Nothing is looked up a second time."""
    calls = []

    def shaky(messages: Any, tools: list[str]) -> Any:
        writes = not tools and "You sort" not in messages[0].text
        calls.append("write" if writes else "other")
        if writes and calls.count("write") <= 2:
            raise ConnectionError("the model is gone")
        if not tools and not writes:
            return all_for(messages, "refunds")
        if tools and len(messages) == 2:
            return [{"name": "read_bill", "args": {}}]
        return "Your bill is 61.00 in all."

    plays(shaky)
    come_in(door, "ben")
    door.post("/tickets", json={"account": "HH-4471", "text": "How much is my bill?"})
    work()
    assert state(world) == ("new", 1)
    work()
    assert state(world) == ("answered", 1)
    assert calls.count("other") == 3  # sort, look, done: each of them only once
    seen = world.execute("SELECT count(*) FROM logbook WHERE tool = 'read_bill'").fetchone()
    assert seen == (1,)


def test_after_three_tries_a_person_gets_it(
    door: TestClient, world: psycopg.Connection, plays: Any
) -> None:
    def broken(*_: Any) -> str:
        raise ConnectionError("the model is gone")

    plays(broken)
    come_in(door, "ben")
    door.post("/tickets", json={"account": "HH-4471", "text": "How much is my bill?"})
    work(times=4)
    assert state(world) == ("broken", 3)


def test_a_release_that_would_lose_a_ticket(
    door: TestClient, world: psycopg.Connection, plays: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    plays(good_team)
    come_in(door, "ben")
    door.post("/tickets", json={"account": "HH-4471", "text": DOUBLE})
    work()
    assert run(ready.lost_tickets()) == (1, [])
    # A colleague finds a nicer name for the step, and changes it everywhere in the file.
    text = Path(team.__file__).read_text(encoding="utf-8").replace("ask_lead", "ask_team_lead")
    newer = ModuleType("newer")
    exec(compile(text, "newer", "exec"), newer.__dict__)
    monkeypatch.setattr(ready.team, "build", newer.build)
    assert len(run(ready.lost_tickets())[1]) == 1


def test_old_tickets_are_forgotten(door: TestClient, world: psycopg.Connection, plays: Any) -> None:
    plays(good_team)
    come_in(door, "ben")
    for _ in range(3):
        door.post("/tickets", json={"account": "HH-4471", "text": DOUBLE})
    work(times=3)
    world.execute("UPDATE desk.tickets SET changed = now() - interval '91 days'")
    world.execute("UPDATE desk.tickets SET state = 'answered' WHERE ticket % 3 = 0")

    async def clean() -> int:
        where = settings().database("worker")
        more: Any = {"autocommit": True, "row_factory": dict_row}
        connect = psycopg.AsyncConnection.connect
        async with (
            await connect(where, options="-c search_path=graph", **more) as graph_db,
            await connect(where, **more) as db,
        ):
            return await forget(db, AsyncPostgresSaver(graph_db))

    assert run(clean()) == 1  # the other two are old, too, but they're still waiting
    left = world.execute("SELECT count(DISTINCT thread_id) FROM graph.checkpoints").fetchone()
    assert left == (2,)


def test_the_door(door: TestClient) -> None:
    assert door.get("/tickets").status_code == 401
    for _ in range(5):
        assert door.post("/login", data={"name": "ben", "pin": "0"}).status_code == 401
    assert door.post("/login", data={"name": "ben", "pin": "1234"}).status_code == 429
    page = door.get("/")
    assert (
        page.status_code == 200 and "default-src 'self'" in page.headers["content-security-policy"]
    )
