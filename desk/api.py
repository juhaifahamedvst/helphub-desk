"""The door: the people of HelpHub log in here, read what the team has done, and say yes or no.

uv run uvicorn desk.api:app --port 8090

This program can sign a pass for paying, and it's the only one. So it never talks to a model.
"""

import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, FastAPI, Form, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from desk import passes
from desk.db import pool
from desk.settings import settings

HOURS = 8
SLIP_HOURS = 24  # so long, a team lead's yes may lie around before it's paid
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
app = FastAPI(title="HelpHub Desk", docs_url=None, redoc_url=None, openapi_url=None)
hasher = PasswordHasher()
NOBODY = hasher.hash(secrets.token_urlsafe())  # a wrong name takes as long as a wrong PIN
tries: dict[str, list[datetime]] = {}  # this door is only one program, so a dict is enough


@app.middleware("http")
async def safe_headers(
    request: Request, go_on: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await go_on(request)
    response.headers.update(HEADERS)
    return response


def too_often(name: str, most: int, minutes: int) -> bool:
    now = datetime.now(UTC)
    fresh = [at for at in tries.get(name, []) if at > now - timedelta(minutes=minutes)]
    tries[name] = [*fresh, now]
    return len(fresh) >= most


class Person(BaseModel):
    name: str
    lead: bool


def person(session: Annotated[str | None, Cookie()] = None) -> Person:
    """Who's there? Whether they're a team lead comes fresh from the table, each time."""
    try:
        name = jwt.decode(session or "", settings().secret.get_secret_value(), ["HS256"])["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(401, "please log in") from None
    with pool("door").connection() as db:
        row = db.execute("SELECT name, lead FROM staff WHERE name = %s", (name,)).fetchone()
    if row is None:
        raise HTTPException(401, "please log in")
    return Person(**row)


Me = Annotated[Person, Depends(person)]


@app.post("/login")
def login(name: Annotated[str, Form()], pin: Annotated[str, Form()], response: Response) -> Person:
    name = name.strip().lower()[:40]
    if too_often(f"login:{name}", 5, 15) or too_often("login", 60, 15):
        raise HTTPException(429, "too many tries. Please wait a quarter of an hour")
    with pool("door").connection() as db:
        row = db.execute("SELECT * FROM staff WHERE name = %s", (name,)).fetchone()
    try:
        hasher.verify(row["pin"] if row else NOBODY, pin)
    except VerifyMismatchError:
        row = None
    if row is None:
        raise HTTPException(401, "name and PIN don't fit together")
    claims = {"sub": name, "exp": datetime.now(UTC) + timedelta(hours=HOURS)}
    token = jwt.encode(claims, settings().secret.get_secret_value(), "HS256")
    response.set_cookie("session", token, max_age=HOURS * 3600, httponly=True, samesite="strict",
                        secure=settings().secure_cookie)  # fmt: skip
    return Person(name=name, lead=row["lead"])


@app.post("/logout")
def logout(response: Response) -> None:
    response.delete_cookie("session")


@app.get("/me")
def me(who: Me) -> Person:
    return who


class Message(BaseModel):
    account: str = Field(pattern=r"^HH-\d{4}$")
    text: str = Field(min_length=5, max_length=1000)


@app.post("/tickets", status_code=201)
def new_ticket(message: Message, who: Me) -> dict[str, int]:
    """In real life, HelpHub's app would do this: the customer is logged in there."""
    if too_often(f"tickets:{who.name}", 30, 60):
        raise HTTPException(429, "that's enough for this hour")
    with pool("door").connection() as db:
        row = db.execute(
            "INSERT INTO tickets (account, text) VALUES (%s, %s) RETURNING ticket",
            (message.account, message.text),
        ).fetchone()
    return {"ticket": row["ticket"] if row else 0}


@app.get("/tickets")
def all_tickets(who: Me) -> list[dict[str, Any]]:
    with pool("door").connection() as db:
        return db.execute(
            "SELECT ticket, account, left(text, 90) AS text, state FROM tickets"
            " ORDER BY ticket DESC LIMIT 50"
        ).fetchall()


@app.get("/tickets/{ticket}")
def one_ticket(ticket: int, who: Me) -> dict[str, Any]:
    with pool("door").connection() as db:
        row = db.execute("SELECT * FROM tickets WHERE ticket = %s", (ticket,)).fetchone()
        if row is None:
            raise HTTPException(404, "no such ticket")
        steps = db.execute(
            "SELECT at, step FROM steps WHERE ticket = %(n)s UNION ALL"
            " SELECT at, who || ' → ' || counter || ': ' || tool FROM logbook WHERE ticket = %(n)s"
            " ORDER BY at",
            {"n": ticket},
        ).fetchall()
    return row | {"steps": steps}


class Answer(BaseModel):
    request: str = Field(max_length=40)
    euros: str = Field(max_length=12)  # what was on the screen when the person clicked
    yes: bool
    words: str = Field(default="", max_length=300)


@app.post("/tickets/{ticket}/answer")
def answer(ticket: int, said: Answer, who: Me) -> dict[str, str]:
    """A team lead's yes becomes a slip: a signed pass for one request and one amount."""
    if not who.lead:
        raise HTTPException(403, "only a team lead can say yes or no")
    with pool("door").connection() as db:
        row = db.execute(
            "SELECT account, question FROM tickets WHERE ticket = %s AND state = 'waiting'"
            " FOR NO KEY UPDATE",
            (ticket,),
        ).fetchone()
        if row is None:
            raise HTTPException(409, "this ticket isn't waiting any more")
        question = row["question"]
        if (said.request, said.euros) != (question["request"], question["euros"]):
            raise HTTPException(409, "the question has changed. Please read it again")
        cents = int(question["euros"].replace(".", ""))
        slip = passes.make(
            "door", "refunds", f"person:{who.name}", ticket, row["account"], "refunds:pay",
            seconds=SLIP_HOURS * 3600, request=said.request, cents=cents,
        ) if said.yes else ""  # fmt: skip
        db.execute(
            "INSERT INTO answers (ticket, request, cents, yes, who, words, slip)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (ticket, said.request, cents, said.yes, who.name, said.words, slip),
        )
        db.execute(
            "UPDATE tickets SET state = 'said', changed = now() WHERE ticket = %s", (ticket,)
        )
    return {"state": "said"}


@app.get("/health")
def health() -> dict[str, str]:
    with pool("door").connection() as db:
        db.execute("SELECT 1")
    return {"status": "ok", "version": settings().version}


app.mount("/", StaticFiles(directory="web", html=True))  # the page itself, for everybody
