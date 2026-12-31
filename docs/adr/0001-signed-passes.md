# 1. Signed passes, and no login server between our own programs

**Decided on** 4 February 2028.

**The question.** How do the counters know who's asking, and for which customer?

**What we do.** Code signs a short pass for each step (Ed25519): one counter, one customer, one ticket, a few rights, five minutes.
There are two keys. The desk signs for looking and proposing. The door, where people log in, signs for paying.

**What we didn't take.** A login server with OAuth, as in MCP's specification. It's the right way if other companies' programs
should use our counters. Here, all programs are ours and run in one closed network, and a login server would be one more thing
to look after.

**The price.** We look after two keys ourselves. A pass can't be taken back, it can only get old. That's why it's five minutes.

**We'd decide again if** somebody from outside wants to use a counter.
