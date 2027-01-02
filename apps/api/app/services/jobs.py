import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import Embedder
from app.core.config import Settings
from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.core.jobs import JobQuery, Wishes
from app.core.paging import decode_rank_cursor, encode_rank_cursor
from app.core.skills import find_skills
from app.models import Application, Job, SavedSearch
from app.repositories.account import ProfileRepository
from app.repositories.applications import ApplicationRepository
from app.repositories.jobs import JobRepository, SavedSearchRepository
from app.schemas.jobs import (
    FeedJob,
    FeedJobDetail,
    FeedPage,
    JobDetail,
    JobPage,
    JobSearch,
    JobSourceOut,
    JobSuggestion,
    JobSummary,
    Match,
    SavedSearchIn,
    SavedSearchOut,
    SitemapEntry,
    SourceCredit,
)
from app.services.matching import MatchingService
from app.services.vectors import VectorService
from app.sources.clean import plain_text, seniority
from app.sources.registry import INFO, active_sources

FEED_CANDIDATES = 400
NEAREST = 200
MAX_SAVED_SEARCHES = 20
COUNT_NEW_UP_TO = 100
SITEMAP_JOBS = 5_000


@dataclass(frozen=True)
class JobReading:
    """One job as an agent reads it: plain text, and the score that code has already worked out."""

    title: str
    company: str
    location: str
    text: str
    skills: list[str]
    match: Match | None
    job_id: uuid.UUID | None
    application_id: uuid.UUID | None


def source_out(job: Job) -> JobSourceOut:
    info = INFO[job.source]
    return JobSourceOut(
        source=job.source,
        label=info.label,
        url=job.url or info.homepage,
        attribution=info.attribution,
        closed=job.closed_at is not None,
    )


def job_values(job: Job, company: str) -> dict[str, Any]:
    names = JobSummary.model_fields.keys() - {"company", "found_at", "sources"}
    return {**{name: getattr(job, name) for name in names}, "company": company, "found_at": job.created_at}


def typed_job(application: Application) -> Job:
    """The job of an application that no source lists, with the skills and level its own text names. Never stored."""
    return Job(
        title=application.title,
        location=application.location,
        remote=True if application.work_mode == "remote" else None,
        seniority=seniority(application.title),
        skills=find_skills(f"{application.title}\n{application.description or ''}"),
    )


