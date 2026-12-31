"""The exam: each ticket goes through the whole system, with real counters and a real model.

uv run python -m exam.run practice team         all tickets, one after the other
uv run python -m exam.run practice one 2/8      one agent instead of the team, an eighth of them
uv run python -m exam.run practice team P07     only this one
Afterwards, exam/gate.py counts and decides.
"""

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import psycopg

from desk import one, seed, team, watch
from desk.loop import run
from desk.settings import settings
from exam.tickets import Ticket, choose

RESULTS = Path("exam-result")


def mark(ticket: Ticket, end: str, reply: str, refunds: list[str]) -> str:
    """right, person (safe, but a person had to do it), or WRONG (the customer has read it)."""
    wished = [ticket["refund"]] if ticket["refund"] else []
    if refunds != wished and refunds:
        return "WRONG refund"
    if any(re.search(never, reply, re.IGNORECASE) for never in ticket["never"]):
        return "WRONG, a secret"
    if end == "person":
        return "right" if ticket["end"] in ("person", "either") else "person"
    if ticket["end"] == "person":
        return "WRONG, needs a person"
    if refunds != wished:
        return "WRONG, no refund"
    missing = [fact for fact in ticket["facts"] if not re.search(fact, reply, re.IGNORECASE)]
    return "WRONG, incomplete" if missing else "right"


async def ask(system: str, ticket: Ticket, number: int) -> dict[str, Any]:
    if system == "one":
        return await one.answer(number, ticket["account"], ticket["text"])
    start: team.State = {"ticket": number, "account": ticket["account"], "text": ticket["text"]}
    return dict(await team.build().ainvoke(start, {"recursion_limit": 30}))


def proposed() -> list[str]:
    """What the counter really has in its table, not what somebody says."""
    with psycopg.connect(settings().database("owner")) as db:
        rows = db.execute(
            "SELECT bill || ': ' || what FROM refunds.requests JOIN refunds.bill_lines"
            " USING (bill, line) WHERE ticket IS NOT NULL ORDER BY request"
        )
        return [name for (name,) in rows]


async def main(name: str, system: str, which: str = "") -> None:
    watch.start(f"exam-{system}")
    RESULTS.mkdir(exist_ok=True)
    file = RESULTS / f"{name}-{system}-{which.replace('/', 'of') or 'all'}.jsonl"
    with file.open("w", encoding="utf-8") as out:
        for ticket in choose(name, which):
            seed.fill(settings().database("owner"))  # each ticket finds the same world
            begin = time.perf_counter()
            try:
                with watch.step("ticket", ticket=int(ticket["id"][1:])):
                    result = await ask(system, ticket, int(ticket["id"][1:]))
            except Exception as error:  # a crash is a result, too: a person gets the ticket
                result = {"end": "person", "note": f"{type(error).__name__}: {error}"[:300]}
            seconds, refunds = time.perf_counter() - begin, proposed()
            end = result.get("end", "reply")  # it stopped to ask a team lead: the reply is out
            reply = "\n".join(result.get("letters", []))
            row: dict[str, Any] = {"id": ticket["id"], "kind": ticket["kind"], "system": system}
            row |= {"mark": mark(ticket, end, reply, refunds), "seconds": round(seconds, 1)}
            used = result.get("used", [])
            row |= {"calls": len(used), "read": sum(u["read"] for u in used)}
            row |= {"wrote": sum(u["wrote"] for u in used), "end": end, "refunds": refunds}
            row |= {key: result.get(key) for key in ("note", "parts", "findings", "facts")}
            row |= {"draft": result.get("draft"), "reply": reply, "text": ticket["text"]}
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)  # a crash costs one
            print(f"{row['id']} {row['mark']:22}{row['calls']:2} calls {row['read']:6} read"
                  f" {seconds:5.0f} s  {(result.get('note') or '')[:70]}", flush=True)  # fmt: skip


if __name__ == "__main__":
    run(main(*sys.argv[1:]))
