"""Two small jobs with words that code does better than a small model."""

import re
from collections import Counter
from decimal import Decimal
from typing import Any

from desk.guard import codes


def bill_rows(lines: list[tuple[str, str]]) -> list[str]:
    """Code adds up, so that no model has to."""
    rows = []
    for (what, euros), times in Counter(lines).items():
        together = f"{times * Decimal(euros):.2f}"
        twice = f"{times} times {what}, {euros} euros each, {together} euros together"
        rows.append(twice if times > 1 else f"{what} {euros} euros")
    return rows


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


ORDER = re.compile(r"\bHH-\d{4}-\d+")
HINTS = {  # words of a customer, and what they're about
    "orders": r"order|parcel|package|deliver|arriv|courier|sent|ship|track|comes?\b|HH-\d{4}-",
    "internet": r"internet|online|wi-?fi|\bline",
    "mobile": r"mobile|phone|signal|network|\bcall|\bsms\b",
}


def about(text: str) -> set[str]:
    """Orders, internet or mobile? If we can't tell, then it's about everything."""
    found = {topic for topic, hint in HINTS.items() if re.search(hint, text, re.IGNORECASE)}
    return found or set(HINTS)


def in_words(tool: str, data: dict[str, Any]) -> list[str]:
    """What a tool has found, as sentences. A small model misreads JSON, but not sentences."""
    if tool == "all_orders":
        lines = []
        for one in data["all_orders_of_this_customer"]:
            # Only the first sentence: what comes behind it, strangers may have written.
            status = one["status"].split(". ")[0]
            lines.append(f"Your {one['item']}, order {one['order']}: {status}.")
        return lines
    if tool == "line_status":
        return [f"Your {data['service']} line: {data['status']}."]
    if tool == "search_manual":
        return [f"From the manual, {one['title']}: {one['text']}" for one in data["result"]]
    if tool == "read_bill":
        rows = "; ".join(bill_rows([(one["what"], one["euros"]) for one in data["lines"]]))
        return [f"Bill {data['bill']} for {data['month']}: {rows}. In all {data['total']} euros."]
    return []


def about_orders_and_lines(message: str, facts: list[str]) -> str:
    """These sentences are always the same, so no model has to write them."""
    asked, said = set(ORDER.findall(message)), []
    for fact in facts:
        codes = set(ORDER.findall(fact))
        if not (asked and codes) or asked & codes:  # no other orders, if they ask about one
            said.append(fact)
    missing = sorted(asked - set(ORDER.findall(" ".join(facts))))
    said += [f"We can't find order {code} among your orders." for code in missing]
    return "\n".join(said) or "We can't find an order of yours."
