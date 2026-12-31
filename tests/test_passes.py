"""Who gets in, and how far?"""

import httpx
import psycopg
import pytest

from desk.settings import settings
from tests.helpers import call, desk_pass, slip


def knock(counter: str, token: str) -> int:
    headers = {"Authorization": f"Bearer {token}"}
    return httpx.post(settings().url(counter), headers=headers).status_code


def test_a_pass_opens_only_one_counter(counters: None) -> None:
    token = desk_pass("tickets")
    assert knock("tickets", token) != 401
    assert knock("refunds", token) == 401


def test_an_old_or_a_changed_pass_opens_nothing(counters: None) -> None:
    assert knock("tickets", desk_pass("tickets", seconds=-1)) == 401
    head, body, sign = desk_pass("tickets").split(".")
    other = desk_pass("tickets", account="HH-5208").split(".")[1]
    assert knock("tickets", f"{head}.{other}.{sign}") == 401
    assert knock("tickets", "nonsense") == 401


def test_the_desk_cant_sign_for_paying(world: psycopg.Connection) -> None:
    """Even if a model talks the whole worker into it: its key doesn't open this drawer."""
    assert call("refunds", "propose_refund", desk_pass("refunds"), line=2, reason="twice")[0]
    worked, words = call("refunds", "pay_refund", slip("R-81044-2", 2900, signer="desk"),
                         request="R-81044-2")  # fmt: skip
    assert not worked and "doesn't allow refunds:pay" in words
    assert world.execute("SELECT count(*) FROM refunds.payments").fetchone() == (0,)


def test_the_door_cant_look_at_bills(world: psycopg.Connection) -> None:
    worked, words = call("refunds", "read_bill", slip("R-81044-2", 2900))
    assert not worked and "doesn't allow bills:read" in words


OTHER_ROOMS = [
    ("tickets", "refunds.bills"),
    ("manual", "tickets.orders"),
    ("worker", "refunds.payments"),
    ("door", "refunds.requests"),
    ("refunds", "public.logbook"),
]


@pytest.mark.parametrize("role, table", OTHER_ROOMS)
def test_each_program_has_only_its_own_room(database: None, role: str, table: str) -> None:
    with (
        psycopg.connect(settings().database(role)) as db,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        db.execute(f"SELECT * FROM {table}")
