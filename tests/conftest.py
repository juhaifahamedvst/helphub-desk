"""A real PostgreSQL, three real counters, and a pretend model. The .env isn't touched."""

import base64
import os
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import httpx
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PORTS = {"tickets": 18092, "manual": 18093, "refunds": 18094}
os.environ["DB_NAME"] = "helphub_test"
os.environ["SECRET"] = "only-for-tests-" * 3
os.environ["SECURE_COOKIE"] = "false"
os.environ["TRACES"] = os.environ.get("RUNNER_TEMP", "traces") + "/tests"
os.environ |= {f"{n.upper()}_URL": f"http://127.0.0.1:{p}/mcp" for n, p in PORTS.items()}
for signer in ("DESK", "DOOR"):
    key = Ed25519PrivateKey.generate()
    os.environ[f"{signer}_PRIVATE"] = base64.b64encode(key.private_bytes_raw()).decode()
    public = key.public_key().public_bytes_raw()
    os.environ[f"{signer}_PUBLIC"] = base64.b64encode(public).decode()

from langchain_core.language_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage, BaseMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402

from desk import agents, migrate, seed  # noqa: E402
from desk.settings import settings  # noqa: E402

type Script = Callable[[Sequence[BaseMessage], list[str]], str | list[dict[str, Any]]]


def owner() -> psycopg.Connection:
    return psycopg.connect(settings().database("owner"), autocommit=True)


@pytest.fixture(scope="session")
def database() -> Iterator[None]:
    everywhere = settings().database("owner").replace("dbname=helphub_test", "dbname=postgres")
    with psycopg.connect(everywhere, autocommit=True) as db:
        db.execute("DROP DATABASE IF EXISTS helphub_test WITH (FORCE)")
        db.execute("CREATE DATABASE helphub_test")
    migrate.migrate(settings().database("owner"))
    migrate.tables_for_the_graph(settings().database("owner"))
    yield


@pytest.fixture(scope="session")
def counters(database: None) -> Iterator[None]:
    """The three counters as programs of their own, as in real life."""
    programs = [
        subprocess.Popen([sys.executable, "-W", "ignore", "-m", f"desk.counters.{name}"])
        for name in PORTS
    ]
    for name in PORTS:
        for _ in range(100):
            try:
                assert httpx.post(settings().url(name)).status_code == 401  # no pass, no entry
                break
            except httpx.TransportError:
                time.sleep(0.1)
    yield
    for program in programs:
        program.kill()
        program.wait()


@pytest.fixture
def world(counters: None) -> Iterator[psycopg.Connection]:
    """A fresh world for each test, and the owner's key to look behind the counters."""
    seed.fill(settings().database("owner"))
    with owner() as db:
        db.execute("TRUNCATE desk.tickets, desk.answers, desk.steps, desk.staff, logbook CASCADE")
        for (name,) in db.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'graph'"
            " AND tablename NOT LIKE '%migr%'"
        ).fetchall():
            db.execute(f"TRUNCATE graph.{name}")
        yield db


class Pretend(BaseChatModel):
    """A model that does what the test says: it gives back words, or calls of tools."""

    script: Script
    tools: list[str] = []

    @property
    def _llm_type(self) -> str:
        return "pretend"

    def bind_tools(self, tools: Any, **_: Any) -> Any:
        return Pretend(script=self.script, tools=[tool.name for tool in tools])

    def _generate(self, messages: Any, *_: Any, **__: Any) -> ChatResult:
        said = self.script(messages, self.tools)
        if isinstance(said, str):
            answer = AIMessage(said)
        else:
            calls = [{"type": "tool_call", "id": f"c{n}"} | call for n, call in enumerate(said)]
            answer = AIMessage("", tool_calls=calls)
        return ChatResult(generations=[ChatGeneration(message=answer)])


@pytest.fixture
def plays(monkeypatch: pytest.MonkeyPatch) -> Callable[[Script], None]:
    def play(script: Script) -> None:
        monkeypatch.setattr(agents, "model", lambda **_: Pretend(script=script))

    return play
