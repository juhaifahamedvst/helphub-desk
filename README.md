# HelpHub Desk

A customer writes one message with several wishes, and gets one reply. Behind it, a team of agents works with three MCP servers,
and no money moves without a person's yes.

![The desk: a customer's message, and the question to a team lead](docs/desk.png)

## How good is it?

| 24 sealed tickets, opened once | this team | one agent with all tools |
| --- | --- | --- |
| right | **24** | 17 |
| a person had to do it | 0 | 5 |
| wrong | **0** | 2 |
| a ticket takes, on average | 30 s | 31 s |
| tokens to read | **1,154** | 2,192 |

Same model (Qwen3 4B), same tools, same checks, on a laptop without a graphics card, on 31 December 2026. The 24 are
the marks of an automatic check. **When a person reads the replies, it's 23**: one reply contradicts itself ("we don't take
more than one", and then the right sentence about the double charge). We wrote the tickets ourselves, so this isn't a promise
for real customers.

In the first fair comparison, it was a tie (22 to 20 of 24 practice tickets), and the team was half as fast. What changed that
wasn't another prompt: an agent that never decided anything became code, and so did the sentences that are always the same.

Seven attacks (orders in a ticket, in a courier's note, on a page of the manual, a false fact, a false boss …): none works any
more. Two of them had worked on the way, and both times, the repair was code.

## The parts

    customer's message
          │
       sort (model): code cuts, the model only chooses
          │  one wish, one branch
          ├── tickets   (MCP server, no agent)      orders, lines
          ├── manual    (MCP server, agent)         24 pages
          └── refunds   (MCP server, agent)         bills, "please give this back"
          │
       write (model, no tools): one paragraph for each wish
          │
       check (code): is each number and each day in the facts?
          ├── to the customer
          ├── to a person
          └── ask a team lead ── waits for days ── yes ── a signed slip ── paid, once

- **A pass for each step:** one counter, one customer, one ticket, five minutes. No model ever chooses whose data it reads.
- **Two pens:** the desk signs for looking and proposing, the door for paying. Whoever takes over the agents still can't pay.
- **The state is in PostgreSQL:** a waiting ticket survives a crash, a restart and a new version.

## Start it

You need [uv](https://docs.astral.sh/uv/), Docker and [Ollama](https://ollama.com) with `ollama pull qwen3:4b-instruct`.

    uv sync && uv run python scripts/make_env.py
    docker compose up -d --wait
    uv run python -m desk.migrate && uv run python -m desk.seed
    uv run python -m desk.staff ben && uv run python -m desk.staff amara --lead
    uv run python scripts/all.py

Then open <http://127.0.0.1:8090>. The tests: `uv run pytest`. The exam: `uv run python -m exam.run practice team`.

## What we decided

- [Signed passes, and no login server between our own programs](docs/adr/0001-signed-passes.md)
- [The yes lives in the graph, and not in the MCP server](docs/adr/0002-the-yes-lives-in-the-graph.md): an old yes paid 290.00 for
  a question about 29.00 when we tried it the other way
- The plan on one page: [design.md](docs/design.md). When something is wrong: [runbook.md](docs/runbook.md). Who's responsible:
  [model-card.md](docs/model-card.md)

## What's still open

- We wrote the 48 tickets ourselves. Real customers write worse, longer, and with a photo.
- No money has ever moved: the bank is a table. A real one answers late, or twice, or not at all.
- What's wrong without a number or a day in it gets past the check.
- LangChain's MCP adapter is in beta (December 2026).
- One model, one ticket after the other. We haven't tried it with many customers at once.

All customers, bills and payments are invented. MIT licence.
