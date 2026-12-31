"""Nothing gets lost between the customer's words and the reply."""

import pytest

from desk.facts import in_words, left_over
from exam.tickets import tickets

TWO = "Two things: my internet is down, and I've paid for it twice in January! I want one back."


def test_a_forgotten_wish_is_found() -> None:
    assert left_over(TWO, ["I've paid for it twice in January! I want one back."]) == (
        "my internet is down"
    )
    assert left_over(TWO, [TWO]) == ""


@pytest.mark.parametrize("ticket", tickets("practice"), ids=lambda one: one["id"])
def test_a_full_quote_leaves_nothing(ticket: dict[str, str]) -> None:
    assert left_over(ticket["text"], [ticket["text"]]) == ""


def test_the_words_hold_all_numbers() -> None:
    lines = [{"line": 1, "what": "Mobile 20 GB", "euros": "15.00"}]
    bill = {"bill": "B-1", "month": "January 2028", "lines": lines, "total": "15.00"}
    assert in_words("read_bill", bill) == [
        "Bill B-1 for January 2028: Mobile 20 GB 15.00 euros. In all 15.00 euros."
    ]
    assert in_words("all_orders", {"all_orders_of_this_customer": []}) == [
        "This customer has no orders."
    ]
