"""The numbers of the Insights page. Only counts and days: the screen chooses the words."""

import uuid
from typing import Literal

from app.schemas.common import ResponseModel

PathStage = Literal["saved", "applied", "screening", "interview", "offer", "accepted"]


class Results(ResponseModel):
    """How a group of applications did. Each number counts applications that got at least this far."""

    applied: int = 0
    answered: int = 0
    interviews: int = 0
    offers: int = 0


class StageReached(ResponseModel):
    stage: PathStage
    count: int


class StageTime(ResponseModel):
    """How long a stage takes, in the middle case.

    `median_days` comes from the `measured` applications that left the stage and have both dates. `waiting` counts
    those still in it, and `waiting_median_days` says how long they have been there.
    """

    stage: PathStage
    measured: int
    median_days: float | None
    waiting: int
    waiting_median_days: float | None


class SourceResults(Results):
    """`name` is empty when no source was written down. `combined` counts the sources put together in one last row."""

    name: str | None
    combined: int = 0


class ResumeResults(Results):
    """`tailored` rows hold every version that was made for one job from this resume."""

    id: uuid.UUID | None
    name: str | None
    tailored: bool = False
    combined: int = 0


class TopicResults(ResponseModel):
    """How the questions of one topic went, by the latest try: practice, or else the interview itself."""

    topic: str
    asked: int
    good: int
    okay: int
    poor: int


class Insights(ResponseModel):
    """`total.applied` is the sum of `total.answered`, `unanswered` and `withdrawn_early`."""

    tracked: int
    total: Results
    unanswered: int
    withdrawn_early: int
    funnel: list[StageReached]
    times: list[StageTime]
    sources: list[SourceResults]
    resumes: list[ResumeResults]
    questions: int
    without_topic: int
    most_asked: list[TopicResults]
    weakest: list[TopicResults]
