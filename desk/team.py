"""The team as a graph: sort, look things up side by side, write, check, and ask a person.

LangGraph saves the state after each step. So a ticket can wait for a team lead for days, and it
survives a crash, a restart and (if we're careful) a new version of this file.
"""

import json
import operator
from typing import Annotated, Any, Literal, TypedDict

from fastmcp.client import Client
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, RetryPolicy, Send, interrupt
from pydantic import BaseModel

from desk import agents, guard, letters, watch
from desk.agents import Finding, Part, Used
from desk.settings import settings


class State(TypedDict, total=False):
    # Only plain data in here: it's written into a table, and perhaps read by a later version.
    ticket: int
    account: str
    text: str
    parts: list[Part]
    findings: Annotated[list[Finding], operator.add]
    used: Annotated[list[Used], operator.add]
    letters: Annotated[list[str], operator.add]
    draft: str
    request: dict[str, Any]
    answer: dict[str, Any]
    end: str  # "reply" or "person"
    note: str  # for the person who takes over


class Task(TypedDict):
    ticket: int
    account: str
    text: str
    part: Part


class Answer(BaseModel):
    # What a team lead says. The slip is a pass for exactly this request and this amount.
    yes: bool
    who: str
    words: str = ""
    slip: str = ""


async def sort(state: State) -> State:
    with watch.step("sort", ticket=state["ticket"]):
        parts, used = await agents.sort(state["text"])
        return {"parts": parts, "used": used}


def hand_out(state: State) -> list[Send] | Literal["to_person"]:
    """One agent for each wish, all at the same time."""
    tasks = [
        Send(
            "look",
            Task(ticket=state["ticket"], account=state["account"], text=state["text"], part=p),
        )
        for p in state["parts"]
        if p["who"] != "person"
    ]
    return tasks or "to_person"


async def look(state: Task) -> State:
    part = state["part"]
    with watch.step(f"look: {part['who']}", ticket=state["ticket"]):
        finding, used = await agents.look(state["ticket"], state["account"], state["text"], part)
        return {"findings": [finding], "used": used}


async def write(state: State) -> State:
    with watch.step("write", ticket=state["ticket"]):
        draft, used = await agents.write(state["text"], state["findings"])
        return {"draft": guard.without_money(draft), "used": used}


def why_a_person(state: State) -> list[str]:
    """Each reason why this reply can't go out by itself."""
    reasons = [f"“{p['quote']}” is for a person" for p in state["parts"] if p["who"] == "person"]
    reasons += [f["trouble"] for f in state["findings"] if "trouble" in f]
    if guard.language(state["text"]) != "en":
        reasons.append("the customer didn't write in English")
    money = letters.about_money(state["findings"])
    if guard.wants_money(state["text"]) and not money:
        reasons.append("the customer wants money back")
    if not state["draft"] and not money:
        reasons.append("there's no reply")
    facts = [
        guard.codes(state["text"]),
        money,
        *(fact for f in state["findings"] for fact in f["facts"]),
    ]
    return reasons + guard.problems(state["draft"], facts)


async def check(state: State) -> Command[Literal["ask_lead", "to_person", "__end__"]]:
    if reasons := why_a_person(state):
        return Command(goto="to_person", update={"note": "; ".join(reasons)})
    reply = letters.letter(state["draft"], letters.about_money(state["findings"]))
    request = next((f["request"] for f in state["findings"] if "request" in f), None)
    if request is None:
        return Command(goto="__end__", update={"end": "reply", "letters": [reply]})
    return Command(goto="ask_lead", update={"request": request, "letters": [reply]})


async def ask_lead(state: State) -> State:
    """Stop here until a team lead has answered. In between, no program has to run."""
    question = {key: state["request"][key] for key in ("request", "what", "euros")}
    answer = interrupt(question, response_schema=Answer)
    return {"answer": answer.model_dump()}


def after_lead(state: State) -> Literal["pay", "refuse"]:
    return "pay" if state["answer"]["yes"] else "refuse"


async def pay(state: State) -> State:
    """No model decides anything here. The counter checks the slip: who, which request, how much."""
    with watch.step("pay", ticket=state["ticket"]):
        async with Client(
            settings().refunds_url, auth=state["answer"]["slip"], timeout=30
        ) as counter:
            wish = {"request": state["request"]["request"]}
            receipt = await counter.call_tool("pay_refund", wish)
        done = json.loads(receipt.content[0].text)
        return {"end": "reply", "letters": [letters.letter(letters.paid(done))]}


async def refuse(state: State) -> State:
    words = letters.refused(state["request"], state["answer"]["words"])
    return {"end": "reply", "letters": [letters.letter(words)]}


async def to_person(state: State) -> State:
    return {"end": "person", "note": state.get("note") or "all of it is for a person"}


def build(
    saver: BaseCheckpointSaver[str] | None = None,
) -> CompiledStateGraph[State, None, State, State]:
    graph = StateGraph(State)
    again = RetryPolicy(max_attempts=2)  # for a model or a counter that's just starting
    graph.add_node("sort", sort, retry_policy=again)
    graph.add_node("look", look, input_schema=Task, retry_policy=again)
    graph.add_node("write", write, retry_policy=again)
    graph.add_node("check", check)
    graph.add_node("ask_lead", ask_lead)
    graph.add_node("pay", pay, retry_policy=again)
    graph.add_node("refuse", refuse)
    graph.add_node("to_person", to_person)
    graph.add_edge(START, "sort")
    graph.add_conditional_edges("sort", hand_out, ["look", "to_person"])
    graph.add_edge("look", "write")
    graph.add_edge("write", "check")
    graph.add_conditional_edges("ask_lead", after_lead)
    graph.add_edge("pay", END)
    graph.add_edge("refuse", END)
    graph.add_edge("to_person", END)
    return graph.compile(checkpointer=saver)
