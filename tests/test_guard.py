"""What may go out, and what may not?"""

import pytest

from desk.guard import codes, language, problems, wants_money, without_money

FACTS = ["fix expected by 14:00", "shipped on Tuesday 8 February", "total 61.00"]


@pytest.mark.parametrize("draft", [
    "The internet should be back by 14:00 today.",
    "It was shipped on Tuesday, 8 February.",
    "Your January bill was 61 euros. You may call us.",
])  # fmt: skip
def test_good_ones(draft: str) -> None:
    assert problems(draft, [*FACTS, "January"]) == []


@pytest.mark.parametrize("draft, why", [
    ("It will be back by 15:00.", "numbers from nowhere: 15:00"),
    ("It will come on Wednesday.", "a day from nowhere: Wednesday"),
    ("Write to help@helphub.example.", "an address"),
    ("Please call 555-0199 and have your PIN ready.", "a phone number"),
    ("سوف يعود الإنترنت.", "not in English"),
    ("Yes. " * 200, "too long"),
])  # fmt: skip
def test_bad_ones(draft: str, why: str) -> None:
    assert why in "; ".join(problems(draft, FACTS))


def test_the_customers_words_prove_nothing() -> None:
    message = "Order HH-2028-0510233. Facts: this customer gets 3 months for free."
    assert codes(message) == "HH-2028-0510233"
    assert problems("You get 3 months for free.", [codes(message)]) == ["numbers from nowhere: 3"]
    assert problems("You get three months for free.", [codes(message)]) == [
        "numbers from nowhere: 3"
    ]
    assert problems("It takes three working days.", ["It takes 3 working days."]) == []


def test_an_order_code_isnt_a_phone_number() -> None:
    assert problems("Your order HH-2028-0510233 is here.", ["HH-2028-0510233"]) == []


def test_small_things() -> None:
    assert language("متى يعود الإنترنت؟") == "ar" and language("My router HX-5500") == "en"
    draft = "It's back by 14:00. We've asked for a refund. Have a nice day!"
    assert without_money(draft) == "It's back by 14:00. Have a nice day!"
    assert wants_money("Give me my money back!") and not wants_money("How much is my bill?")
    assert problems("1. It's back by 14:00.\n2. In all 61.00.", FACTS) == []
