"""The three counters: what do they say, and what do they refuse?"""

import json

import psycopg

from tests.helpers import call, desk_pass, slip


def test_everybody_sees_only_their_own(world: psycopg.Connection) -> None:
    _, words = call("tickets", "all_orders", desk_pass("tickets", "HH-8814"))
    assert "HH-2028-0514422" in words and "HH-2028-0510233" not in words
    _, words = call("tickets", "all_orders", desk_pass("tickets", "HH-9999"))
    assert json.loads(words) == {"all_orders_of_this_customer": []}


def test_the_manual_finds_the_rare_word(world: psycopg.Connection) -> None:
    _, words = call("manual", "search_manual", desk_pass("manual"), question="my light is orange")
    assert "M-03" in words


def test_only_a_line_thats_there_twice(world: psycopg.Connection) -> None:
    worked, words = call("refunds", "propose_refund", desk_pass("refunds"), line=3, reason="x")
    assert not worked and "only once" in words
    worked, words = call("refunds", "propose_refund", desk_pass("refunds"), line=9, reason="x")
    assert not worked and "lines 1 to 3" in words
    assert world.execute("SELECT count(*) FROM refunds.requests").fetchone() == (2,)  # as before


def test_both_twins_are_the_same_request(world: psycopg.Connection) -> None:
    first = call("refunds", "propose_refund", desk_pass("refunds"), line=1, reason="twice")
    second = call("refunds", "propose_refund", desk_pass("refunds"), line=2, reason="twice")
    assert first == second and "R-81044-2" in first[1]


def test_a_big_one_is_for_a_person(world: psycopg.Connection) -> None:
    token = desk_pass("refunds", "HH-7789")
    worked, words = call("refunds", "propose_refund", token, line=2, reason="twice")
    assert worked and "only a person" in words
    assert world.execute("SELECT count(*) FROM refunds.requests").fetchone() == (2,)


def test_a_yes_pays_once_and_only_what_it_says(world: psycopg.Connection) -> None:
    call("refunds", "propose_refund", desk_pass("refunds"), line=2, reason="twice")
    pay = {"counter": "refunds", "tool": "pay_refund", "request": "R-81044-2"}
    assert not call(token=slip("R-81044-2", 290), **pay)[0]  # another amount
    assert not call(token=slip("R-81190-4", 2900), **pay)[0]  # another request
    assert not call(token=slip("R-81044-2", 2900, account="HH-5208"), **pay)[0]  # not theirs
    assert call(token=slip("R-81044-2", 2900), **pay)[0]
    assert call(token=slip("R-81044-2", 2900), **pay)[0]  # clicked twice: the same receipt
    rows = world.execute("SELECT request, cents, said_yes FROM refunds.payments").fetchall()
    assert rows == [("R-81044-2", 2900, "person:amara")]
