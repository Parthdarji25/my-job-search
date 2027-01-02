"""What each graph remembers between its steps.

It is stored in Postgres after every step, so it holds plain JSON only. Contact details of a resume never get here,
because the tools leave them out. Everything is deleted when the run ends.
"""

from typing import Any, Required, TypedDict

from app.schemas.resumes import SectionKind


class JobData(TypedDict):
    title: str
    company: str
    location: str
    text: str
    skills: list[str]
    match: dict[str, Any] | None
    application_id: str | None


class ProfileData(TypedDict):
    headline: str
    roles: list[str]
    skills: list[str]
    places: list[str]
    level: str | None
    remote_ok: bool


class LineData(TypedDict):
    id: str
    section: SectionKind
    kind: str
    text: str


class ResumeLines(TypedDict):
    id: str
    name: str
    lines: list[LineData]


class AskedQuestion(TypedDict):
    id: str
    question: str
    topic: str | None
    outcome: str | None
    company: str
    round: str


class RunState(TypedDict, total=False):
    """Shared by every graph, so the assistant can hand a request on to any of them."""

    request: Required[dict[str, Any]]
    steps: int
    result: dict[str, Any]


class MatchState(RunState, total=False):
    job: JobData
    profile: ProfileData
    notes: dict[str, Any]


class TailorState(RunState, total=False):
    job: JobData
    resume: ResumeLines
    edits: list[dict[str, Any]]
    sentences: list[list[dict[str, Any]]]
    removed: list[dict[str, Any]]
    notices: list[str]


class EmailState(RunState, total=False):
    reading: dict[str, Any]
    suggestion: dict[str, Any]


class InterviewState(RunState, total=False):
    job: JobData | None
    resume: ResumeLines | None
    asked: list[AskedQuestion]
    question: dict[str, Any]
    draft: dict[str, Any]
    suggestion: dict[str, Any]


class FoundRow(TypedDict):
    """One thing the assistant found: in words for the model, and as a link for the person."""

    text: str
    application: dict[str, Any] | None
    job: dict[str, Any] | None


class AssistantState(RunState, total=False):
    route: dict[str, Any]
    by_rules: bool
    totals: str
    rows: list[FoundRow]
