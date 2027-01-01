import asyncio
import selectors
import sys


def new_event_loop() -> asyncio.AbstractEventLoop:
    """psycopg cannot use the default Windows event loop, so Windows gets a selector loop."""
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop(selectors.SelectSelector())
    return asyncio.new_event_loop()
