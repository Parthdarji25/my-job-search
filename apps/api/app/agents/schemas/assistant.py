from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.applications import Stage

AssistantAction = Literal[
    "applications", "one_application", "find_jobs", "explain_match", "tailor", "prepare", "read_email", "help"
]


class Route(BaseModel):
    """What a person wants. The model chooses an action and names filters; code decides what is read."""

    action: AssistantAction
    company: str | None = Field(description="the company they name")
    job_title: str | None = Field(description="the job title they name")
    stages: list[Stage] = Field(description="stages they ask about, or an empty list")
    applied_within_days: int | None = Field(description="only applications sent in the last N days")
    no_reply_days: int | None = Field(description="only applications without news for N days")
    words: str | None = Field(description="for find_jobs: role or skill to search for")
    location: str | None = Field(description="for find_jobs: the place")
    remote: bool = Field(description="for find_jobs: only remote jobs")


class TrackerAnswer(BaseModel):
    text: str = Field(description="the answer, at most four short sentences")
    rows: list[int] = Field(description="numbers of the rows it is about, the most important first")