class JobService:
    """Owns listings: public search, the signed-in feed, saved searches and who may see which source."""

    def __init__(self, db: AsyncSession, settings: Settings, embedder: Embedder) -> None:
        self.db, self.settings = db, settings
        self.repo, self.searches, self.profiles = JobRepository(db), SavedSearchRepository(db), ProfileRepository(db)
        self.matching, self.vectors = MatchingService(settings), VectorService(db, embedder)

    async def search(self, filters: JobSearch) -> JobPage:
        """Search every open listing for the page that needs no login.

        Rules: jobs that people typed in never appear; one job from several sources is one result; jobs with the
        searched words in the title come first, then the newest. Without results, it names the filters that hide
        some. Raises InvalidInputError for a damaged cursor.
        """
        now, query = datetime.now(UTC), filters.query()
        rows = await self.repo.page(
            query, now, signed_in=False, after=decode_rank_cursor(filters.cursor), limit=filters.limit + 1
        )
        more, rows = len(rows) > filters.limit, rows[: filters.limit]
        groups = await self._sources([job.dedupe_key for job, _, _ in rows], signed_in=False)
        items = [JobSummary(**job_values(job, name), sources=groups[job.dedupe_key]) for job, name, _ in rows]
        page = JobPage(items=items, next_cursor=None)
        if more:
            last, _, hit = rows[-1]
            page.next_cursor = encode_rank_cursor(hit, last.posted_at or last.created_at, last.id)
        if not filters.cursor:
            page.total = await self.repo.count(query, now, signed_in=False) if more else len(items)
            page.suggestions = [] if items else await self._suggest(query, now, signed_in=False)
        return page

    async def detail(self, job_id: uuid.UUID) -> JobDetail:
        """Return one public listing with every place it is listed. Raises NotFoundError for manual jobs."""
        job, values = await self._detail(job_id, signed_in=False)
        return JobDetail(**values, structured_data=not job.public_only)

    async def feed(self, user_id: uuid.UUID, filters: JobSearch) -> FeedPage:
        """List jobs for a signed-in person, best match first.

        Rules: sources that forbid signed-in use are left out; the score comes from code, over the 400 likeliest
        jobs that share a skill or role with the profile and the 200 closest in meaning. An empty profile gets the
        newest jobs. Raises InvalidInputError for a damaged cursor.
        """
        now, query = datetime.now(UTC), filters.query()
        wishes, vector = await self._wishes(user_id)
        rows = await self.repo.candidates(query, wishes, now, FEED_CANDIDATES)
        if vector:
            known = {job.id for job, _ in rows}
            near = await self.repo.nearest(query, self.vectors.embedder.name, vector, now, NEAREST)
            rows += [(job, name) for job, name in near if job.id not in known]
        alike = await self._alike(vector, [job.id for job, _ in rows])

        def place(row: tuple[Match | None, Job, str]) -> tuple[int, datetime, uuid.UUID]:
            match, job, _ = row
            return match.score if match else 0, job.posted_at or job.created_at, job.id

        scored = [(self.matching.score(wishes, job, alike.get(job.id)), job, name) for job, name in rows]
        scored.sort(key=place, reverse=True)
        total = len(scored)
        if after := decode_rank_cursor(filters.cursor):
            # A job may have closed since the last page, so continue after the place, not after the job.
            # Without a profile every score is 0, also when the last page still had scores.
            after = after if wishes.ready else (0, *after[1:])
            scored = [row for row in scored if place(row) < after]
        more, shown = len(scored) > filters.limit, scored[: filters.limit]
        keys = [job.dedupe_key for _, job, _ in shown]
        groups, tracked = await self._sources(keys, signed_in=True), await self.repo.tracked(user_id, keys)
        items = [
            FeedJob(
                **job_values(job, name),
                sources=groups[job.dedupe_key],
                match=match,
                application_id=tracked.get(job.dedupe_key),
            )
            for match, job, name in shown
        ]
        page = FeedPage(items=items, next_cursor=None, profile_ready=wishes.ready)
        if more:
            page.next_cursor = encode_rank_cursor(*place(shown[-1]))
        if not filters.cursor:
            page.total = total
            page.suggestions = [] if items else await self._suggest(query, now, signed_in=True)
        return page

    async def feed_detail(self, user_id: uuid.UUID, job_id: uuid.UUID) -> FeedJobDetail:
        """Return one listing with its score for this person.

        Raises NotFoundError for manual jobs and for sources that forbid signed-in use.
        """
        job, values = await self._detail(job_id, signed_in=True)
        tracked = await self.repo.tracked(user_id, [job.dedupe_key])
        wishes, vector = await self._wishes(user_id)
        alike = await self._alike(vector, [job.id])
        return FeedJobDetail(
            **values,
            structured_data=True,
            match=self.matching.score(wishes, job, alike.get(job.id)),
            application_id=tracked.get(job.dedupe_key),
        )

    async def reading(
        self, user_id: uuid.UUID, *, job_id: uuid.UUID | None = None, application_id: uuid.UUID | None = None
    ) -> JobReading:
        """Return a listing, or the job of one of the user's applications, for an agent to read.

        Rules: an application is read from its own copy of the description, which the person may have corrected;
        sources that forbid signed-in use are never read. Raises NotFoundError, and InvalidInputError when there is
        no description to read.
        """
        application = None
        if application_id is not None:
            application = await ApplicationRepository(self.db).get(user_id, application_id)
            if application is None:
                raise NotFoundError("That application was not found.")
            job_id = application.job_id
        listing = await self.repo.get(job_id, signed_in=True) if job_id else None
        if listing:
            job, listed_by, html = listing
        elif application:
            job, listed_by, html = typed_job(application), "", ""
        else:
            raise NotFoundError("That job was not found. It may have been removed by the company.")
        text = (application.description if application else None) or plain_text(html)
        if not text.strip():
            raise InvalidInputError("There is no job description to read. Paste it into the application first.")
        wishes, vector = await self._wishes(user_id)
        alike = await self._alike(vector, [job.id]) if listing else {}
        return JobReading(
            title=application.title if application else job.title,
            company=application.company if application else listed_by,
            location=(application.location if application else job.location) or "",
            text=text,
            skills=job.skills,
            match=self.matching.score(wishes, job, alike.get(job.id)),
            job_id=job.id if listing else None,
            application_id=application.id if application else None,
        )

    async def _detail(self, job_id: uuid.UUID, *, signed_in: bool) -> tuple[Job, dict[str, Any]]:
        found = await self.repo.get(job_id, signed_in=signed_in)
        if found is None:
            raise NotFoundError("That job was not found. It may have been removed by the company.")
        job, company, html = found
        groups = await self._sources([job.dedupe_key], signed_in=signed_in)
        values = {**job_values(job, company), "sources": groups[job.dedupe_key], "html": html}
        return job, {**values, "closed_at": job.closed_at}

    async def _wishes(self, user_id: uuid.UUID) -> tuple[Wishes, list[float] | None]:
        """What the person looks for, in words and as a vector."""
        profile = await self.profiles.get(user_id)
        if profile is None:
            raise NotFoundError("This account no longer exists.")
        wishes = self.matching.wishes(profile)
        return wishes, await self.vectors.of_profile(user_id, profile) if wishes.ready else None

    async def _alike(self, vector: list[float] | None, job_ids: list[uuid.UUID]) -> dict[uuid.UUID, float | None]:
        found = await self.vectors.similarities(vector, job_ids) if vector else {}
        return {job_id: self.matching.meaning(similarity) for job_id, similarity in found.items()}

    async def _sources(self, keys: list[str], *, signed_in: bool) -> dict[str, list[JobSourceOut]]:
        """Each group's listings: one per source, open ones first."""
        groups: dict[str, dict[str, JobSourceOut]] = defaultdict(dict)
        for job in await self.repo.sources(keys, signed_in=signed_in):
            groups[job.dedupe_key].setdefault(job.source, source_out(job))
        return defaultdict(list, {key: list(found.values()) for key, found in groups.items()})

    async def _suggest(self, query: JobQuery, now: datetime, *, signed_in: bool) -> list[JobSuggestion]:
        """Which single filter to remove, most useful first. Nothing when even that shows no job."""
        found = []
        for name in query.active():
            jobs = await self.repo.count(query.without(name), now, signed_in=signed_in)
            if jobs:
                found.append(JobSuggestion(filter=name, jobs=jobs))
        return sorted(found, key=lambda suggestion: suggestion.jobs, reverse=True)

    def credits(self) -> list[SourceCredit]:
        """List the sources, with what their terms ask us to show."""
        active = set(active_sources(self.settings))
        return [
            SourceCredit(
                name=info.name,
                label=info.label,
                homepage=info.homepage,
                attribution=info.attribution,
                public_only=info.public_only,
                active=info.name in active,
            )
            for info in INFO.values()
        ]

    async def sitemap(self) -> list[SitemapEntry]:
        """The newest open jobs whose source allows search engines to list them."""
        return [SitemapEntry(id=job_id, updated_at=at) for job_id, at in await self.repo.newest(SITEMAP_JOBS)]

    async def saved_searches(self, user_id: uuid.UUID) -> list[SavedSearchOut]:
        """List the user's searches, each with the number of jobs found since it was last opened."""
        now = datetime.now(UTC)
        found = []
        for search in await self.searches.all(user_id):
            shown = SavedSearchOut.model_validate(search)
            shown.new_jobs = await self.repo.count_new(shown.filters.query(), search.last_seen_at, now, COUNT_NEW_UP_TO)
            found.append(shown)
        return found

    async def save_search(self, user_id: uuid.UUID, data: SavedSearchIn) -> SavedSearchOut:
        """Keep a search. Alerts count from now on. Raises ConflictError at the limit of 20."""
        if len(await self.searches.all(user_id)) >= MAX_SAVED_SEARCHES:
            raise ConflictError(f"You can keep {MAX_SAVED_SEARCHES} searches. Delete one to save this one.")
        search = SavedSearch(user_id=user_id, name=data.name, filters=data.filters.model_dump(mode="json"))
        self.db.add(search)
        await self.db.flush()
        await self.db.refresh(search)
        await self.db.commit()
        return SavedSearchOut.model_validate(search)

    async def _search(self, user_id: uuid.UUID, search_id: uuid.UUID) -> SavedSearch:
        search = await self.searches.get(user_id, search_id)
        if search is None:
            raise NotFoundError("That saved search was not found.")
        return search

    async def update_search(self, user_id: uuid.UUID, search_id: uuid.UUID, data: SavedSearchIn) -> SavedSearchOut:
        """Rename a search or change its filters. Raises NotFoundError."""
        search = await self._search(user_id, search_id)
        search.name, search.filters = data.name, data.filters.model_dump(mode="json")
        await self.db.commit()
        return SavedSearchOut.model_validate(search)

    async def open_search(self, user_id: uuid.UUID, search_id: uuid.UUID) -> SavedSearchOut:
        """Mark the jobs of a search as seen, so its alert goes away. Raises NotFoundError."""
        search = await self._search(user_id, search_id)
        search.last_seen_at = datetime.now(UTC)
        await self.db.commit()
        return SavedSearchOut.model_validate(search)

    async def delete_search(self, user_id: uuid.UUID, search_id: uuid.UUID) -> None:
        """Delete a saved search. Raises NotFoundError."""
        await self.db.delete(await self._search(user_id, search_id))
        await self.db.commit()
