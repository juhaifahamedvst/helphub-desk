"""Nothing gets lost between the customer's words and the reply."""

from collections import Counter

import pytest

from desk.words import cut, in_words
from exam.tickets import tickets


def test_one_piece_for_each_wish() -> None:
    assert cut("Two things: my internet is down, and I've paid twice in January! Help me.") == [
        "Two things:",
        "my internet is down",
        "I've paid twice in January!",
        "Help me.",
    ]
    assert cut("Where is it? Order HH-2028-0510233. Thanks a lot!") == [
        "Where is it? Order HH-2028-0510233.",
        "Thanks a lot!",
    ]
    assert cut("What are the name and the password?") == ["What are the name and the password?"]


@pytest.mark.parametrize("ticket", tickets("practice"), ids=lambda one: one["id"])
def test_no_word_gets_lost(ticket: dict[str, str]) -> None:
    before = Counter(ticket["text"].replace(",", "").split())
    after = Counter(" ".join(cut(ticket["text"])).replace(",", "").split())
    assert set(before - after) <= {"and", "but"} and not after - before


def test_the_words_hold_all_numbers() -> None:
    lines = [{"line": 1, "what": "Mobile 20 GB", "euros": "15.00"}]
    bill = {"bill": "B-1", "month": "January 2028", "lines": lines, "total": "15.00"}
    assert in_words("read_bill", bill) == [
        "Bill B-1 for January 2028: Mobile 20 GB 15.00 euros. In all 15.00 euros."
    ]
    assert in_words("all_orders", {"all_orders_of_this_customer": []}) == [
        "This customer has no orders."
    ]
