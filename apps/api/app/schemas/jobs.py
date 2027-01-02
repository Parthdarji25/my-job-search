import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from app.core.jobs import FilterName, JobQuery
from app.schemas.applications import ApplicationOut, Link, Money, SalaryPeriod, WorkMode
from app.schemas.common import RequestModel, ResponseModel

Seniority = Literal["intern", "junior", "senior", "lead", "manager", "director"]
# The same names as in app.sources.registry, which a test checks.
SourceName = Literal["greenhouse", "lever", "ashby", "arbeitnow", "adzuna", "remotive"]


class JobFilters(RequestModel):
    """What a person can filter on. The same filters work on the public page, the feed and saved searches."""

    q: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=120)
    remote: bool = False
    seniority: list[Seniority] = Field(default_factory=list, max_length=6)
    salary_min: Money | None = None
    salary_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    posted_days: int | None = Field(default=None, ge=1, le=90)
    source: list[SourceName] = Field(default_factory=list, max_length=10)

    @field_validator("q", "location", mode="after")
    @classmethod
    def empty_is_none(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def salary_has_currency(self) -> Self:
        if self.salary_min is not None and not self.salary_currency:
            raise ValueError("Choose the currency of the salary.")
        return self

    def query(self) -> JobQuery:
        return JobQuery(**self.model_dump(include=set(JobFilters.model_fields)))


class JobSearch(JobFilters):
    cursor: str | None = Field(default=None, max_length=300)
    limit: int = Field(default=20, ge=1, le=50)


class JobSourceOut(ResponseModel):
    """One place where the same job is listed."""

    source: str
    label: str
    url: str
    attribution: bool
    closed: bool = False


class JobSummary(ResponseModel):
    id: uuid.UUID
    title: str
    company: str
    location: str | None
    remote: bool | None
    seniority: str | None
    employment_type: str | None
    salary_min: Decimal | None
    salary_max: Decimal | None
    salary_currency: str | None
    salary_period: str | None
    skills: list[str]
    posted_at: datetime | None
    found_at: datetime
    sources: list[JobSourceOut] = Field(default_factory=list)


class JobSuggestion(ResponseModel):
    """A filter that hides results, and how many would show without it."""

    filter: FilterName
    jobs: int


class JobPage(ResponseModel):
    items: list[JobSummary]
    next_cursor: str | None
    # Counted for the first page only.
    total: int | None = None
    suggestions: list[JobSuggestion] = Field(default_factory=list)


class JobDetail(JobSummary):
    html: str
    closed_at: datetime | None
    # Some sources do not allow passing their jobs to other job sites, which page data for search engines would do.
    structured_data: bool


class MatchParts(ResponseModel):
    """Each part from 0 to 100, or empty when there was nothing to compare."""

    meaning: int | None = None
    skills: int | None = None
    fit: int | None = None


class Match(ResponseModel):
    score: int
    matched_skills: list[str]
    missing_skills: list[str]
    parts: MatchParts
    # How much of the score each part decides, in percent.
    shares: MatchParts
    # This many matching skills already count as a full fit.
    skills_for_full: int
    # The listing names no skill we know, so the score stops at 50.
    held_back: bool


class FeedJob(JobSummary):
    # None when the profile names no skills and no target roles.
    match: Match | None
    application_id: uuid.UUID | None = None


class FeedPage(ResponseModel):
    items: list[FeedJob]
    next_cursor: str | None
    total: int | None = None
    suggestions: list[JobSuggestion] = Field(default_factory=list)
    # False when the profile names no skills and no target roles, so there is nothing to score against.
    profile_ready: bool = True


class FeedJobDetail(JobDetail):
    match: Match | None
    application_id: uuid.UUID | None = None


class SaveJob(RequestModel):
    allow_duplicate: bool = False


class JobTracked(ResponseModel):
    application: ApplicationOut
    already_tracked: bool


class SourceCredit(ResponseModel):
    name: str
    label: str
    homepage: str
    attribution: bool
    public_only: bool
    active: bool


class SitemapEntry(ResponseModel):
    id: uuid.UUID
    updated_at: datetime


class SavedSearchIn(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    filters: JobFilters


class SavedSearchOut(ResponseModel):
    id: uuid.UUID
    name: str
    filters: JobFilters
    last_seen_at: datetime
    created_at: datetime
    # New matches since the search was last opened, counted up to 100.
    new_jobs: int = 0


class LinkIn(RequestModel):
    url: Link


class JobTextIn(RequestModel):
    text: str = Field(min_length=40, max_length=50_000)


class JobFields(ResponseModel):
    """What a job says, ready to check in the Add form. Nothing is saved."""

    url: str | None = None
    title: str | None = None
    company: str | None = None
    location: str | None = None
    work_mode: WorkMode | None = None
    employment_type: str | None = None
    salary_min: Decimal | None = None
    salary_max: Decimal | None = None
    salary_currency: str | None = None
    salary_period: SalaryPeriod | None = None
    source: str | None = None
    description: str | None = None


class LinkFields(JobFields):
    """`supported` is false for a link that we do not read. Then only the link comes back."""

    supported: bool
    url: str
