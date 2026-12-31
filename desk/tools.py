"""Tools for an agent: from one counter, with a pass for one ticket, and only those we've read.

uv run python -m desk.tools     a person reads what each counter offers, and says yes to it
"""

import asyncio
import hashlib
import json
from pathlib import Path

from fastmcp.client import Client
from langchain.mcp import MCPAdapter
from langchain_core.tools import BaseTool

from desk import passes
from desk.loop import run
from desk.settings import settings

READ = Path(__file__).with_name("approved.json")  # which tools a person has read, and their marks
SCOPES = {
    "tickets": "tickets:read",
    "manual": "manual:read",
    "refunds": "bills:read refunds:propose",
}


class Changed(Exception):
    """A counter offers something else than what a person has read."""


def fingerprint(tool: BaseTool) -> str:
    """One other letter in the name, the description or the fields, and this is another one."""
    text = json.dumps([tool.name, tool.description, tool.args_schema], sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


async def offered(counter: str, who: str, ticket: int, account: str) -> list[BaseTool]:
    token = passes.make("desk", counter, f"agent:{who}", ticket, account, SCOPES[counter])
    client = Client(settings().url(counter), auth=token, timeout=30)
    return await MCPAdapter(client).list_tools()


async def tools_for(counter: str, who: str, ticket: int, account: str) -> list[BaseTool]:
    read = json.loads(READ.read_text(encoding="utf-8"))[counter]
    tools = {tool.name: tool for tool in await offered(counter, who, ticket, account)}
    for name, mark in read.items():
        if name not in tools or fingerprint(tools[name]) != mark:
            raise Changed(f"{counter}: the tool {name} isn't the one that we've read")
    return [tools[name] for name in read]  # everything else doesn't exist for the agents


async def main() -> None:
    read: dict[str, dict[str, str]] = {}
    for counter in SCOPES:
        read[counter] = {}
        for tool in await offered(counter, "nobody", 0, "none"):
            print(f"\n{counter}: {tool.name}\n  {tool.description}\n  {tool.args_schema}")
            if (await asyncio.to_thread(input, "  may agents use it? [y/n] ")).strip() == "y":
                read[counter][tool.name] = fingerprint(tool)
    READ.write_text(json.dumps(read, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    run(main())
