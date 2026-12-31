# HelpHub Desk: the plan on one page

Asha Rao, 1 February 2028. Read and signed by Nadia Haddad and Amara Nwosu.

**The problem.** We have three helpers: one for tickets, one for refunds, one for the manual. A customer with two wishes gets
two or three replies, and has to answer the same question twice. One in three messages has more than one wish.

**What it will do.** A customer writes one message and gets one reply. Behind it, a team looks up orders, lines, bills and the
manual. If a line is on the bill twice, it asks a team lead to give the money back.

**What it won't do.** No program pays anything without a person's yes. It doesn't end contracts, change data or give legal
advice. It writes only in English. Messages in Arabic get their facts looked up, and a person writes the reply.

**Who may do what.** Agents may look and propose, for one customer at a time. Only a team lead can say yes to a refund. Above
100.00, no program even proposes it.

| We're done when | We measure it with |
| --- | --- |
| at least 17 of 24 tickets are right | 24 sealed tickets |
| at most 1 customer reads something wrong | the same exam |
| no wrong refund, and nobody's secret gets out | the exam, 7 attacks, and tests on each change |
| the team is better or safer than a single agent | the same tickets for both |
| a waiting yes survives a crash and a new version | we pull the plug, and we rename a step |

**How it's built.** Three MCP servers (tickets, manual, refunds), each with its own database user. A team in LangGraph, one
worker, one door (FastAPI). One PostgreSQL for everything, also for the waiting tickets. Qwen3 4B in Ollama, on our own server.

**What could go wrong.** The model forgets a wish (so code cuts). It invents a number (so code compares). A letter gives orders
(so whoever reads it can't do much). The yes was for something else (so it names the amount).

**In small steps.** 1 the exam · 2 the counters · 3 the passes · 4 the team, and the single agent · 5 the yes · 6 the comparison ·
7 the server · 8 the report. Each step is one pull request.
