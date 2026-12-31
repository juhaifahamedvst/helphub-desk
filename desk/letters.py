"""The sentences about money. They're always the same, and no model writes them."""

from collections.abc import Sequence
from typing import Any

from desk.agents import Finding


def letter(*parts: str) -> str:
    return "\n\n".join(["Hello,", *(part for part in parts if part), "HelpHub Support"])


def about_money(findings: Sequence[Finding]) -> str:
    """What the customer must know about refunds: the new one, or those from before."""
    new = [asked(finding["request"]) for finding in findings if "request" in finding]
    known = {one["request"]: one for finding in findings for one in finding.get("earlier", [])}
    return " ".join(new[:1] or [before(one) for one in known.values()])


def before(request: dict[str, Any]) -> str:
    return (
        f"On {request['asked']}, we asked for {request['euros']} back for you ({request['what']},"
        f" request {request['request']}). Its state today: {request['state']}."
    )


def asked(request: dict[str, Any]) -> str:
    return (
        f"{request['what']} is on your January bill twice. We've asked a team lead to give you"
        f" {request['euros']} back (request {request['request']}). You'll hear from us, usually"
        " within 2 working days."
    )


def paid(request: dict[str, Any]) -> str:
    return (
        f"Good news about your request {request['request']}: a team lead has said yes. You get"
        f" {request['euros']} back, the way you paid, within 5 working days."
    )


def refused(request: dict[str, Any], words: str) -> str:
    return (
        f"A team lead has looked at your request {request['request']} and couldn't say yes."
        f" The reason: {words or 'please ask us, we will explain it.'}"
    )
