from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.interviews import RoundMode, RoundType

EmailKind = Literal["interview", "screening", "offer", "rejection", "received", "other", "unrelated"]


class EmailFacts(BaseModel):
    """What is left of a reading after code has checked it against the email. Times are in UTC."""

    kind: EmailKind
    proof: str | None = None
    company: str | None = None
    job_title: str | None = None
    day: date | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    timezone: str
    round: RoundType | None = None
    mode: RoundMode | None = None
    task: str | None = None
    task_due: datetime | None = None
    notices: list[str] = Field(default_factory=list)
    by_rules: bool = False
    # The AI named a meaning, but no sentence of the email that shows it.
    unproven: bool = False


class EmailReading(BaseModel):
    """What one email says. Null means that it does not say it."""

    kind: EmailKind
    proof: str | None = Field(description="the sentence that shows the kind, copied without changes")
    company: str | None = Field(description="the employer, as the email writes it")
    job_title: str | None = Field(description="the job, as the email writes it")
    day: str | None = Field(description="day of the interview or call, YYYY-MM-DD")
    time: str | None = Field(description="when it starts, HH:MM in 24 hours")
    minutes: int | None = Field(description="how long it takes")
    round: RoundType | None
    mode: RoundMode | None
    task: str | None = Field(description="what the person must do next, as a short instruction")
    task_day: str | None = Field(description="by when, YYYY-MM-DD")
