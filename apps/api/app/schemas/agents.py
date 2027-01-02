"""What the AI routes take and give. Results and proposals are unions by `kind`, so a screen knows every shape."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from app.schemas.applications import Stage
from app.schemas.common import RequestModel, ResponseModel
from app.schemas.interviews import InterviewFields, RoundMode, RoundType

Agent = Literal["match", "tailor", "email", "interview", "assistant"]
RunStatus = Literal["queued", "running", "waiting", "succeeded", "failed", "cancelled"]
ProposalStatus = Literal["pending", "applied", "rejected", "expired"]
ResumePart = Literal["resume", "letter"]
LONGEST_TEXT = 10_000
BOTH_PARTS: list[ResumePart] = ["resume", "letter"]


# What a run can be asked for.


class MatchIn(RequestModel):
    """Explain the score of one job, which code has already worked out."""

    agent: Literal["match"]
    job_id: uuid.UUID | None = None
    application_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def one_target(self) -> Self:
        if (self.job_id is None) == (self.application_id is None):
            raise ValueError("Choose one job or one application.")
        return self


class TailorIn(RequestModel):
    """Suggest resume changes and a cover letter for one application."""

    agent: Literal["tailor"]
    application_id: uuid.UUID
    resume_id: uuid.UUID | None = None
    parts: list[ResumePart] = Field(default=BOTH_PARTS, min_length=1, max_length=2)


class EmailIn(RequestModel):
    """Read a pasted email and suggest what to change in the tracker."""

    agent: Literal["email"]
    text: str = Field(min_length=20, max_length=LONGEST_TEXT)
    application_id: uuid.UUID | None = None


class InterviewIn(RequestModel):
    """Prepare for an interview, or help with one recorded question."""

    agent: Literal["interview"]
    action: Literal["pack", "answer", "topic", "follow_ups"]
    application_id: uuid.UUID | None = None
    question_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def one_target(self) -> Self:
        if self.action == "pack" and (self.application_id is None or self.question_id):
            raise ValueError("Choose an application to prepare for.")
        if self.action != "pack" and (self.question_id is None or self.application_id):
            raise ValueError("Choose a question.")
        return self


class ChatTurn(RequestModel):
    role: Literal["person", "assistant"]
    text: str = Field(min_length=1, max_length=2_000)


class AssistantIn(RequestModel):
    """Ask something about the own tracker. The browser sends the last turns, because no chat is stored."""

    agent: Literal["assistant"]
    text: str = Field(min_length=1, max_length=LONGEST_TEXT)
    history: list[ChatTurn] = Field(default_factory=list, max_length=6)


RunIn = Annotated[MatchIn | TailorIn | EmailIn | InterviewIn | AssistantIn, Field(discriminator="agent")]


# What a finished run shows.


class Removed(ResponseModel):
    """A sentence that was left out, and what in it the resume does not say."""

    text: str
    reasons: list[str]


class MatchPoint(ResponseModel):
    skill: str | None
    text: str


class MatchResult(ResponseModel):
    kind: Literal["match"] = "match"
    title: str
    company: str
    score: int
    summary: str
    strengths: list[MatchPoint]
    gaps: list[MatchPoint]
    advice: str | None
    left_out: int = 0
    notices: list[str] = Field(default_factory=list)


class OutlinePart(ResponseModel):
    """One part of an answer, with the resume lines that prove it. `to_confirm` is as in SuggestedLine."""

    part: Literal["situation", "task", "action", "result"]
    text: str
    proof: list[str]
    to_confirm: list[str] = Field(default_factory=list)


class PackItem(ResponseModel):
    """`asked` is true only for a question from the person's own records. Code decides that, not the model."""

    asked: bool
    question: str
    why: str
    outline: list[OutlinePart] = Field(default_factory=list)


class PackResult(ResponseModel):
    kind: Literal["pack"] = "pack"
    title: str
    company: str
    items: list[PackItem]
    notices: list[str] = Field(default_factory=list)


class FollowUpsResult(ResponseModel):
    kind: Literal["follow_ups"] = "follow_ups"
    question: str
    questions: list[str]


class ApplicationRef(ResponseModel):
    """Enough of an application to show it, link to it and change it."""

    id: uuid.UUID
    title: str
    company: str
    stage: Stage
    version: int
    applied_at: date | None = None


class JobRef(ResponseModel):
    id: uuid.UUID
    title: str
    company: str
    location: str | None
    score: int | None


class AssistantResult(ResponseModel):
    """An answer with the records it is about. `by_rules` is true when no AI could be asked."""

    kind: Literal["assistant"] = "assistant"
    text: str
    applications: list[ApplicationRef] = Field(default_factory=list)
    jobs: list[JobRef] = Field(default_factory=list)
    by_rules: bool = False


class MessageResult(ResponseModel):
    """A run that suggests nothing, and why. `removed` lists what was left out because nothing proves it."""

    kind: Literal["message"] = "message"
    text: str
    removed: list[Removed] = Field(default_factory=list)
    by_rules: bool = False


class DecidedResult(ResponseModel):
    """The person decided about the proposal of this run."""

    kind: Literal["decided"] = "decided"
    status: ProposalStatus


RunResult = Annotated[
    MatchResult | PackResult | FollowUpsResult | AssistantResult | MessageResult | DecidedResult,
    Field(discriminator="kind"),
]


# What a run can suggest. Nothing of it is saved before the person approves.


class SuggestedRound(ResponseModel):
    kind: RoundType
    mode: RoundMode | None
    starts_at: datetime | None
    ends_at: datetime | None
    timezone: str


