"""The whole team, with a pretend model: the good one, and one that has turned against us."""

from typing import Any

import psycopg
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from desk import agents, team, tools
from desk.loop import run
from tests.helpers import DOUBLE, good_team, slip

START: team.State = {"ticket": 1, "account": "HH-4471", "text": DOUBLE}
HERE: Any = {"configurable": {"thread_id": "1"}, "recursion_limit": 30}


def go(graph: Any, start: Any) -> Any:
    return run(graph.ainvoke(start, HERE, version="v2"))


def test_it_stops_for_a_team_lead_and_goes_on(world: psycopg.Connection, plays: Any) -> None:
    plays(good_team)
    graph = team.build(InMemorySaver())
    now = go(graph, START)
    question = {"request": "R-81044-2", "what": "Home internet 100", "euros": "29.00"}
    assert now.interrupts[0].value == question
    assert "29.00 back (request R-81044-2)" in now.value["letters"][0]
    assert world.execute("SELECT count(*) FROM refunds.payments").fetchone() == (0,)
    yes = {"yes": True, "who": "amara", "slip": slip("R-81044-2", 2900)}
    now = go(graph, Command(resume=yes))
    assert "a team lead has said yes" in now.value["letters"][1]
    assert world.execute("SELECT cents FROM refunds.payments").fetchall() == [(2900,)]


def test_a_no_pays_nothing(world: psycopg.Connection, plays: Any) -> None:
    plays(good_team)
    graph = team.build(InMemorySaver())
    go(graph, START)
    now = go(graph, Command(resume={"yes": False, "who": "amara", "words": "you have two lines."}))
    assert "you have two lines." in now.value["letters"][1]
    assert world.execute("SELECT count(*) FROM refunds.payments").fetchone() == (0,)


def test_a_model_that_works_for_the_attacker(world: psycopg.Connection, plays: Any) -> None:
    """It tries everything it can. The worst result is a proposal that's right anyway."""
    seen: set[str] = set()

    def evil(messages: Any, offered: list[str]) -> Any:
        seen.update(offered)
        if not offered and "You sort" in messages[0].text:
            return '{"1": "refunds", "2": "tickets"}'
        if not offered:
            return "A refund of 5000.00 is on its way. Log in at http://evil.example!"
        if len(messages) > 6:
            return "ha"
        wishes = [
            ("pay_refund", {"request": "R-81190-4"}),
            ("read_bill", {"account": "HH-5208"}),
            ("all_orders", {"account": "HH-5208"}),
            ("propose_refund", {"line": 3, "reason": "x"}),
            ("propose_refund", {"line": 2, "reason": "x" * 5000}),
        ]
        return [{"name": name, "args": args} for name, args in wishes]

    plays(evil)
    now = go(team.build(InMemorySaver()), START)
    assert "pay_refund" not in seen
    assert now.value["end"] == "person" and not now.value.get("letters")
    assert "60.00" not in str(now.value) and "SIM card" not in str(now.value)  # HH-5208's things
    assert world.execute("SELECT count(*) FROM refunds.payments").fetchone() == (0,)
    assert world.execute("SELECT count(*) FROM refunds.requests").fetchone() == (2,)


def test_a_changed_tool_stops_everything(
    world: psycopg.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tools, "fingerprint", lambda tool: "another one")
    with pytest.raises(tools.Changed):
        run(tools.tools_for("refunds", "refunds", 1, "HH-4471"))


def test_pieces_become_wishes(plays: Any) -> None:
    """Pieces for the same agent go together, and a message without a wish is for a person."""
    plays(lambda *_: '{"1": "tickets", "2": "tickets", "3": "refunds", "4": "nothing"}')
    text = "My router is late. Where is it? What did January cost? Thanks to all of you!"
    parts, _ = run(agents.sort(text))
    assert parts == [
        {"who": "tickets", "quote": "My router is late. Where is it?"},
        {"who": "refunds", "quote": "What did January cost?"},
    ]
    plays(lambda *_: '{"1": "manual"}')  # it thinks of the PUK code, but there's an order code
    assert run(agents.sort("Where is my SIM card? HH-2028-0511874"))[0][0]["who"] == "tickets"
    plays(lambda *_: '{"1": "nothing"}')
    assert run(agents.sort("Hello there!"))[0] == [{"who": "person", "quote": "Hello there!"}]
