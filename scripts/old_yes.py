"""An experiment: the question changes while it waits. Does the old yes still count?

uv run python scripts/old_yes.py
"""

import asyncio
from typing import Annotated, Any, TypedDict

from langchain.mcp import MCPAdapter
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command
from mcp import Client
from mcp.server import MCPServer
from mcp.server.mcpserver import Elicit, Resolve
from mcp.types import ElicitResult
from pydantic import BaseModel

price = {"today": "29.00"}
server = MCPServer("refunds", log_level="ERROR")


class Yes(BaseModel):
    confirm: bool


def ask() -> Elicit[Yes]:
    return Elicit(f"Refund {price['today']} euros?", Yes)


@server.tool()
def refund(yes: Annotated[Yes, Resolve(ask)]) -> str:
    """Give the money back, after a person has said yes."""
    return f"paid {price['today']}" if yes.confirm else "nothing paid"


class State(TypedDict, total=False):
    said: str


async def pay(state: State) -> State:
    tool = (await MCPAdapter(server).list_tools())[0]
    call = {"type": "tool_call", "id": "1", "name": "refund", "args": {}}
    return {"said": (await tool.ainvoke(call)).text}


async def through_langchain() -> None:
    graph = StateGraph(State).add_node(pay).add_edge(START, "pay").add_edge("pay", END)
    team, here = graph.compile(checkpointer=InMemorySaver()), {"configurable": {"thread_id": "1"}}
    waiting: Any = await team.ainvoke({}, here, version="v2")
    question = waiting.interrupts[0].value["requests"][0]
    print("LangChain's adapter asks:", question["message"])
    price["today"] = "290.00"  # somebody makes a mistake in the table
    yes = {question["key"]: {"action": "accept", "content": {"confirm": True}}}
    result: Any = await team.ainvoke(Command(resume={"responses": yes}), here, version="v2")
    print("  the old yes:", result.value.get("said") or "asked again")


async def through_mcp() -> None:
    async def person(_: Any, question: Any) -> ElicitResult:
        print("MCP's own client asks:", question.message)
        price["today"] = "290.00"
        return ElicitResult(action="accept", content={"confirm": True})

    async with Client(server, elicitation_callback=person) as client:
        await client.call_tool("refund", {})


async def main() -> None:
    await through_langchain()
    price["today"] = "29.00"
    await through_mcp()


if __name__ == "__main__":
    asyncio.run(main())
