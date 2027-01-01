"""Ashby: each company's public job board."""

from collections.abc import AsyncIterator
from typing import Any

from app.core.skills import find_skills
from app.core.text import clean_url
from app.sources.base import JobIn, RawJob, Source, SourceInfo
from app.sources.clean import job_type, moment, plain_text, safe_html, says_remote, seniority
from app.sources.http import SourceError

API = "https://api.ashbyhq.com/posting-api/job-board"
PERIODS = {"1 YEAR": "year", "1 MONTH": "month", "1 DAY": "day", "1 HOUR": "hour"}


class Ashby(Source):
    info = SourceInfo(
        name="ashby", label="Ashby", homepage="https://www.ashbyhq.com", hosts=frozenset({"api.ashbyhq.com"})
    )

    def __init__(self, *args: Any, company: str = "", **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.company = company

    async def fetch(self) -> AsyncIterator[RawJob]:
        found = await self.client.json(f"{API}/{self.board}", {"includeCompensation": "true"})
        for job in found["jobs"]:
            # Unlisted jobs have a page, but the company chose not to show them in its list.
            if job.get("isListed", True):
                yield RawJob(self.own_id(job.get("id")), job)

    async def one(self, job_id: str) -> RawJob:
        """Ashby has no address for a single job, so the board is read."""
        async for raw in self.fetch():
            if raw.external_id == self.own_id(job_id):
                return raw
        raise SourceError("answered 404")

    def normalize(self, raw: RawJob) -> JobIn:
        job = raw.data
        others = [place["location"] for place in job.get("secondaryLocations") or [] if place.get("location")]
        places = [job["location"], *others] if job.get("location") else others
        workplace = {"Remote": True, "Hybrid": False, "OnSite": False}.get(job.get("workplaceType") or "")
        if workplace is None:
            workplace = job.get("isRemote") or says_remote(", ".join(places))
        body = safe_html(job.get("descriptionHtml") or "")
        text = plain_text(body)
        return JobIn(
            external_id=raw.external_id,
            company=self.company or self.board,
            title=job["title"],
            url=clean_url(job["jobUrl"]),
            location=", ".join(places)[:500] or None,
            remote=workplace,
            seniority=seniority(job["title"]),
            employment_type=job_type(job.get("employmentType")),
            posted_at=moment(job.get("publishedAt")),
            html=body,
            text=text,
            skills=find_skills(f"{job['title']}\n{text}"),
            **_salary(job.get("compensation") or {}),
        ).with_stated_pay()


def _salary(compensation: dict[str, Any]) -> dict[str, Any]:
    """Several tiers belong to several places or levels, so only a single one is clear."""
    tiers = compensation.get("compensationTiers") or []
    parts = tiers[0].get("components") or [] if len(tiers) == 1 else []
    pay = next((p for p in parts if p.get("compensationType") == "Salary"), None)
    if pay is None:
        return {}
    return {
        "salary_min": pay.get("minValue") or None,
        "salary_max": pay.get("maxValue") or None,
        "salary_currency": pay.get("currencyCode"),
        "salary_period": PERIODS.get(pay.get("interval") or ""),
    }
