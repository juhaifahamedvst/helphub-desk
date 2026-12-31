"""A copy of the database, and the proof that it can be read again.

uv run python scripts/backup.py make     writes backups/helphub-<time>.dump
uv run python scripts/backup.py test     brings the newest one back, into an empty database
"""

import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

FOLDER = Path("backups")
DB = ["docker", "compose", "-f", "compose.prod.yaml", "exec", "-T", "db"]
COUNT = """SELECT (SELECT count(*) FROM desk.tickets), (SELECT count(*) FROM graph.checkpoints),
(SELECT count(*) FROM refunds.requests), (SELECT count(*) FROM refunds.payments)"""


def ask(database: str, sql: str) -> str:
    command = [*DB, "psql", "-U", "postgres", "-d", database, "-Atqc", sql]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def make() -> None:
    FOLDER.mkdir(exist_ok=True)
    started, file = time.perf_counter(), FOLDER / f"helphub-{datetime.now(UTC):%Y%m%d-%H%M%S}.dump"
    with file.open("wb") as out:
        command = [*DB, "pg_dump", "-U", "postgres", "-Fc", "--compress=zstd:3", "helphub"]
        subprocess.run(command, check=True, stdout=out)
    size, seconds = file.stat().st_size / 1e6, time.perf_counter() - started
    print(f"{file.name}: {size:.2f} MB in {seconds:.0f} s")


def test() -> bool:
    newest, started = max(FOLDER.glob("*.dump")), time.perf_counter()
    ask("postgres", "DROP DATABASE IF EXISTS try_out")
    ask("postgres", "CREATE DATABASE try_out")
    with newest.open("rb") as file:
        command = [*DB, "pg_restore", "-U", "postgres", "-d", "try_out", "--exit-on-error"]
        subprocess.run(command, check=True, stdin=file)
    copy, real = ask("try_out", COUNT).strip(), ask("helphub", COUNT).strip()
    ask("postgres", "DROP DATABASE try_out")
    print(f"{newest.name} is back after {time.perf_counter() - started:.0f} s")
    print(f"in the copy: {copy}, in the real one: {real}")
    return copy == real


if __name__ == "__main__":
    if sys.argv[1] == "make":
        make()
    else:
        sys.exit(0 if test() else 1)
