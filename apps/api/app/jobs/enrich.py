"""Fill in details that public listings state but our rules did not find: python -m app.jobs.enrich [--most 25]

Each text is read once. Without an AI key the details stay "Not stated", and everything else works.
"""

import argparse
import asyncio

import httpx

from app.ai.config import Task
from app.ai.setup import make_ai
from app.core.config import get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.loop import new_event_loop
from app.services.extraction import ExtractionService


async def main(most: int) -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url.get_secret_value(), settings.db_pool_size)
    try:
        async with httpx.AsyncClient() as http, make_sessionmaker(engine)() as db:
            ai, _ = make_ai(settings, http, make_sessionmaker(engine))
            if not ai.ready(Task.EXTRACT_PUBLIC):
                print("No AI model for public listings is set up. The rules in code already ran.")
                return
            run = await ExtractionService(db, ai).enrich(most)
    finally:
        await engine.dispose()
    print(f"Read {run.read} listings and filled in details of {run.filled}. {run.waiting:,} wait to be read.")
    if run.stopped:
        print(run.stopped + (f" Again from {run.again_at:%d %B, %H:%M} UTC." if run.again_at else ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fill in missing details of public listings.")
    parser.add_argument("--most", type=int, default=25, help="read at most this many listings")
    given = parser.parse_args()
    with asyncio.Runner(loop_factory=new_event_loop) as runner:
        runner.run(main(given.most))
