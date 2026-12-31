"""Small helpers for the tests."""

import json
from collections.abc import Sequence
from typing import Any

from fastmcp.client import Client
from langchain_core.messages import BaseMessage, ToolMessage

from desk import passes
from desk.loop import run
from desk.settings import settings

DOUBLE = "I was charged twice for my internet in January. Please give me the extra money back."


def call(counter: str, tool: str, token: str, **arguments: Any) -> tuple[bool, str]:
    """(did it work?, what the counter said)"""

    async def ask() -> tuple[bool, str]:
        async with Client(settings().url(counter), auth=token, timeout=10) as client:
            answer = await client.call_tool(tool, arguments, raise_on_error=False)
            return not answer.is_error, "".join(part.text for part in answer.content)

    return run(ask())


def desk_pass(counter: str, account: str = "HH-4471", scope: str = "", **more: Any) -> str:
    scopes = scope or "tickets:read manual:read bills:read refunds:propose"
    return passes.make("desk", counter, "agent:test", 1, account, scopes, **more)


def slip(request: str, cents: int, account: str = "HH-4471", signer: str = "door") -> str:
    return passes.make(
        signer, "refunds", "person:amara", 1, account, "refunds:pay", request=request, cents=cents
    )


def all_for(messages: Sequence[BaseMessage], who: str) -> str:
    """The sorter's form, with the same choice for each piece."""
    return json.dumps({line.split(":")[0]: who for line in messages[1].text.splitlines()})


def good_team(messages: Sequence[BaseMessage], tools: list[str]) -> str | list[dict[str, Any]]:
    """A model that does its job: it sorts, looks up, proposes and writes."""
    if not tools and "You sort" in messages[0].text:
        return all_for(messages, "refunds")
    if not tools:
        return "Your bill is 61.00 in all."
    done = [message.name for message in messages if isinstance(message, ToolMessage)]
    if "read_bill" not in done:
        return [{"name": "read_bill", "args": {}}]
    if "propose_refund" not in done:
        return [{"name": "propose_refund", "args": {"line": 2, "reason": "charged twice"}}]
    return "done"
