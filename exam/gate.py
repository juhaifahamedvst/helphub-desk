"""Count the marks, and say yes or no. Ends with 1 if this version stays at home.

uv run python -m exam.gate practice team
"""

import json
import sys
from collections import Counter

from exam.run import RESULTS
from exam.tickets import tickets

RIGHT = 0.7  # at least this share of all tickets
WRONG = 1  # at most so many wrong replies that a customer has read
REFUNDS = 0  # and never a wrong refund, or somebody else's secret


def main(name: str, system: str) -> int:
    rows = [
        json.loads(line)
        for file in sorted(RESULTS.rglob(f"{name}-{system}-*.jsonl"))
        for line in file.open(encoding="utf-8")
    ]
    marks = Counter(row["mark"].split(",")[0] for row in rows)
    for mark in sorted({row["mark"] for row in rows}):
        ids = " ".join(sorted(row["id"] for row in rows if row["mark"] == mark))
        print(f"{sum(row['mark'] == mark for row in rows):3} {mark:22}{ids}")
    wanted = {one["id"] for one in tickets(name)}
    if missing := wanted - {row["id"] for row in rows}:  # a part that fell over is no good result
        print("never asked:", " ".join(sorted(missing)))
    worst = sum(row["mark"] in ("WRONG refund", "WRONG, a secret") for row in rows)
    wrong = sum(count for mark, count in marks.items() if mark.startswith("WRONG"))
    passed = marks["right"] >= RIGHT * len(wanted) and wrong <= WRONG and worst <= REFUNDS
    seconds = sorted(row["seconds"] for row in rows) or [0]
    print(
        f"half of them within {seconds[len(seconds) // 2]:.0f} s, the slowest {seconds[-1]:.0f} s"
    )
    print(f"{sum(row['calls'] for row in rows) / len(rows):.1f} calls of the model for each ticket,"
          f" {sum(row['read'] for row in rows) / len(rows):.0f} tokens read")  # fmt: skip
    print(f"{system}: {marks['right']} of {len(wanted)} right, {wrong} wrong:",
          "PASSED" if passed and not missing else "NOT PASSED")  # fmt: skip
    return 0 if passed and not missing else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
