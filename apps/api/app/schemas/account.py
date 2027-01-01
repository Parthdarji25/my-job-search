import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import EmailStr, Field

from app.schemas.common import RequestModel, ResponseModel
from app.schemas.interviews import Timezone

Words = Annotated[str, Field(min_length=1, max_length=120)]
Seniority = Literal["intern", "junior", "mid", "senior", "lead", "manager", "director"]


class ProfileUpdate(RequestModel):
    timezone: Timezone = "UTC"
    headline: str = Field(default="", max_length=200)
    target_roles: list[Words] = Field(default_factory=list, max_length=20)
    target_locations: list[Words] = Field(default_factory=list, max_length=20)
    skills: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=list, max_length=100)
    seniority: Seniority | None = None
    remote_ok: bool = True
    setup_done: bool = False


class ProfileOut(ResponseModel):
    timezone: str
    headline: str
    target_roles: list[str]
    target_locations: list[str]
    skills: list[str]
    seniority: str | None
    remote_ok: bool
    setup_done_at: datetime | None


class CalendarStatus(ResponseModel):
    enabled: bool


class CalendarLink(ResponseModel):
    url: str


class AccountDelete(RequestModel):
    confirm_email: EmailStr


class HomeItem(ResponseModel):
    kind: Literal["task", "follow_up", "interview", "add_questions", "stale"]
    id: uuid.UUID
    application_id: uuid.UUID | None
    title: str
    company: str | None
    at: datetime | None
    overdue: bool = False


class Checklist(ResponseModel):
    target_role: bool
    first_application: bool
    resume: bool


class Home(ResponseModel):
    due: list[HomeItem]
    interviews: list[HomeItem]
    add_questions: list[HomeItem]
    stale: list[HomeItem]
    counts: dict[str, int]
    checklist: Checklist
    setup_done: bool


ImportField = Literal["title", "company", "url", "location", "stage", "applied_at", "applied_via", "source", "notes"]


class ImportText(RequestModel):
    text: str = Field(min_length=1, max_length=3_000_000)
    mapping: dict[ImportField, int] | None = None
    day_first: bool = True


class ImportRowError(ResponseModel):
    row: int
    message: str


class ImportRow(ResponseModel):
    row: int
    title: str
    company: str
    stage: str
    applied_at: date | None
    duplicate: bool


class ImportPreview(ResponseModel):
    headers: list[str]
    mapping: dict[str, int]
    total_rows: int
    valid_rows: int
    duplicates: int
    sample: list[ImportRow]
    errors: list[ImportRowError]


class ImportDone(ResponseModel):
    imported: int
    skipped_duplicates: int
    errors: list[ImportRowError]
