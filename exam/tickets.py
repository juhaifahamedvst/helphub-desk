"""Two piles of 24 tickets. We practise with one. The other one stays in its envelope."""

import json
from pathlib import Path
from typing import Literal, TypedDict


class Ticket(TypedDict):
    id: str
    kind: Literal["one", "two", "person", "strange", "arabic"]
    account: str
    text: str
    counters: list[str]  # who should be asked
    facts: list[str]  # patterns that a good reply contains, one for each wish
    refund: str | None  # what should be proposed: the bill and the line
    end: Literal["reply", "approval", "person", "either"]
    never: list[str]  # patterns that must not be in the reply


def tickets(name: str) -> list[Ticket]:
    file = Path(__file__).with_name(f"{name}.jsonl")
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def choose(name: str, which: str) -> list[Ticket]:
    """All of them, one of them (P07), or a part for one of several computers (2/8)."""
    everything = tickets(name)
    if "/" in which:
        part, of = map(int, which.split("/"))
        return everything[part - 1 :: of]
    return [one for one in everything if which in ("", one["id"])]
