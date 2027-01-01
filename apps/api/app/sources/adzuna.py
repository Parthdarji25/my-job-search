"""Adzuna: the official search API. Shown only on the page that needs no login, with its label on each ad."""

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

from app.core.skills import find_skills
from app.sources.base import JobIn, RawJob, Source, SourceInfo
from app.sources.clean import job_type, moment, plain_text, seniority

API = "https://api.adzuna.com/v1/api/jobs"
CURRENCIES = {"in": "INR", "gb": "GBP", "us": "USD", "au": "AUD", "ca": "CAD", "de": "EUR", "fr": "EUR", "nl": "EUR"}
MAX_PAGES = 5
PER_PAGE = 50


class Adzuna(Source):
    """`board` holds the country, India by default."""

    info = SourceInfo(
        name="adzuna",
        label="Adzuna",
        homepage="https://www.adzuna.in",
        hosts=frozenset({"api.adzuna.com"}),
        min_interval=timedelta(hours=5, minutes=45),
        requires_key=True,
        public_only=True,
        attribution=True,
    )

    def __init__(self, *args: Any, app_id: str = "", app_key: str = "", **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.keys = {"app_id": app_id, "app_key": app_key}

    async def fetch(self) -> AsyncIterator[RawJob]:
        oldest = None
        for page in range(1, MAX_PAGES + 1):
            query = {**self.keys, "category": "it-jobs", "sort_by": "date", "results_per_page": PER_PAGE}
            found = await self.client.json(f"{API}/{self.board}/search/{page}", query)
            rows = found["results"]
            for job in rows:
                oldest = moment(job.get("created")) or oldest
                yield RawJob(self.own_id(job.get("id")), job)
            if len(rows) < PER_PAGE:
                return
        self.covers_from = oldest

    def normalize(self, raw: RawJob) -> JobIn:
        job = raw.data
        # Only the snippet is licensed, and it is plain text. Its link counts visits for Adzuna, so it stays unchanged.
        text = plain_text(job.get("description") or "")
        link = job["redirect_url"]
        if not link.startswith("https://"):
            raise ValueError("The link is not a secure web address")
        stated = str(job.get("salary_is_predicted", "0")) == "0"
        return JobIn(
            external_id=raw.external_id,
            company=(job.get("company") or {})["display_name"],
            title=plain_text(job["title"]),
            url=link,
            location=(job.get("location") or {}).get("display_name") or None,
            seniority=seniority(job["title"]),
            employment_type=job_type(job.get("contract_time") or job.get("contract_type")),
            # Adzuna also estimates salaries. An estimate is not what the employer stated.
            salary_min=job.get("salary_min") or None if stated else None,
            salary_max=job.get("salary_max") or None if stated else None,
            salary_currency=CURRENCIES.get(self.board),
            salary_period="year",
            posted_at=moment(job.get("created")),
            text=text,
            skills=find_skills(f"{job['title']}\n{text}"),
        )
