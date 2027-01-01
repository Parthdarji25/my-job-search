"""Lever: each company's public postings."""

from collections.abc import AsyncIterator
from typing import Any

from app.core.skills import find_skills
from app.core.text import clean_url
from app.sources.base import JobIn, RawJob, Source, SourceInfo
from app.sources.clean import job_type, moment, plain_text, safe_html, seniority

API = "https://api.lever.co/v0/postings"
PERIODS = {
    "per-year-salary": "year",
    "per-month-salary": "month",
    "per-day-wage": "day",
    "per-hour-wage": "hour",
}


class Lever(Source):
    info = SourceInfo(name="lever", label="Lever", homepage="https://www.lever.co", hosts=frozenset({"api.lever.co"}))

    def __init__(self, *args: Any, company: str = "", **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.company = company

    async def fetch(self) -> AsyncIterator[RawJob]:
        for job in await self.client.json(f"{API}/{self.board}", {"mode": "json"}):
            yield RawJob(self.own_id(job.get("id")), job)

    async def one(self, job_id: str) -> RawJob:
        job = await self.client.json(f"{API}/{self.board}/{job_id}", {"mode": "json"})
        return RawJob(self.own_id(job.get("id")), job)

    def normalize(self, raw: RawJob) -> JobIn:
        job = raw.data
        facts = job.get("categories") or {}
        places = facts.get("allLocations") or ([facts["location"]] if facts.get("location") else [])
        sections = [job.get("description") or ""]
        sections += [f"<h3>{s['text']}</h3><ul>{s['content']}</ul>" for s in job.get("lists") or []]
        sections += [job.get("salaryDescription") or "", job.get("additional") or ""]
        body = safe_html("".join(sections))
        text = plain_text(body)
        pay = job.get("salaryRange") or {}
        return JobIn(
            external_id=raw.external_id,
            company=self.company or self.board,
            title=job["text"],
            url=clean_url(job["hostedUrl"]),
            location=", ".join(places) or None,
            remote={"remote": True, "onsite": False, "on-site": False, "hybrid": False}.get(
                job.get("workplaceType") or ""
            ),
            seniority=seniority(job["text"]),
            employment_type=job_type(facts.get("commitment")),
            salary_min=pay.get("min") or None,
            salary_max=pay.get("max") or None,
            salary_currency=pay.get("currency"),
            salary_period=PERIODS.get(pay.get("interval") or ""),
            posted_at=moment(job.get("createdAt")),
            html=body,
            text=text,
            skills=find_skills(f"{job['text']}\n{text}"),
        ).with_stated_pay()
