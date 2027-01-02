"""Queries for storing what job sources return. Only ingestion and cleanup use them."""

import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, case, delete, exists, func, select, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Company, IngestionRun, Job, JobDescription

SUCCESS = ("success", "partial")


class IngestionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def last_start(self, source: str, statuses: Sequence[str]) -> datetime | None:
        return await self.db.scalar(
            select(func.max(IngestionRun.started_at)).where(
                IngestionRun.source == source, IngestionRun.status.in_(statuses)
            )
        )

    async def start_run(self, source: str, now: datetime) -> IngestionRun:
        run = IngestionRun(id=uuid.uuid4(), source=source, started_at=now)
        self.db.add(run)
        await self.db.flush()
        return run

    async def finish_run(self, run_id: uuid.UUID, values: dict[str, Any]) -> None:
        await self.db.execute(update(IngestionRun).where(IngestionRun.id == run_id).values(**values))

    async def fail_old_runs(self, before: datetime, now: datetime) -> None:
        """A run that was cut off never wrote its end."""
        await self.db.execute(
            update(IngestionRun)
            .where(IngestionRun.status == "running", IngestionRun.started_at < before)
            .values(status="failed", finished_at=now, errors=["The run stopped before it finished"])
        )

    async def company_ids(self, names: dict[str, str]) -> dict[str, uuid.UUID]:
        """IDs by normalized name, creating companies we have not met."""
        if not names:
            return {}
        # Sorted, so two runs at once lock rows in the same order.
        rows = [{"id": uuid.uuid4(), "name": names[key], "normalized_name": key} for key in sorted(names)]
        await self.db.execute(insert(Company).values(rows).on_conflict_do_nothing(index_elements=["normalized_name"]))
        found = await self.db.execute(
            select(Company.normalized_name, Company.id).where(Company.normalized_name.in_(names))
        )
        return {key: company_id for key, company_id in found}

    async def known(self, source: str, external_ids: Sequence[str]) -> dict[str, tuple[str, bool]]:
        """Content hash and whether the job is closed, by the source's own ID.

        A job without its text has an empty hash, so that it is written again. Backups leave the texts out.
        """
        has_text = exists().where(JobDescription.job_id == Job.id)
        found = await self.db.execute(
            select(Job.external_id, case((has_text, Job.content_hash), else_=""), Job.closed_at.is_not(None)).where(
                Job.source == source, Job.external_id.in_(external_ids)
            )
        )
        return {external_id: (content_hash, closed) for external_id, content_hash, closed in found}

    async def upsert(self, rows: list[dict[str, Any]], texts: dict[str, tuple[str, str]], now: datetime) -> None:
        """Insert or replace jobs of one source, with their descriptions by external ID."""
        if not rows:
            return
        statement = insert(Job).values(rows)
        new, old = statement.excluded, Job.__table__.c
        # The same listing keeps its details, because AI may have found some that our rules did not.
        same = old.content_hash == new.content_hash
        keep = {"id", "source", "external_id", "last_seen_at"}
        changed = {name: case((same, old[name]), else_=new[name]) for name in rows[0] if name not in keep}
        found = await self.db.execute(
            statement.on_conflict_do_update(
                index_elements=["source", "external_id"],
                set_={**changed, "last_seen_at": now, "updated_at": now, "closed_at": None, "missed_runs": 0},
            ).returning(Job.external_id, Job.id)
        )
        descriptions = [
            {"job_id": job_id, "html": texts[external_id][0], "text": texts[external_id][1]}
            for external_id, job_id in found
        ]
        saved = insert(JobDescription).values(descriptions)
        await self.db.execute(
            saved.on_conflict_do_update(
                index_elements=["job_id"], set_={"html": saved.excluded.html, "text": saved.excluded.text}
            )
        )

    async def touch(self, source: str, external_ids: Sequence[str], now: datetime) -> None:
        """Unchanged jobs only get a new "seen" time, which keeps the write small."""
        if external_ids:
            await self.db.execute(
                update(Job)
                .where(Job.source == source, Job.external_id.in_(external_ids))
                .values(last_seen_at=now, missed_runs=0, updated_at=Job.updated_at)
                .execution_options(synchronize_session=False)
            )

    async def close_missing(
        self, source: str, board: str, started: datetime, now: datetime, covers_from: datetime | None, misses: int
    ) -> int:
        """Count a miss for open jobs of this board that the run did not see, and close those missed often enough."""
        scope: list[ColumnElement[bool]] = [
            Job.source == source,
            Job.closed_at.is_(None),
            Job.last_seen_at < started,
            Job.external_id.startswith(f"{board}:", autoescape=True) if board else true(),
        ]
        if covers_from is not None:
            scope.append(Job.posted_at > covers_from)
        # region: close-missing
        closed = await self.db.scalars(
            update(Job)
            .where(*scope)
            .values(
                missed_runs=Job.missed_runs + 1,
                closed_at=case((Job.missed_runs + 1 >= misses, now), else_=None),
                updated_at=Job.updated_at,
            )
            .returning(Job.closed_at)
            .execution_options(synchronize_session=False)
        )
        # endregion: close-missing
        return sum(value is not None for value in closed)

    async def close_unseen(self, source: str, before: datetime, now: datetime) -> int:
        """Close jobs that no run has seen for a long time, such as those of a board we no longer read."""
        closed = await self.db.scalars(
            update(Job)
            .where(Job.source == source, Job.closed_at.is_(None), Job.last_seen_at < before)
            .values(closed_at=now)
            .returning(Job.id)
            .execution_options(synchronize_session=False)
        )
        return len(closed.all())

    async def open_jobs(self) -> int:
        """Open listings from sources. Jobs that people typed in do not count toward the cap."""
        query = select(func.count()).where(Job.closed_at.is_(None), Job.owner_user_id.is_(None))
        return await self.db.scalar(query) or 0

    async def delete_closed_jobs(self, before: datetime) -> int:
        """Delete listings closed before the given time, unless somebody tracks them."""
        gone = await self.db.scalars(
            delete(Job)
            .where(
                Job.owner_user_id.is_(None),
                Job.closed_at < before,
                ~exists().where(Application.job_id == Job.id),
            )
            .returning(Job.id)
            .execution_options(synchronize_session=False)
        )
        return len(gone.all())

    async def delete_removed_applications(self, before: datetime) -> int:
        """Delete for good the applications that were removed before the given time, with their private jobs."""
        gone = await self.db.execute(
            delete(Application)
            .where(Application.deleted_at < before)
            .returning(Application.id, Application.job_id)
            .execution_options(synchronize_session=False)
        )
        rows = gone.all()
        if job_ids := [job_id for _, job_id in rows if job_id]:
            await self.db.execute(
                delete(Job)
                .where(Job.id.in_(job_ids), Job.source == "manual", ~exists().where(Application.job_id == Job.id))
                .execution_options(synchronize_session=False)
            )
        return len(rows)

    async def delete_old_runs(self, before: datetime) -> int:
        gone = await self.db.scalars(
            delete(IngestionRun).where(IngestionRun.started_at < before).returning(IngestionRun.id)
        )
        return len(gone.all())

    async def delete_unused_companies(self, age: timedelta, now: datetime) -> int:
        gone = await self.db.scalars(
            delete(Company)
            .where(Company.created_at < now - age, ~exists().where(Job.company_id == Company.id))
            .returning(Company.id)
            .execution_options(synchronize_session=False)
        )
        return len(gone.all())
