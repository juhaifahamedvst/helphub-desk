"""Start an async program. On Windows, PostgreSQL's driver needs the older kind of event loop."""

import asyncio
import selectors
import sys
from collections.abc import Coroutine


def older_loop() -> asyncio.AbstractEventLoop:
    return asyncio.SelectorEventLoop(selectors.SelectSelector())


def run[T](program: Coroutine[None, None, T]) -> T:
    return asyncio.run(program, loop_factory=older_loop if sys.platform == "win32" else None)
