# When something is wrong

All commands run in the folder of the project on the server.

    alias dc='docker compose -f compose.prod.yaml --env-file .env --env-file release.env'

**Is everything running?** `dc ps -a`. All programs are "healthy", only `migrate` has ended (0).

**Tickets stay on "the team is on it".** `dc logs worker --tail 50`. If the model is gone: `dc restart model`. The worker goes on
by itself, after the last finished step.

**A ticket is "broken".** The team has tried it three times. A person answers it. The reason is in the ticket, for the staff only.

**Too many tickets for people.** Look at the notes: is it always the same reason? "The tool … isn't the one that we've read" means
that a counter has changed. Somebody has to read it: `uv run python -m desk.tools`, on the PC, and then a pull request.

**Back to the version before.** `uv run python scripts/deploy.py --back`

**Bring the data back.** `uv run python scripts/backup.py test` shows that the newest copy can be read. To really bring it back:
stop `worker`, `refunds` and `door` first. Payments after the copy are missing then: compare with the bank.

**Stop everything that has to do with money.** `dc stop refunds`. The tickets wait. Nothing gets lost.

**A key has got out.** Make a new `.env` (scripts/make_env.py), and start again with `deploy.py`. All old passes and slips are
worthless at once. Team leads must say yes again to what was still on its way.

**Who to call.** Amara Nwosu, 555-0131 (tickets). Tomas Rivera, 555-0132 (server).
