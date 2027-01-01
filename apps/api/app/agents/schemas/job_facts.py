from typing import Literal

from pydantic import BaseModel, Field


class JobFacts(BaseModel):
    """What a job text states. Null means that the text does not say it."""

    title: str | None = Field(description="job title, in the words of the text")
    company: str | None = Field(description="the employer, in the words of the text")
    location: str | None = Field(description="city, region or country of the job")
    work_mode: Literal["remote", "hybrid", "onsite"] | None
    employment_type: Literal["Full-time", "Part-time", "Contract", "Internship"] | None
    seniority: Literal["intern", "junior", "senior", "lead", "manager", "director"] | None
    pay_sentence: str | None = Field(description="the exact sentence that states the pay, copied without changes")
    skills: list[str] = Field(description="named tools, languages, products and methods, at most 15, no soft skills")
