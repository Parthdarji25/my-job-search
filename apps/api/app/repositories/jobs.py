"""Queries for searching listings. Jobs that people typed in themselves are never part of them."""

import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, and_, case, exists, func, or_, select, true, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.jobs import JobQuery, Wishes
from app.core.places import place_pattern
from app.models import Application, Company, Job, JobDescription, JobEmbedding, SavedSearch

type JobTable = type[Job]


def listed_at(job: JobTable) -> ColumnElement[datetime]:
    """When the source posted the job, or when we first saw it if the source does not say."""
    return func.coalesce(job.posted_at, job.created_at)


def visible(job: JobTable, *, signed_in: bool) -> ColumnElement[bool]:
    """Listings that may be shown. A manual job belongs to one person, and some sources forbid signed-in use."""
    public = and_(job.owner_user_id.is_(None), job.source != "manual")
    return and_(public, job.public_only.is_(False)) if signed_in else public


def conditions(job: JobTable, filters: JobQuery, now: datetime, *, signed_in: bool) -> list[ColumnElement[bool]]:
    found = [visible(job, signed_in=signed_in), job.closed_at.is_(None)]
    if filters.q:
        found.append(job.search.op("@@", is_comparison=True)(func.websearch_to_tsquery("english", filters.q)))
    if filters.location:
        found.append(job.location.op("~*", is_comparison=True)(place_pattern(filters.location)))
    if filters.remote:
        found.append(job.remote.is_(True))
    if filters.seniority:
        found.append(job.seniority.in_(filters.seniority))
    if filters.salary_min is not None:
        # Only yearly salaries in the same currency can be compared without guessing.
        found += [
            job.salary_currency == filters.salary_currency,
            job.salary_period == "year",
            func.coalesce(job.salary_max, job.salary_min) >= filters.salary_min,
        ]
    if filters.posted_days:
        found.append(listed_at(job) >= now - timedelta(days=filters.posted_days))
    if filters.source:
        found.append(job.source.in_(filters.source))
    return found


def first_of_group(where: list[ColumnElement[bool]], others: list[ColumnElement[bool]], other: Any) -> Any:
    """Keep one job of each group of duplicates: an unrestricted source first, then the newest."""
    better = tuple_(case((other.public_only, 0), else_=1), listed_at(other), other.id) > tuple_(
        case((Job.public_only, 0), else_=1), listed_at(Job), Job.id
    )
    return [*where, ~exists().where(other.dedupe_key == Job.dedupe_key, better, *others)]


class JobRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def _search(self, filters: JobQuery, now: datetime, *, signed_in: bool) -> list[ColumnElement[bool]]:
        other = aliased(Job)
        mine = conditions(Job, filters, now, signed_in=signed_in)
        theirs = conditions(other, filters, now, signed_in=signed_in)
        found: list[ColumnElement[bool]] = first_of_group(mine, theirs, other)
        return found

    async def page(
        self,
        filters: JobQuery,
        now: datetime,
        *,
        signed_in: bool,
        after: tuple[int, datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[tuple[Job, str, int]]:
        """Jobs whose title has the searched words first, then newest first, with the company name."""
        # region: title-first
        title_hit: ColumnElement[int] = case((true(), 1))
        if filters.q:
            words = func.websearch_to_tsquery("english", filters.q)
            title_hit = case((func.to_tsvector("english", Job.title).op("@@", is_comparison=True)(words), 1), else_=0)
        # endregion: title-first
        query = (
            select(Job, Company.name, title_hit)
            .join(Company, Company.id == Job.company_id)
            .where(*self._search(filters, now, signed_in=signed_in))
            .limit(limit)
        )
        order = (listed_at(Job).desc(), Job.id.desc())
        if filters.q:
            query = query.order_by(title_hit.desc(), *order)
            if after:
                query = query.where(tuple_(title_hit, listed_at(Job), Job.id) < after)
        else:
            # Without words this order is an index, so the newest jobs come back without sorting everything.
            query = query.order_by(*order)
            if after:
                query = query.where(tuple_(listed_at(Job), Job.id) < after[1:])
        return [(job, name, hit) for job, name, hit in await self.db.execute(query)]

    async def count(self, filters: JobQuery, now: datetime, *, signed_in: bool) -> int:
        """Different jobs that fit, counting a job from several sources once."""
        query = select(func.count(Job.dedupe_key.distinct())).where(*conditions(Job, filters, now, signed_in=signed_in))
        return await self.db.scalar(query) or 0

    async def count_new(self, filters: JobQuery, since: datetime, now: datetime, most: int) -> int:
        """Jobs found since a moment, for signed-in alerts. Stops counting at `most`."""
        rows = (
            select(Job.dedupe_key)
            .where(Job.created_at > since, *conditions(Job, filters, now, signed_in=True))
            .group_by(Job.dedupe_key)
            .limit(most)
        )
        return await self.db.scalar(select(func.count()).select_from(rows.subquery())) or 0

    async def candidates(self, filters: JobQuery, wishes: Wishes, now: datetime, limit: int) -> list[tuple[Job, str]]:
        """Jobs for a signed-in person that share a skill or a role with their profile, roughly best first.

        The rough order only decides which jobs are scored. An empty profile gets the newest jobs.
        """
        fits: list[ColumnElement[bool]] = []
        rough: list[ColumnElement[int]] = []
        if wishes.skills:
            skills = list(wishes.skills.values())
            fits.append(Job.skills.overlap(skills))
            rough += [case((Job.skills.contains([skill]), 1), else_=0) for skill in skills[:30]]
        if wishes.role_names:
            words = func.websearch_to_tsquery("english", " or ".join(f'"{role}"' for role in wishes.role_names))
            title_fits = func.to_tsvector("english", Job.title).op("@@", is_comparison=True)(words)
            fits.append(title_fits)
            rough.append(case((title_fits, 3), else_=0))
        near = [
            Job.location.op("~*", is_comparison=True)(place_pattern(place)) for place in wishes.places if place.strip()
        ]
        if wishes.remote_ok:
            near.append(Job.remote.is_(True))
        if near and fits:
            rough.append(case((or_(*near), 2), else_=0))
        order = (listed_at(Job).desc(), Job.id.desc())
        query = (
            select(Job, Company.name)
            .join(Company, Company.id == Job.company_id)
            .where(*self._search(filters, now, signed_in=True), or_(*fits) if fits else true())
            .order_by(*([sum(rough[1:], rough[0]).desc()] if rough else []), *order)
            .limit(limit)
        )
        return [(job, name) for job, name in await self.db.execute(query)]

    # region: nearest
    async def nearest(
        self, filters: JobQuery, model: str, vector: list[float], now: datetime, limit: int
    ) -> list[tuple[Job, str]]:
        """Jobs for a signed-in person whose text is closest in meaning to a vector, closest first."""
        # The index finds near vectors first and the filters remove some of them, so it must look further than usual.
        await self.db.execute(select(func.set_config("hnsw.ef_search", "200", True)))
        await self.db.execute(select(func.set_config("hnsw.iterative_scan", "relaxed_order", True)))
        query = (
            select(Job, Company.name)
            .join(JobEmbedding, JobEmbedding.job_id == Job.id)
            .join(Company, Company.id == Job.company_id)
            .where(JobEmbedding.embedding_model == model, *self._search(filters, now, signed_in=True))
            .order_by(JobEmbedding.embedding.cosine_distance(vector))
            .limit(limit)
        )
        return [(job, name) for job, name in await self.db.execute(query)]

    # endregion: nearest

    async def sources(self, keys: Sequence[str], *, signed_in: bool) -> list[Job]:
        """Every listing of the given groups, open ones first."""
        if not keys:
            return []
        query = (
            select(Job)
            .where(Job.dedupe_key.in_(keys), visible(Job, signed_in=signed_in))
            .order_by(Job.closed_at.is_not(None), Job.public_only, Job.source, Job.id)
        )
        return list(await self.db.scalars(query))

    async def get(self, job_id: uuid.UUID, *, signed_in: bool) -> tuple[Job, str, str] | None:
        """A listing with its company name and description. Closed ones still open, marked as closed."""
        found = await self.db.execute(
            select(Job, Company.name, func.coalesce(JobDescription.html, ""))
            .join(Company, Company.id == Job.company_id)
            .outerjoin(JobDescription, JobDescription.job_id == Job.id)
            .where(Job.id == job_id, visible(Job, signed_in=signed_in))
        )
        row = found.one_or_none()
        return (row[0], row[1], row[2]) if row else None

    async def text(self, job_id: uuid.UUID) -> str | None:
        return await self.db.scalar(select(JobDescription.text).where(JobDescription.job_id == job_id))

    async def tracked(self, user_id: uuid.UUID, keys: Sequence[str]) -> dict[str, uuid.UUID]:
        """The user's application for each group of listings they already track."""
        if not keys:
            return {}
        found = await self.db.execute(
            select(Job.dedupe_key, Application.id)
            .join(Application, Application.job_id == Job.id)
            .where(
                Application.user_id == user_id,
                Application.deleted_at.is_(None),
                Job.owner_user_id.is_(None),
                Job.dedupe_key.in_(keys),
            )
        )
        return {key: application_id for key, application_id in found}

    async def newest(self, limit: int) -> list[tuple[uuid.UUID, datetime]]:
        """Open jobs that search engines may list."""
        found = await self.db.execute(
            select(Job.id, Job.updated_at)
            .where(visible(Job, signed_in=True), Job.closed_at.is_(None))
            .order_by(listed_at(Job).desc(), Job.id.desc())
            .limit(limit)
        )
        return [(job_id, updated_at) for job_id, updated_at in found]


class SavedSearchRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def all(self, user_id: uuid.UUID) -> list[SavedSearch]:
        query = select(SavedSearch).where(SavedSearch.user_id == user_id)
        return list(await self.db.scalars(query.order_by(SavedSearch.created_at.desc(), SavedSearch.id.desc())))

    async def get(self, user_id: uuid.UUID, search_id: uuid.UUID) -> SavedSearch | None:
        return await self.db.scalar(
            select(SavedSearch)
            .where(SavedSearch.id == search_id, SavedSearch.user_id == user_id)
            .execution_options(populate_existing=True)
        )
