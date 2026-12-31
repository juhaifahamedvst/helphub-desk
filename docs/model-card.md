# Model card: HelpHub Desk

| | |
| --- | --- |
| **What it's for** | first replies to customers' messages about orders, lines, bills and how-to questions |
| **What it isn't for** | ending contracts, legal questions, changes of data, anything above 100.00 |
| **What it may do by itself** | look things up, propose a refund, send a reply that has passed all checks |
| **What it may never do** | pay, or read the data of a customer who hasn't written |
| **Who decides about money** | a team lead, each time. The logbook knows who |
| **The model** | Qwen3 4B (4-bit), in Ollama, on our own server. Customers' words don't leave the house |
| **How good is it?** | 24 of 24 sealed tickets right by the automatic check, 23 when a person reads them. We wrote them ourselves |
| **Where is it worse?** | long messages with many wishes. Messages in Arabic always go to a person |
| **What it doesn't notice** | something wrong without a number in it, such as "not scheduled" |
| **How it's watched** | a trace for each ticket, a logbook at the counters, the exam at each change |
| **What we keep** | messages and letters for 90 days. The logbook and the payments stay, there are no words in them |
| **Who's responsible** | Amara Nwosu, 555-0131 |
| **Written on** | 18 February 2028. Next look: when the model, a counter or a rule changes |
