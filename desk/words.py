"""Two small jobs with words that code does better than a small model."""

import re
from typing import Any

from desk.guard import codes


def cut(text: str) -> list[str]:
    """The message in pieces: at each full stop, and at an "and" with a sentence on both sides."""
    pieces: list[str] = []
    for sentence in re.split(r"(?<=[.?!:؟])\s+", text.strip()):
        begin = 0
        for found in re.finditer(r",?\s+(?:and|but)\s+", sentence):
            left, right = sentence[begin : found.start()], sentence[found.end() :]
            if len(left.split()) > 2 and len(right.split()) > 2:
                pieces.append(left)
                begin = found.end()
        pieces.append(sentence[begin:])
        if len(pieces) > 1 and codes(pieces[-1]) and len(pieces[-1].split()) < 4:
            pieces[-2:] = [" ".join(pieces[-2:])]  # "Order HH-…" belongs to the sentence before
    return pieces


def in_words(tool: str, data: dict[str, Any]) -> list[str]:
    """What a tool has found, as sentences. A small model misreads JSON, but not sentences."""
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
