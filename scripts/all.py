"""For your own PC: start the three counters, the worker and the door, in one window.

uv run python scripts/all.py      Ctrl+C ends all of them
"""

import subprocess
import sys
import time

PROGRAMS = [
    ["desk.counters.tickets"],
    ["desk.counters.manual"],
    ["desk.counters.refunds"],
    ["desk.worker"],
    ["uvicorn", "desk.api:app", "--port", "8090"],
]


def main() -> None:
    running = [subprocess.Popen([sys.executable, "-m", *words]) for words in PROGRAMS]
    print("http://127.0.0.1:8090")
    try:
        while all(one.poll() is None for one in running):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    for one in running:
        one.terminate()


if __name__ == "__main__":
    main()
