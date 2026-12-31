"""One ticket, through all five programs, on one page.

uv run python scripts/timeline.py 1001
uv run python scripts/timeline.py 1001 --folder server-traces
"""

import argparse
import json
from pathlib import Path
from typing import Any

WIDTH = 30


def spans(folder: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for file in sorted(folder.glob("*.jsonl"))
        for line in file.read_text(encoding="utf-8").splitlines()
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("ticket", type=int)
    parser.add_argument("--folder", type=Path, default=Path("traces"))
    asked = parser.parse_args()
    everything = spans(asked.folder)
    traces = {one["trace"] for one in everything if one["about"].get("ticket") == asked.ticket}
    mine = sorted(
        (one for one in everything if one["trace"] in traces), key=lambda one: one["start"]
    )
    shown = [one for one in mine if "discover" not in one["step"] and "list" not in one["step"]]
    shown = [one for one in shown if not one["step"].startswith("MCP send")]
    for trace in sorted(
        traces, key=lambda t: min(one["start"] for one in mine if one["trace"] == t)
    ):
        rows = [one for one in shown if one["trace"] == trace]
        begin = min(one["start"] for one in rows)
        whole = max(one["start"] + one["seconds"] for one in rows) - begin + 0.001
        print(f"trace {trace[:8]}, {whole:.1f} s")
        for one in rows:
            left = round((one["start"] - begin) / whole * WIDTH)
            long = max(1, round(one["seconds"] / whole * WIDTH))
            bar = " " * min(left, WIDTH - 1) + "█" * min(long, WIDTH - min(left, WIDTH - 1))
            print(f"{one['program']:10}{one['step'][:26]:27}{one['seconds']:7.2f} s  {bar}")


if __name__ == "__main__":
    main()
