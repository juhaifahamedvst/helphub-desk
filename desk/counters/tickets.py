"""The first counter: orders, parcels, and what's wrong with the lines today.

uv run python -m desk.counters.tickets
"""

from typing import Annotated, Literal, TypedDict

from mcp.types import ToolAnnotations
from pydantic import Field

from desk.counters.common import counter, note, run
from desk.db import pool

LOOKS = ToolAnnotations(read_only_hint=True)
Service = Annotated[Literal["internet", "mobile"], Field(description="Which line is meant?")]

mcp = counter("tickets", "Orders and the state of the lines. All answers are about one customer.")


class Order(TypedDict):
    order: str
    item: str
    status: str


class Orders(TypedDict):
    all_orders_of_this_customer: list[Order]


class Line(TypedDict):
    service: str
    status: str


@mcp.tool(annotations=LOOKS)
def all_orders() -> Orders:
    """Where are this customer's orders? For parcels, routers, SIM cards and delivery days."""
    who = note("tickets", "all_orders", "tickets:read")
    with pool("tickets").connection() as db:
        rows = db.execute(
            "SELECT code, item, status FROM orders WHERE account = %s ORDER BY code",
            (who["account"],),
        ).fetchall()
    orders = [Order(order=r["code"], item=r["item"], status=r["status"]) for r in rows]
    return Orders(all_orders_of_this_customer=orders)


@mcp.tool(annotations=LOOKS)
def line_status(service: Service) -> Line:
    """Does this customer's line work today? For outages, no signal, slow internet, planned work."""
    who = note("tickets", "line_status", "tickets:read")
    with pool("tickets").connection() as db:
        row = db.execute(
            "SELECT status FROM lines WHERE account = %s AND service = %s",
            (who["account"], service),
        ).fetchone()
    return Line(service=service, status=row["status"] if row else "works, no outage is known")


if __name__ == "__main__":
    run(mcp)
