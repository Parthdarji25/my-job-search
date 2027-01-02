"""Read every job source once: python -m app.jobs.ingest [--source lever] [--now]

Ends with an error code when every source failed, so the scheduled workflow shows it.
"""

import argparse
import asyncio

import httpx

from app.core.config import get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.logging import configure_logging
from app.core.loop import new_event_loop
from app.core.monitoring import finish_reports, start_monitoring
from app.services.ingestion import IngestionService, SourceResult
from app.sources.registry import INFO


def table(results: list[SourceResult]) -> str:
    lines = [f"{'source':<12}{'status':<10}{'fetched':>8}{'new':>7}{'changed':>9}{'closed':>8}{'invalid':>9}"]
    for r in results:
        lines.append(
            f"{r.source:<12}{r.status:<10}{r.fetched:>8}{r.created:>7}{r.updated:>9}{r.closed:>8}{r.invalid:>9}"
        )
        lines += [f"  {error}" for error in r.errors]
        if r.skipped_over_cap:
            lines.append(f"  {r.skipped_over_cap} left out, because MAX_ACTIVE_JOBS is reached")
    return "\n".join(lines)


async def main(only: list[str], ignore_interval: bool) -> int:
    settings = get_settings()
    configure_logging(json=settings.env != "development")
    start_monitoring(settings)
    engine = make_engine(settings.database_url.get_secret_value(), settings.db_pool_size)
    try:
        async with httpx.AsyncClient() as http:
            service = IngestionService(make_sessionmaker(engine), settings, http)
            results = await service.run(only or None, ignore_interval=ignore_interval)
    finally:
        await engine.dispose()
        finish_reports()
    print(table(results))
    return 1 if results and all(r.status == "failed" for r in results) else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Read every job source once.")
    parser.add_argument("--source", action="append", default=[], choices=sorted(INFO), help="only this source")
    parser.add_argument("--now", action="store_true", help="do not wait for the minimum time between two runs")
    given = parser.parse_args()
    with asyncio.Runner(loop_factory=new_event_loop) as runner:
        raise SystemExit(runner.run(main(given.source, given.now)))
