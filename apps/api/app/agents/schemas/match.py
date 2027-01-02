from pydantic import BaseModel, Field


# region: shape
class Point(BaseModel):
    skill: str | None = Field(description="the skill this is about, copied from the facts; null for anything else")
    text: str = Field(description="one sentence, at most 25 words")


class MatchNotes(BaseModel):
    """Why a job fits or not. There is no field for a score, so a model cannot set one."""

    summary: str = Field(description="what decides this score, at most two sentences")
    strengths: list[Point] = Field(description="at most 4")
    gaps: list[Point] = Field(description="at most 4")
    advice: str | None = Field(description="the most useful next step, one sentence")
    not_enough: str | None = Field(description="what is missing, only when the job says too little to compare")


# endregion: shape
