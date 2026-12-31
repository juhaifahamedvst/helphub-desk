# 2. The yes lives in the graph, and not in the MCP server

**Decided on** 9 February 2028.

**The question.** An MCP server can ask a person by itself (elicitation). Should the refund counter do that?

**What we do.** No. The graph stops (`interrupt`), and the answer becomes a signed slip with the request and the amount.

**Why.** We tried it (`scripts/old_yes.py`, langchain 1.7.1 and mcp 2.4.1). LangChain's adapter repeats the call when the graph
goes on, and gives the old yes to the *new* question: asked for 29.00, paid 290.00. MCP's own client asks again, but its
questions are only good for ten minutes, and only until the server is restarted.

**The price.** We've written the question, the slip and the comparison ourselves, about forty lines.

**We'd decide again if** the adapter binds an answer to the words of the question.
