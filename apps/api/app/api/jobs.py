import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response

from app.api.deps import CurrentUser, DbDep, SettingsDep, person_limit, rate_limit
from app.schemas.applications import ApplicationOut
from app.schemas.jobs import (
    FeedJobDetail,
    FeedPage,
    JobDetail,
    JobFields,
    JobPage,
    JobSearch,
    JobTextIn,
    JobTracked,
    LinkFields,
    LinkIn,
    SavedSearchIn,
    SavedSearchOut,
    SaveJob,
    SitemapEntry,
    SourceCredit,
)
from app.services.applications import ApplicationService
from app.services.extraction import ExtractionService
from app.services.job_links import JobLinkService
from app.services.jobs import JobService

router = APIRouter(tags=["jobs"])


def job_service(request: Request, db: DbDep, settings: SettingsDep) -> JobService:
    return JobService(db, settings, request.app.state.embedder)


def link_service(request: Request) -> JobLinkService:
    return JobLinkService(request.app.state.http)


Jobs = Annotated[JobService, Depends(job_service)]
Filters = Annotated[JobSearch, Query()]


@router.get("/jobs", dependencies=[rate_limit("job-search", limit=120, seconds=60)])
async def search_jobs(filters: Filters, service: Jobs) -> JobPage:
    return await service.search(filters)


@router.get("/jobs/sources")
async def job_sources(service: Jobs) -> list[SourceCredit]:
    return service.credits()


@router.get("/jobs/sitemap", dependencies=[rate_limit("job-sitemap", limit=10, seconds=60)])
async def job_sitemap(service: Jobs) -> list[SitemapEntry]:
    return await service.sitemap()


@router.get("/jobs/{job_id}")
async def get_job(job_id: uuid.UUID, service: Jobs) -> JobDetail:
    return await service.detail(job_id)


@router.post("/jobs/{job_id}/save")
async def save_job(job_id: uuid.UUID, body: SaveJob, user: CurrentUser, db: DbDep) -> JobTracked:
    saved, already = await ApplicationService(db).save_listing(user.id, job_id, allow_duplicate=body.allow_duplicate)
    return JobTracked(application=ApplicationOut.model_validate(saved), already_tracked=already)


@router.post("/job-links", dependencies=[person_limit("job-link", limit=20, seconds=60)])
async def read_job_link(
    body: LinkIn, user: CurrentUser, service: Annotated[JobLinkService, Depends(link_service)]
) -> LinkFields:
    return await service.read(body.url)


@router.post("/job-text", dependencies=[person_limit("ai", limit=10, seconds=60)])
async def read_job_text(body: JobTextIn, request: Request, user: CurrentUser, db: DbDep) -> JobFields:
    """Read a pasted job text with AI, to fill the Add form. It saves nothing."""
    return await ExtractionService(db, request.app.state.ai).read_pasted(user.id, body.text)


@router.get("/feed")
async def feed(filters: Filters, user: CurrentUser, service: Jobs) -> FeedPage:
    return await service.feed(user.id, filters)


@router.get("/feed/{job_id}")
async def feed_job(job_id: uuid.UUID, user: CurrentUser, service: Jobs) -> FeedJobDetail:
    return await service.feed_detail(user.id, job_id)


@router.get("/saved-searches")
async def list_saved_searches(user: CurrentUser, service: Jobs) -> list[SavedSearchOut]:
    return await service.saved_searches(user.id)


@router.post("/saved-searches", status_code=201)
async def create_saved_search(body: SavedSearchIn, user: CurrentUser, service: Jobs) -> SavedSearchOut:
    return await service.save_search(user.id, body)


@router.put("/saved-searches/{search_id}")
async def update_saved_search(
    search_id: uuid.UUID, body: SavedSearchIn, user: CurrentUser, service: Jobs
) -> SavedSearchOut:
    return await service.update_search(user.id, search_id, body)


@router.post("/saved-searches/{search_id}/seen")
async def open_saved_search(search_id: uuid.UUID, user: CurrentUser, service: Jobs) -> SavedSearchOut:
    return await service.open_search(user.id, search_id)


@router.delete("/saved-searches/{search_id}", status_code=204)
async def delete_saved_search(search_id: uuid.UUID, user: CurrentUser, service: Jobs) -> Response:
    await service.delete_search(user.id, search_id)
    return Response(status_code=204)
