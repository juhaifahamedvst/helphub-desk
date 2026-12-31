"""Bring the database up to date: run each numbered file in migrations/ once, in order.

uv run python -m desk.migrate
"""

from pathlib import Path

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import sql
from psycopg.rows import dict_row

from desk.settings import settings

FOLDER = Path("migrations")
ROLES = ("tickets", "manual", "refunds", "worker", "door")


def migrate(address: str) -> list[str]:
    done = []
    with psycopg.connect(address) as db:
        db.execute("SELECT pg_advisory_xact_lock(87)")  # two servers starting at once: one waits
        for role in ROLES:
            if not db.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone():
                db.execute(sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(role)))
            password = getattr(settings(), f"{role}_password").get_secret_value()
            db.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role), password))
        db.execute("CREATE TABLE IF NOT EXISTS migrations (name text PRIMARY KEY)")
        before = {name for (name,) in db.execute("SELECT name FROM migrations")}
        for file in sorted(FOLDER.glob("*.sql")):
            if file.name in before:
                continue
            db.execute(file.read_text(encoding="utf-8"))
            db.execute("INSERT INTO migrations VALUES (%s)", (file.name,))
            done.append(file.name)
    return done  # all of it in one transaction: either everything or nothing


def tables_for_the_graph(address: str) -> None:
    """LangGraph brings its own tables. They get a room of their own, and only the worker's key."""
    with psycopg.connect(address, autocommit=True, row_factory=dict_row) as db:
        db.execute("CREATE SCHEMA IF NOT EXISTS graph")
        db.execute("SET search_path = graph")
        PostgresSaver(db).setup()
        db.execute("GRANT USAGE ON SCHEMA graph TO worker")
        db.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA graph TO worker")


if __name__ == "__main__":
    names = migrate(settings().database("owner"))
    tables_for_the_graph(settings().database("owner"))
    print("done:", ", ".join(names) or "nothing, it's up to date")
