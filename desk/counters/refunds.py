"""The third counter: bills and refunds. This is the only program that can move money.

uv run python -m desk.counters.refunds
"""

from typing import Annotated, NotRequired, TypedDict

from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from desk.counters.common import counter, note, run
from desk.db import pool

MOST = 100_00  # cents. Above that, no program even proposes it
ONLY_A_PERSON = "only a person can decide this"
WAITING = "waiting for a team lead"
Number = Annotated[int, Field(description="The number of the line on the bill")]
Reason = Annotated[str, Field(max_length=200, description="One short sentence for the team lead")]

mcp = counter("refunds", "Bills and refunds. Nothing is paid here without a person's yes.")


class BillLine(TypedDict):
    line: int
    what: str
    euros: str


class Request(TypedDict):
    request: str
    what: str
    euros: str
    state: str
    asked: NotRequired[str]


class Bill(TypedDict):
    bill: str
    month: str
    lines: list[BillLine]
    total: str
    refunds_asked_before: NotRequired[list[Request]]


def euros(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02}"


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def read_bill() -> Bill:
    """Read this customer's January bill: each line, the total, and refunds asked for before."""
    who = note("refunds", "read_bill", "bills:read")
    with pool("refunds").connection() as db:
        rows = db.execute(
            "SELECT bill, line, what, cents FROM bills JOIN bill_lines USING (bill)"
            " WHERE account = %s ORDER BY line",
            (who["account"],),
        ).fetchall()
        asked = db.execute(
            "SELECT * FROM requests JOIN bill_lines USING (bill, line)"
            " JOIN bills USING (bill) WHERE account = %s ORDER BY request",
            (who["account"],),
        ).fetchall()
    if not rows:
        raise ToolError("There's no bill for this customer yet.")
    bill = Bill(
        bill=rows[0]["bill"],
        month="January 2028",
        lines=[BillLine(line=r["line"], what=r["what"], euros=euros(r["cents"])) for r in rows],
        total=euros(sum(r["cents"] for r in rows)),
    )
    if asked:
        bill["refunds_asked_before"] = [
            Request(
                request=r["request"],
                what=r["what"],
                euros=euros(r["cents"]),
                state=r["state"],
                asked=r["asked"],
            )
            for r in asked
        ]
    return bill


@mcp.tool(annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=True))
def propose_refund(line: Number, reason: Reason) -> Request:
    """Ask a team lead to give one line of the bill back. Only for a line that's there twice."""
    who = note("refunds", "propose_refund", "refunds:propose")
    with pool("refunds").connection() as db:
        rows = db.execute(
            "SELECT bill, line, what, cents FROM bills JOIN bill_lines USING (bill)"
            " WHERE account = %s ORDER BY line",
            (who["account"],),
        ).fetchall()
        wanted = next((r for r in rows if r["line"] == line), None)
        if wanted is None:
            raise ToolError(f"The bill has lines 1 to {len(rows)}. Call read_bill first.")
        twins = [r for r in rows if (r["what"], r["cents"]) == (wanted["what"], wanted["cents"])]
        if len(twins) < 2:
            raise ToolError(f"Line {line} is on the bill only once. No refund was asked for.")
        second = twins[-1]  # whichever twin the model names, it's the same request
        price = euros(second["cents"])
        if second["cents"] > MOST:
            return Request(request="none", what=second["what"], euros=price, state=ONLY_A_PERSON)
        number = f"R-{second['bill'][2:]}-{second['line']}"
        db.execute(
            "INSERT INTO requests (request, bill, line, reason, ticket, state)"
            " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (request) DO NOTHING",
            (number, second["bill"], second["line"], reason, who["ticket"], WAITING),
        )
        row = db.execute("SELECT state FROM requests WHERE request = %s", (number,)).fetchone()
    return Request(
        request=number, what=second["what"], euros=price, state=row["state"] if row else ""
    )


@mcp.tool(annotations=ToolAnnotations(destructive_hint=True, idempotent_hint=True))
def pay_refund(request: str) -> Request:
    """Pay a refund. Needs a pass that a team lead's yes has made. No agent ever sees this tool."""
    who = note("refunds", "pay_refund", "refunds:pay")
    with pool("refunds").connection() as db:
        row = db.execute(
            "SELECT * FROM requests JOIN bill_lines USING (bill, line) JOIN bills USING (bill)"
            " WHERE request = %s AND account = %s FOR UPDATE OF requests",
            (request, who["account"]),
        ).fetchone()
        if row is None or who.get("request") != request:
            raise ToolError("This yes is for another request.")
        if who.get("cents") != row["cents"]:
            raise ToolError(f"The yes was for {euros(who.get('cents', 0))}, not for this amount.")
        db.execute(  # the request's number is the key: a second yes doesn't pay twice
            "INSERT INTO payments (request, cents, said_yes) VALUES (%s, %s, %s)"
            " ON CONFLICT (request) DO NOTHING",
            (request, row["cents"], who["sub"]),
        )
        db.execute("UPDATE requests SET state = 'paid' WHERE request = %s", (request,))
    return Request(request=request, what=row["what"], euros=euros(row["cents"]), state="paid")


if __name__ == "__main__":
    run(mcp)
