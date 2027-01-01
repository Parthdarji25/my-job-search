"""What a job search asks for, and what a person is looking for. Shared by services and repositories."""

from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import Literal, get_args

FilterName = Literal["q", "location", "remote", "seniority", "salary_min", "posted_days", "source"]


@dataclass(frozen=True)
class JobQuery:
    """The filters of one search. An empty one hides nothing."""

    q: str | None = None
    location: str | None = None
    remote: bool = False
    seniority: list[str] = field(default_factory=list)
    salary_min: Decimal | None = None
    salary_currency: str | None = None
    posted_days: int | None = None
    source: list[str] = field(default_factory=list)

    def active(self) -> list[FilterName]:
        return [name for name in get_args(FilterName) if getattr(self, name)]

    def without(self, name: FilterName) -> "JobQuery":
        return replace(self, **{name: getattr(JobQuery(), name)})


@dataclass(frozen=True)
class Wishes:
    """The parts of a profile that a job is compared with, prepared once for many jobs."""

    skills: dict[str, str]
    """Our spelling of each skill, by its lowercase form."""
    roles: list[set[str]]
    role_names: list[str]
    places: list[str]
    seniority: str | None
    remote_ok: bool

    @property
    def ready(self) -> bool:
        return bool(self.skills or self.roles)
