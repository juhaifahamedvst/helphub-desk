"""Give somebody a login.

on your PC:     uv run python -m desk.staff amara --lead
on the server:  dc run --rm migrate python -m desk.staff amara --lead

It prints a new PIN once. The table only keeps its fingerprint, so nobody can look it up later.
"""

import argparse
import secrets

import psycopg
from argon2 import PasswordHasher

from desk.settings import settings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--lead", action="store_true")
    asked = parser.parse_args()
    pin = f"{secrets.randbelow(10**8):08}"
    with psycopg.connect(settings().database("owner")) as db:
        db.execute(
            "INSERT INTO desk.staff VALUES (%s, %s, %s) ON CONFLICT (name) DO UPDATE"
            " SET pin = EXCLUDED.pin, lead = EXCLUDED.lead",
            (asked.name.lower(), PasswordHasher().hash(pin), asked.lead),
        )
    print(f"{asked.name.lower()}, PIN {pin}, {'team lead' if asked.lead else 'agent'}")


if __name__ == "__main__":
    main()
