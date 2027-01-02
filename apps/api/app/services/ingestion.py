"""Fetches job listings from every source and keeps our copy in step with them."""

import asyncio
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import structlog
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.monitoring import report
from app.repositories.ingestion import SUCCESS, IngestionRepository
from app.sources.base import Collected, JobIn, Source, SourceInfo
from app.sources.http import SourceClient, SourceError
from app.sources.registry import HOSTS, INFO, PAUSE, active_sources, adapters

log = structlog.get_logger()

BOARDS_AT_ONCE = 4
BATCH = 200
MISSES_BEFORE_CLOSING = 2
UNSEEN_DAYS = 30
RUN_LIMIT = timedelta(hours=1)
MAX_ERRORS = 50
SEARCH_CHARACTERS = 2_000


@dataclass
class SourceResult:
    """Counts of one source in one run."""

    source: str
    status: str = "success"
    fetched: int = 0
    created: int = 0
    updated: int = 0
    closed: int = 0
    invalid: int = 0
    skipped_over_cap: int = 0
    boards: int = 0
    boards_failed: int = 0
    errors: list[str] = field(default_factory=list)


class IngestionService:
    """Runs the sources. Each one has its own run record and its own failures."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], settings: Settings, http: httpx.AsyncClient) -> None:
        self.sessions, self.settings = sessions, settings
        self.client = SourceClient(http, HOSTS, pause=PAUSE)

    async def run(self, only: list[str] | None = None, *, ignore_interval: bool = False) -> list[SourceResult]:
        """Read every active source, or the named ones. A failing source never stops the others.

        A source that ran less than its `min_interval` ago is skipped, unless `ignore_interval` is set.
        Raises ValueError for a source that does not exist or is switched off.
        """
        active = active_sources(self.settings)
        if unknown := set(only or []) - set(active):
            raise ValueError(f"Not an active source: {', '.join(sorted(unknown))}")
        results = []
        for name in only or active:
            try:
                result = await self.run_source(name, ignore_interval=ignore_interval)
            except Exception as error:
                # A bug or a database problem in one source must not stop the next one.
                report("source failed", error, source=name)
                result = SourceResult(name, status="failed", errors=["The run stopped on an unexpected error"])
            results.append(result)
        return results

    async def run_source(self, name: str, *, ignore_interval: bool = False) -> SourceResult:
        """Fetch, check, store and close the jobs of one source, and record the run."""
        now = datetime.now(UTC)
        async with self.sessions.begin() as db:
            repo = IngestionRepository(db)
            await repo.fail_old_runs(now - RUN_LIMIT, now)
            if await repo.last_start(name, ("running",)):
                return SourceResult(name, status="skipped", errors=["Another run is still working on this source"])
            last = await repo.last_start(name, (*SUCCESS, "failed"))
            if last and not ignore_interval and now - last < INFO[name].min_interval:
                return SourceResult(name, status="skipped", errors=["It ran a short while ago"])
            run_id = (await repo.start_run(name, now)).id

        result = SourceResult(name, status="failed")
        try:
            await self._read_all(name, now, result)
            if result.boards_failed < result.boards:
                result.status = "partial" if result.errors else "success"
                async with self.sessions.begin() as db:
                    before = now - timedelta(days=UNSEEN_DAYS)
                    result.closed += await IngestionRepository(db).close_unseen(name, before, now)
        finally:
            async with self.sessions.begin() as db:
                await IngestionRepository(db).finish_run(run_id, _run_values(result))
        log.info("source finished", source=name, status=result.status, fetched=result.fetched)
        return result

    async def _read_all(self, name: str, now: datetime, result: SourceResult) -> None:
        """Fetch a few boards at a time and store them one by one, so memory stays small."""
        # region: a-few-at-once
        gate = asyncio.Semaphore(BOARDS_AT_ONCE)
        store = asyncio.Lock()

        async def one(source: Source) -> None:
            async with gate:
                label = source.board or name
                try:
                    found = await _collect(source)
                except SourceError as error:
                    found, problem = None, str(error)
                except (KeyError, TypeError, AttributeError, ValueError) as error:
                    found, problem = None, f"unknown format ({type(error).__name__})"
                async with store:
                    if found is None:
                        result.boards_failed += 1
                        result.errors.append(f"{label}: {problem}")
                        return
                    await self._store(source, found, now, result)

        boards = adapters(name, self.client, self.settings)
        result.boards = len(boards)
        async with asyncio.TaskGroup() as group:
            for source in boards:
                group.create_task(one(source))
        # endregion: a-few-at-once

    async def _store(self, source: Source, found: Collected, now: datetime, result: SourceResult) -> None:
        name, label = source.info.name, source.board or source.info.name
        result.fetched += len(found.seen)
        result.invalid += found.invalid
        for start in range(0, len(found.jobs), BATCH):
            async with self.sessions.begin() as db:
                batch = found.jobs[start : start + BATCH]
                made, changed, skipped = await store_jobs(db, source.info, batch, now, self.settings.max_active_jobs)
            result.created += made
            result.updated += changed
            result.skipped_over_cap += skipped
        if not found.jobs:
            # No listings, or none we understand, is more often a fault than a company that closed everything.
            result.errors.append(f"{label}: {'unknown format' if found.seen else 'no listings'}, nothing was closed")
            return
        if found.invalid:
            result.errors.append(f"{label}: {found.invalid} of {len(found.seen)} listings were not valid")
            if found.invalid * 2 > len(found.seen):
                return
        async with self.sessions.begin() as db:
            repo = IngestionRepository(db)
            if seen := list(found.seen):
                await repo.touch(name, seen, now)
            result.closed += await repo.close_missing(
                name, source.board, now, now, source.covers_from, MISSES_BEFORE_CLOSING
            )

    async def clean_up(self) -> dict[str, int]:
        """Remove what nobody needs any more, so the free database does not fill up.

        Deletes listings closed for 30 days that nobody tracks, applications removed 30 days ago, companies without
        jobs, and run records older than 90 days.
        """
        now = datetime.now(UTC)
        month = now - timedelta(days=30)
        async with self.sessions.begin() as db:
            repo = IngestionRepository(db)
            return {
                "closed_jobs": await repo.delete_closed_jobs(month),
                "removed_applications": await repo.delete_removed_applications(month),
                "unused_companies": await repo.delete_unused_companies(timedelta(days=1), now),
                "old_runs": await repo.delete_old_runs(now - timedelta(days=90)),
            }


async def store_jobs(
    db: AsyncSession, info: SourceInfo, jobs: list[JobIn], now: datetime, most_open: int
) -> tuple[int, int, int]:
    """Add new jobs of one source and replace changed ones. Returns how many were new, changed, and left out.

    When only some new jobs fit under the cap, the newest ones are kept.
    """
    repo = IngestionRepository(db)
    known = await repo.known(info.name, [job.external_id for job in jobs])
    fresh = [job for job in jobs if job.external_id not in known]
    room = max(0, most_open - await repo.open_jobs()) if fresh else 0
    skipped = max(0, len(fresh) - room)
    if skipped:
        fresh.sort(key=lambda job: job.posted_at or datetime.min.replace(tzinfo=UTC), reverse=True)
        fresh = fresh[:room]
    changed = [job for job in jobs if job.external_id in known and known[job.external_id] != (job.content_hash, False)]
    write = [*fresh, *changed]
    companies = await repo.company_ids({job.company_key: job.company for job in write})
    rows = [_row(info, job, companies[job.company_key], now) for job in write]
    await repo.upsert(rows, {job.external_id: (job.html, job.text) for job in write}, now)
    return len(fresh), len(changed), skipped


async def _collect(source: Source) -> Collected:
    """Everything a source returns now. One listing we cannot read does not lose the others."""
    found = Collected()
    reasons: Counter[str] = Counter()
    async for raw in source.fetch():
        if raw.external_id in found.seen:
            continue
        found.seen.add(raw.external_id)
        try:
            found.jobs.append(source.normalize(raw))
        except (KeyError, TypeError, AttributeError, ValueError) as error:
            found.invalid += 1
            reasons[_reason(error)] += 1
    if reasons:
        log.warning("listings not valid", source=source.info.name, reasons=dict(reasons))
    return found


def _reason(error: Exception) -> str:
    """The failing field only. Error texts can repeat the whole listing."""
    if isinstance(error, ValidationError):
        return ", ".join(sorted({str(e["loc"][0]) if e["loc"] else "listing" for e in error.errors()}))
    return type(error).__name__


def _row(info: SourceInfo, job: JobIn, company_id: uuid.UUID, now: datetime) -> dict[str, Any]:
    words = [job.company, job.location or "", " ".join(job.skills), job.text[:SEARCH_CHARACTERS]]
    return {
        "id": uuid.uuid4(),
        "source": info.name,
        "external_id": job.external_id,
        "company_id": company_id,
        "public_only": info.public_only,
        "title": job.title,
        "url": job.url,
        "location": job.location,
        "remote": job.remote,
        "seniority": job.seniority,
        "employment_type": job.employment_type,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "salary_period": job.salary_period,
        "skills": job.skills,
        "posted_at": job.posted_at,
        "dedupe_key": job.dedupe_key,
        "content_hash": job.content_hash,
        "last_seen_at": now,
        "search_text": "\n".join(words),
    }


def _run_values(result: SourceResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "finished_at": datetime.now(UTC),
        "fetched": result.fetched,
        "created": result.created,
        "updated": result.updated,
        "closed": result.closed,
        "invalid": result.invalid,
        "errors": result.errors[:MAX_ERRORS],
    }
