import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.schemas.common import RequestModel, ResponseModel

SectionKind = Literal["summary", "experience", "projects", "education", "skills", "certificates", "other"]
LineKind = Literal["entry", "bullet", "text"]
MAX_LINES = 300


class ResumeLine(RequestModel):
    """One line with an ID that never changes, so an AI claim can point to the line that proves it."""

    id: str | None = Field(default=None, pattern=r"^L\d{1,5}$")
    kind: LineKind = "text"
    text: str = Field(min_length=1, max_length=1_000)


class ResumeSection(RequestModel):
    kind: SectionKind
    title: str = Field(min_length=1, max_length=100)
    lines: list[ResumeLine] = Field(default_factory=list, max_length=MAX_LINES)


class ResumeContact(RequestModel):
    """Kept apart from the rest, because it is never sent to an AI provider."""

    name: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=50)
    location: str = Field(default="", max_length=200)
    links: list[Annotated[str, Field(max_length=300)]] = Field(default_factory=list, max_length=10)


class ResumeData(RequestModel):
    contact: ResumeContact = Field(default_factory=ResumeContact)
    sections: list[ResumeSection] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def check_lines(self) -> Self:
        ids = [line.id for section in self.sections for line in section.lines]
        if len(ids) > MAX_LINES:
            raise ValueError(f"A resume can have up to {MAX_LINES} lines.")
        given = [line_id for line_id in ids if line_id]
        if len(set(given)) != len(given):
            raise ValueError("Two lines have the same ID.")
        return self


class ResumeIn(RequestModel):
    """What the person confirmed. Lines without an ID are new and get one."""

    name: str = Field(min_length=1, max_length=120)
    data: ResumeData


class ResumeFile(ResponseModel):
    filename: str
    content_type: str


class ResumeSummary(ResponseModel):
    id: uuid.UUID
    name: str
    origin: Literal["upload", "typed", "tailored"]
    based_on_id: uuid.UUID | None
    confirmed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    file: ResumeFile | None = None
    applications: int = 0


class ResumeOut(ResumeSummary):
    data: ResumeData
    # Skills the resume names that the profile does not list yet. The person decides which to add.
    new_skills: list[str] = Field(default_factory=list)