class SuggestedTask(ResponseModel):
    title: str
    due_at: datetime | None


class TrackerChange(ResponseModel):
    """What an email means for the tracker. `matches` holds more than one entry when the person has to choose."""

    kind: Literal["update_application"] = "update_application"
    meaning: str
    proof: str | None
    matches: list[ApplicationRef]
    stage: Stage | None
    interview: SuggestedRound | None
    task: SuggestedTask | None
    notices: list[str] = Field(default_factory=list)
    by_rules: bool = False


class SuggestedLine(ResponseModel):
    """A new wording. `to_confirm` names words that nothing in the resume proves, so the person is asked about them."""

    line_id: str
    section: str
    before: str
    after: str
    why: str
    proof: list[str]
    to_confirm: list[str] = Field(default_factory=list)


class Sentence(ResponseModel):
    """A sentence of a letter or an answer, with the resume lines that prove it. `to_confirm` is as in SuggestedLine."""

    text: str
    proof: list[str]
    to_confirm: list[str] = Field(default_factory=list)


class TailoredResume(ResponseModel):
    kind: Literal["tailored_resume"] = "tailored_resume"
    resume_id: uuid.UUID
    resume_name: str
    name: str
    changes: list[SuggestedLine]
    letter: str | None
    sentences: list[Sentence] = Field(default_factory=list)
    removed: list[Removed] = Field(default_factory=list)
    notices: list[str] = Field(default_factory=list)


class BetterAnswer(ResponseModel):
    kind: Literal["better_answer"] = "better_answer"
    question_id: uuid.UUID
    question: str
    my_answer: str | None
    text: str
    sentences: list[Sentence] = Field(default_factory=list)
    removed: list[Removed] = Field(default_factory=list)


class QuestionTopic(ResponseModel):
    kind: Literal["question_topic"] = "question_topic"
    question_id: uuid.UUID
    question: str
    topic: str
    by_rules: bool = False


Suggestion = Annotated[TrackerChange | TailoredResume | BetterAnswer | QuestionTopic, Field(discriminator="kind")]


class ProposalOut(ResponseModel):
    id: uuid.UUID
    run_id: uuid.UUID
    status: ProposalStatus
    suggestion: Suggestion
    # The application as it is now. Its version must come back with the approval.
    application: ApplicationRef | None
    # The person changed the application after the AI read it.
    changed_since: bool = False
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None


class ProposalPage(ResponseModel):
    items: list[ProposalOut]
    next_cursor: str | None


# What the person approves, which may differ from what was suggested.


class TaskIn(RequestModel):
    title: str = Field(min_length=1, max_length=300)
    due_at: AwareDatetime | None = None


class ApproveTrackerChange(RequestModel):
    kind: Literal["update_application"]
    application_id: uuid.UUID
    version: int = Field(ge=1)
    stage: Stage | None = None
    applied_at: date | None = None
    interview: InterviewFields | None = None
    task: TaskIn | None = None

    @model_validator(mode="after")
    def changes_something(self) -> Self:
        if not (self.stage or self.interview or self.task):
            raise ValueError("Choose at least one change, or reject the suggestion.")
        return self


class ApprovedLine(RequestModel):
    """A line as the person accepted it. An empty text removes the line."""

    line_id: str = Field(pattern=r"^L\d{1,5}$")
    text: str = Field(max_length=1_000)


class ApproveTailored(RequestModel):
    kind: Literal["tailored_resume"]
    version: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=120)
    changes: list[ApprovedLine] = Field(default_factory=list, max_length=60)
    letter: str | None = Field(default=None, min_length=1, max_length=20_000)

    @model_validator(mode="after")
    def changes_something(self) -> Self:
        if not (self.changes or self.letter):
            raise ValueError("Accept at least one change or the letter, or reject the suggestion.")
        return self


class ApproveAnswer(RequestModel):
    kind: Literal["better_answer"]
    text: str = Field(min_length=1, max_length=10_000)


class ApproveTopic(RequestModel):
    kind: Literal["question_topic"]
    topic: str = Field(min_length=1, max_length=100)


Approval = Annotated[ApproveTrackerChange | ApproveTailored | ApproveAnswer | ApproveTopic, Field(discriminator="kind")]


# Runs.


class RunError(ResponseModel):
    code: str
    message: str
    again_at: datetime | None = None


class RunOut(ResponseModel):
    id: uuid.UUID
    agent: Agent
    action: str
    status: RunStatus
    # What it is doing now, in words.
    progress: str | None
    steps: int
    application_id: uuid.UUID | None
    job_id: uuid.UUID | None
    question_id: uuid.UUID | None
    # A weaker model answered, because the better ones were not available.
    used_backup: bool
    result: RunResult | None = None
    proposal: ProposalOut | None = None
    error: RunError | None = None
    created_at: datetime
    updated_at: datetime


class RunPage(ResponseModel):
    items: list[RunOut]
    next_cursor: str | None


class RunFilters(RequestModel):
    agent: Agent | None = None
    application_id: uuid.UUID | None = None
    job_id: uuid.UUID | None = None
    question_id: uuid.UUID | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=20, ge=1, le=50)


class ProposalFilters(RequestModel):
    status: ProposalStatus | None = None
    application_id: uuid.UUID | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=20, ge=1, le=50)


class AIUsageOut(ResponseModel):
    """What is left of the free AI amount today. `ready` is false when no AI is set up on this server."""

    ready: bool
    used: int
    limit: int
    resets_at: datetime
    # Set when the AI services themselves are used up or paused.
    again_at: datetime | None = None
