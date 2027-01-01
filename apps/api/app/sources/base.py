"""The one shape every job source is turned into."""

import uuid
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.pay import pay_in_text
from app.core.places import one_name
from app.core.text import digest, normalize, normalize_company
from app.sources.http import SourceClient

NAMESPACE = uuid.UUID("6b1f0c0e-6a5c-4b52-9d6e-0f5f5a6f2a11")


@dataclass(frozen=True)
class RawJob:
    """One listing exactly as the source sent it."""

    external_id: str
    data: dict[str, Any]


class JobIn(BaseModel):
    """One listing in our own shape. Anything the source does not state stays empty."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    external_id: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=300)
    title: str = Field(min_length=1, max_length=500)
    url: str = Field(min_length=1, max_length=2_000)
    location: str | None = Field(default=None, max_length=500)
    remote: bool | None = None
    seniority: str | None = None
    employment_type: str | None = Field(default=None, max_length=40)
    salary_min: Decimal | None = Field(default=None, gt=0, lt=10**11)
    salary_max: Decimal | None = Field(default=None, gt=0, lt=10**11)
    salary_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    salary_period: Literal["year", "month", "day", "hour"] | None = None
    posted_at: datetime | None = None
    html: str = ""
    text: str = ""
    skills: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def drop_unclear_salary(self) -> "JobIn":
        """An amount without a currency, or a range the wrong way round, is not a stated salary."""
        low, high = self.salary_min, self.salary_max
        if (low is None and high is None) or not self.salary_currency or (low and high and low > high):
            self.salary_min = self.salary_max = self.salary_currency = self.salary_period = None
        return self

    def with_stated_pay(self) -> "JobIn":
        """Fill a missing salary from the text, when it states one clear range."""
        if self.salary_min is None and self.salary_max is None and (pay := pay_in_text(self.text, self.location or "")):
            self.salary_min, self.salary_max = pay.low, pay.high
            self.salary_currency, self.salary_period = pay.currency, pay.period
        return self

    @property
    def company_key(self) -> str:
        return normalize_company(self.company)

    @property
    def dedupe_key(self) -> str:
        """The same for one job found through several sources."""
        return digest(self.company_key, normalize(self.title), normalize(one_name(self.location or "")))

    @property
    def content_hash(self) -> str:
        return digest(self.model_dump_json(), self.dedupe_key)


@dataclass(frozen=True)
class SourceInfo:
    """The rules of one source, from its terms in docs/job-sources.md."""

    name: str
    label: str
    homepage: str
    hosts: frozenset[str]
    min_interval: timedelta = timedelta(hours=1)
    enabled: bool = True
    requires_key: bool = False
    public_only: bool = False
    """Shown only on the page that needs no login: never in signed-in lists, AI input or statistics."""
    attribution: bool = False
    """The listing must name the source and link back to it."""


# region: source
class Source(ABC):
    """Reads one board, or one whole feed, of a job source."""

    info: ClassVar[SourceInfo]

    def __init__(self, client: SourceClient, board: str = "") -> None:
        self.client, self.board = client, board
        # Set by sources that return only their newest jobs: older ones are then not "missing".
        self.covers_from: datetime | None = None

    @abstractmethod
    def fetch(self) -> AsyncIterator[RawJob]:
        """Yield every open listing. Raises SourceError when the source cannot be read."""

    @abstractmethod
    def normalize(self, raw: RawJob) -> JobIn:
        """Turn one listing into our shape. Raises ValueError, KeyError or TypeError when a required part is missing."""

    # endregion: source

    def own_id(self, value: object) -> str:
        """An ID that stays unique when two boards number their jobs the same way."""
        if value is None or value == "":
            raise ValueError("The listing has no ID")
        return f"{self.board}:{value}" if self.board else str(value)


@dataclass
class Collected:
    """What one adapter returned in one run."""

    jobs: list[JobIn] = field(default_factory=list)
    seen: set[str] = field(default_factory=set)
    invalid: int = 0
