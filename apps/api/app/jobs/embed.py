"""Make vectors for new and changed listings: python -m app.jobs.embed [--most 500] [--replace]

Stops when the free amount of the day is used up. The listings that are left wait for the next run, and search by words
works in the meantime. `--replace` is for a change of the model: it first deletes the vectors of the old one.
"""

import argparse
import asyncio

import httpx

from app.ai.setup import make_ai
from app.core.config import get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.errors import ConflictError
from app.core.loop import new_event_loop
from app.services.vectors import VectorService


async def main(most: int | None, *, replace: bool) -> int:
    settings = get_settings()
    engine = make_engine(settings.database_url.get_secret_value(), settings.db_pool_size)
    try:
        async with httpx.AsyncClient() as http, make_sessionmaker(engine)() as db:
            _, embedder = make_ai(settings, http, make_sessionmaker(engine))
            if not embedder.ready:
                print("No model for vectors is set up. Search by words works without one.")
                return 0
            service = VectorService(db, embedder)
            if replace:
                print(f"Deleted {await service.replace_model():,} vectors of another model.")
            run = await service.embed_jobs(most)
    except ConflictError as error:
        print(error.message)
        return 1
    finally:
        await engine.dispose()
    print(f"Made {run.made:,} vectors with {embedder.name}. {run.waiting:,} listings wait for one.")
    if run.stopped:
        print(run.stopped + (f" Again from {run.again_at:%d %B, %H:%M} UTC." if run.again_at else ""))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Make vectors for new and changed listings.")
    parser.add_argument("--most", type=int, help="stop after this many listings")
    parser.add_argument("--replace", action="store_true", help="delete the vectors of another model first")
    given = parser.parse_args()
    with asyncio.Runner(loop_factory=new_event_loop) as runner:
        raise SystemExit(runner.run(main(given.most, replace=given.replace)))
