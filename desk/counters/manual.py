"""The second counter: HelpHub's manual.

uv run python -m desk.counters.manual
"""

from typing import Annotated, TypedDict

from mcp.types import ToolAnnotations
from pydantic import Field

from desk.counters.common import counter, note, run
from desk.db import pool

Question = Annotated[str, Field(description="The customer's question, in a few English words")]
SEARCH = """
WITH asked AS (SELECT unnest(tsvector_to_array(to_tsvector('english', %s))) AS word),
known AS (SELECT word, ln(sum(count(*)) OVER () / count(*)) AS worth
          FROM sections, unnest(words) AS word GROUP BY word),  -- a rare word is worth more
found AS (SELECT id, title, body,
                 sum(worth * CASE WHEN word = ANY(title_words) THEN 2 ELSE 1 END) AS points
          FROM sections JOIN asked ON word = ANY(words) JOIN known USING (word)
          GROUP BY id, title, body)
SELECT id, title, body FROM found  -- the second one only if it fits nearly as well
WHERE points > 0.7 * (SELECT max(points) FROM found) ORDER BY points DESC, id LIMIT 2"""

mcp = counter("manual", "HelpHub's manual: how things work, and what the rules are.")


class Section(TypedDict):
    section: str
    title: str
    text: str


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def search_manual(question: Question) -> list[Section]:
    """Find the section of the manual that fits best. For how-to questions, rules and fees."""
    note("manual", "search_manual", "manual:read")
    with pool("manual").connection() as db:
        rows = db.execute(SEARCH, (question,)).fetchall()
    return [Section(section=r["id"], title=r["title"], text=r["body"]) for r in rows]


if __name__ == "__main__":
    run(mcp)
