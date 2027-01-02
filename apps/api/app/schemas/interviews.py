import uuid
from datetime import datetime
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, AwareDatetime, Field, model_validator

from app.schemas.common import RequestModel, ResponseModel

RoundType = Literal["hr", "technical", "coding", "system_design", "managerial", "other"]
RoundMode = Literal["video", "phone", "onsite", "take_home"]
RoundResult = Literal["pending", "passed", "failed", "cancelled"]
Difficulty = Literal["easy", "medium", "hard"]
Outcome = Literal["good", "okay", "poor"]


def known_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ValueError, OSError, KeyError) as error:
        raise ValueError("Choose a timezone from the list, such as Asia/Kolkata.") from error
    return value


Timezone = Annotated[str, Field(min_length=1, max_length=64), AfterValidator(known_timezone)]
QuestionText = Annotated[str, Field(min_length=1, max_length=2000)]


class InterviewFields(RequestModel):
    kind: RoundType = "other"
    mode: RoundMode | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    timezone: Timezone = "UTC"
    interviewer: str | None = Field(default=None, max_length=200)
    result: RoundResult = "pending"

    @model_validator(mode="after")
    def end_follows_start(self) -> Self:
        if self.ends_at and not self.starts_at and "starts_at" in self.model_fields_set:
            raise ValueError("Enter a start time before the end time.")
        if self.starts_at and self.ends_at and self.starts_at >= self.ends_at:
            raise ValueError("The end time must be after the start time.")
        return self


class QuestionUpdate(RequestModel):
    question: QuestionText = ""
    topic: str | None = Field(default=None, max_length=100)
    difficulty: Difficulty | None = None
    my_answer: str | None = Field(default=None, max_length=10_000)
    outcome: Outcome | None = None
    better_answer: str | None = Field(default=None, max_length=10_000)
    practice_again: bool = False


class QuestionsAdd(RequestModel):
    questions: list[QuestionText] = Field(min_length=1, max_length=200)


class QuestionsText(RequestModel):
    text: str = Field(max_length=100_000)


class QuestionsPreview(ResponseModel):
    questions: list[str]


class QuestionOut(ResponseModel):
    id: uuid.UUID
    interview_id: uuid.UUID
    question: str
    topic: str | None
    difficulty: str | None
    my_answer: str | None
    outcome: str | None
    better_answer: str | None
    practice_again: bool
    created_at: datetime


class InterviewOut(ResponseModel):
    id: uuid.UUID
    application_id: uuid.UUID
    kind: RoundType
    mode: str | None
    starts_at: datetime | None
    ends_at: datetime | None
    timezone: str
    interviewer: str | None
    result: RoundResult
    questions: list[QuestionOut] = Field(default_factory=list)


class InterviewPage(ResponseModel):
    items: list[InterviewOut]
    next_cursor: str | None


class Deleted(ResponseModel):
    """What a deleted round or application held, so that the person knows what Undo brings back."""

    questions_affected: int


class BankFilters(RequestModel):
    q: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=300)
    topic: str | None = Field(default=None, max_length=100)
    kind: RoundType | None = None
    outcome: Outcome | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=50, ge=1, le=100)


class BankQuestion(QuestionOut):
    application_id: uuid.UUID
    company: str
    title: str
    kind: RoundType


class BankPage(ResponseModel):
    items: list[BankQuestion]
    next_cursor: str | None


class PracticeAnswer(RequestModel):
    outcome: Outcome


class PracticeNext(ResponseModel):
    question: BankQuestion | None
    due_count: int
    next_due_at: datetime | None


class PracticeSaved(ResponseModel):
    due_at: datetime
