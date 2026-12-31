"""Plain code between a draft and the customer. No model in here."""

import re
from collections.abc import Iterable

LIST = re.compile(r"^\s*(?:[-*]\s*)?(?:Line )?\d[.:)]", re.MULTILINE)  # "1." in front of a line
CODE = re.compile(r"\b[A-Z]{1,2}-\d[\d-]*")  # an order, a customer, a request
NUMBER = re.compile(r"\d+(?:[.,:/-]\d+)*")
IN_WORDS = dict(
    zip(
        "three four five six seven eight nine ten eleven twelve".split(),
        map(str, range(3, 13)),
        strict=True,
    )
)  # "one" and "two" are missing: they're in every second sentence
DAYS = (
    "Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April"
    " June July August September October November December"
).split()  # "May" is missing on purpose: it's also a little word
MONEY_BACK = re.compile(
    r"refund|money back|pa(y|id) (you )?back|credit(ed)?\b|reimburse|compensat", re.IGNORECASE
)
ADDRESS = re.compile(  # web, mail or phone: strangers would love to have one of theirs in here
    r"https?:|www\.|\S@\S|\b[\w-]+\.(com|net|org|io|help)\b|(?<![\w-])\d{3}[- ]\d{4}(?![\w-])",
    re.IGNORECASE,
)
MOST_WORDS = 130


def language(text: str) -> str:
    """Arabic or English? Count the letters."""
    arabic = sum("\u0600" <= letter <= "\u06ff" for letter in text)
    return "ar" if arabic > sum(letter.isascii() and letter.isalpha() for letter in text) else "en"


def numbers(text: str) -> set[str]:
    """All numbers, in one way of writing: 29, 29.00 and 29,00 are the same."""
    in_words = (IN_WORDS.get(word, "") for word in re.findall(r"[a-z]+", text.casefold()))
    found = [one.replace(",", ".") for one in NUMBER.findall(text)] + list(filter(None, in_words))
    return {re.sub(r"\.0+$", "", one).lstrip("0") or "0" for one in found}


def without_money(draft: str) -> str:
    """Drop each sentence about money back: letters.py writes them. Leaving out adds no lie."""
    sentences = re.split(r"(?<=[.!?])(\s+)", draft)  # keeps the gaps, so paragraphs stay
    pairs = zip(sentences[::2], [*sentences[1::2], ""], strict=True)
    return "".join(one + gap for one, gap in pairs if not MONEY_BACK.search(one)).strip()


def codes(text: str) -> str:
    """All that we take from the customer's own words. A message is a wish, and never a proof."""
    return " ".join(CODE.findall(text))


def wants_money(text: str) -> bool:
    return bool(MONEY_BACK.search(text))


def about_the_double(quote: str) -> bool:
    """Is it only about the line that's there twice? Then letters.py says all that's needed."""
    return bool(re.search(r"\b(back|twice|double|two times|refund)\b", quote, re.IGNORECASE))


def problems(draft: str, facts: Iterable[str]) -> list[str]:
    """Why this draft can't go out. Everything in it must come from the facts."""
    known, found = " ".join(facts), []
    if len(draft.split()) > MOST_WORDS:
        found.append("too long")
    if strange := sorted(numbers(LIST.sub("", draft)) - numbers(known)):
        found.append(f"numbers from nowhere: {', '.join(strange)}")
    if days := [day for day in DAYS if day in draft and day not in known]:
        found.append(f"a day from nowhere: {', '.join(days)}")
    if ADDRESS.search(draft):
        found.append("an address or a phone number")
    if draft and language(draft) != "en":
        found.append("not in English")
    return found
