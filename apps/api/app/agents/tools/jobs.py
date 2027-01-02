"""Tools that read jobs. They call JobService, which hides restricted sources and other people's jobs."""

import uuid

from app.agents.context import RunContext
from app.agents.state import JobData
from app.schemas.jobs import FeedJob, JobSearch


async def get_job(ctx: RunContext, *, job_id: str | None = None, application_id: str | None = None) -> JobData:
    """One listing, or the job of one of the person's applications, with the score that code worked out."""
    async with ctx.services() as services:
        job = await services.jobs.reading(
            ctx.user_id,
            job_id=uuid.UUID(job_id) if job_id else None,
            application_id=uuid.UUID(application_id) if application_id else None,
        )
    return {
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "text": job.text,
        "skills": job.skills,
        "match": job.match.model_dump(mode="json") if job.match else None,
        "application_id": str(job.application_id) if job.application_id else None,
    }


async def search_jobs(ctx: RunContext, filters: JobSearch) -> tuple[list[FeedJob], int]:
    """Open jobs from the person's own feed, best match first, and how many there are."""
    async with ctx.services() as services:
        page = await services.jobs.feed(ctx.user_id, filters)
    return page.items, page.total or len(page.items)
