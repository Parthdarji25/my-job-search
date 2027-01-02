import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Self

from pydantic import AfterValidator, AwareDatetime, Field, model_validator

from app.core.text import clean_url
from app.schemas.common import Currency, RequestModel, ResponseModel
from app.schemas.details import ContactIn

Stage = Literal["saved", "applied", "screening", "interview", "offer", "accepted", "rejected", "withdrawn"]
WorkMode = Literal["remote", "hybrid", "onsite"]
SalaryPeriod = Literal["year", "month", "day", "hour"]
SortKey = Literal[
    "updated_at",
    "applied_at",
    "stage_changed_at",
    "company",
    "title",
    "stage",
    "source",
    "position",
    "applied_via",
    "location",
    "next_step",
    "rounds",
    "questions",
]
Link = Annotated[str, Field(max_length=2000), AfterValidator(clean_url)]
Money = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]


class ApplicationFields(RequestModel):
    url: Link | None = None
    location: str | None = Field(default=None, max_length=500)
    work_mode: WorkMode | None = None
    employment_type: str | None = Field(default=None, max_length=40)
    salary_min: Money | None = None
    salary_max: Money | None = None
    salary_currency: Currency | None = None
    salary_period: SalaryPeriod | None = None
    source: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=50_000)
    applied_at: date | None = None
    applied_via: str | None = Field(default=None, max_length=100)
    next_follow_up_at: AwareDatetime | None = None
    resume_version_id: uuid.UUID | None = None
    cover_letter: str | None = Field(default=None, max_length=20_000)


# region: create
class ApplicationCreate(ApplicationFields):
    title: str = Field(min_length=1, max_length=500)
    company: str = Field(min_length=1, max_length=300)
    stage: Stage = "saved"
    note: str | None = Field(default=None, max_length=20_000)
    contact: ContactIn | None = None
    allow_duplicate: bool = False


# endregion: create


class ApplicationUpdate(ApplicationFields):
    version: int = Field(ge=1)
    title: str = Field(default="", min_length=1, max_length=500)
    company: str = Field(default="", min_length=1, max_length=300)


class StageChange(RequestModel):
    version: int = Field(ge=1)
    stage: Stage
    applied_at: date | None = None
    position: float | None = None


class VersionOnly(RequestModel):
    version: int = Field(ge=1)


class ApplicationFilters(RequestModel):
    stage: list[Stage] = Field(default_factory=list)
    q: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=300)
    source: str | None = Field(default=None, max_length=100)
    applied_only: bool = False
    applied_from: date | None = None
    applied_to: date | None = None
    no_reply_days: int | None = Field(default=None, ge=1, le=365)
    sort: SortKey = "updated_at"
    descending: bool = True
    cursor: str | None = Field(default=None, max_length=1000)
    limit: int = Field(default=50, ge=1, le=100)

    @model_validator(mode="after")
    def dates_in_order(self) -> Self:
        if self.applied_from and self.applied_to and self.applied_from > self.applied_to:
            raise ValueError("The start date must be before the end date.")
        return self


class ApplicationSummary(ResponseModel):
    id: uuid.UUID
    title: str
    company: str
    location: str | None
    work_mode: str | None
    url: str | None
    source: str | None
    stage: Stage
    position: float
    applied_at: date | None
    applied_via: str | None
    next_follow_up_at: datetime | None
    stage_changed_at: datetime
    updated_at: datetime
    version: int
    listing_closed: bool = False
    interview_count: int = 0
    question_count: int = 0
    next_step: str | None = None
    next_step_at: datetime | None = None


class ApplicationOut(ResponseModel):
    id: uuid.UUID
    title: str
    company: str
    url: str | None
    location: str | None
    work_mode: str | None
    employment_type: str | None
    salary_min: Decimal | None
    salary_max: Decimal | None
    salary_currency: str | None
    salary_period: str | None
    source: str | None
    description: str | None
    stage: Stage
    position: float
    applied_at: date | None
    applied_via: str | None
    next_follow_up_at: datetime | None
    resume_version_id: uuid.UUID | None
    cover_letter: str | None
    stage_changed_at: datetime
    created_at: datetime
    updated_at: datetime
    version: int
    listing_closed: bool = False
    # Things worth knowing about what was just saved. Nothing was refused.
    notices: list[str] = Field(default_factory=list)


class ApplicationSaved(ResponseModel):
    application: ApplicationOut


class ApplicationPage(ResponseModel):
    items: list[ApplicationSummary]
    next_cursor: str | None


class EventOut(ResponseModel):
    id: uuid.UUID
    kind: str
    from_stage: str | None
    to_stage: str | None
    actor: str
    data: dict[str, Any]
    created_at: datetime


class EventPage(ResponseModel):
    items: list[EventOut]
    next_cursor: str | None
