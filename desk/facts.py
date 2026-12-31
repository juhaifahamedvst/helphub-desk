"""From the counters' tables to sentences. A small model misreads JSON, and reads sentences well."""

import re
from collections.abc import Iterable
from typing import Any

LITTLE = set(
    (
        "a an the and or but so i i'm i've i'd my me we our you your it its it's is are was were be"
        " been has have had do does did can could will would to of in on at for from with this that"
        " there then what when where why how who please thanks thank hello hi dear two things also"
        " not no yes if"
    ).split()
)


def in_words(tool: str, data: dict[str, Any]) -> list[str]:
    """What a tool has found, as sentences for the writer and for the check."""
    if tool == "all_orders":
        orders = data["all_orders_of_this_customer"]
        lines = [f"Order {one['order']}, a {one['item']}: {one['status']}." for one in orders]
        return lines or ["This customer has no orders."]
    if tool == "line_status":
        return [f"The {data['service']} line of this customer: {data['status']}."]
    if tool == "search_manual":
        return [f"From the manual, {one['title']}: {one['text']}" for one in data["result"]]
    if tool == "read_bill":
        rows = "; ".join(f"{one['what']} {one['euros']} euros" for one in data["lines"])
        return [f"Bill {data['bill']} for {data['month']}: {rows}. In all {data['total']} euros."]
    return []


def words(text: str) -> set[str]:
    return set(re.findall(r"[^\W_]+(?:'\w+)?", text.casefold().replace("’", "'"))) - LITTLE


def left_over(text: str, quotes: Iterable[str]) -> str:
    """Pieces of the message that nobody has taken. A small model likes to forget a wish."""
    taken = words(" ".join(quotes))
    pieces = re.split(r"(?<=[.?!;:])\s+|,?\s+(?:and|but|also)\s+", text)
    left = []
    for piece in pieces:
        its_words = words(piece)
        if len(its_words) > 1 and len(its_words & taken) < len(its_words) / 2:
            left.append(piece)
    return " ".join(left)
