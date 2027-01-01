"""Greenhouse: each company's public job board."""

import html
from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any

from app.core.skills import find_skills
from app.core.text import clean_url
from app.sources.base import JobIn, RawJob, Source, SourceInfo
from app.sources.clean import moment, plain_text, safe_html, says_remote, seniority

API = "https://boards-api.greenhouse.io/v1/boards"


class Greenhouse(Source):
    info = SourceInfo(
        name="greenhouse",
        label="Greenhouse",
        homepage="https://www.greenhouse.com",
        hosts=frozenset({"boards-api.greenhouse.io"}),
    )

    def __init__(self, *args: Any, company: str = "", **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.company = company

    async def fetch(self) -> AsyncIterator[RawJob]:
        found = await self.client.json(f"{API}/{self.board}/jobs", {"content": "true", "pay_transparency": "true"})
        for job in found["jobs"]:
            yield RawJob(self.own_id(job.get("id")), job)

    async def one(self, job_id: str) -> RawJob:
        job = await self.client.json(f"{API}/{self.board}/jobs/{job_id}", {"pay_transparency": "true"})
        return RawJob(self.own_id(job.get("id")), job)

    def normalize(self, raw: RawJob) -> JobIn:
        job = raw.data
        location = (job.get("location") or {}).get("name") or None
        body = safe_html(html.unescape(job.get("content") or ""))
        text = plain_text(body)
        return JobIn(
            external_id=raw.external_id,
            company=self.company or job["company_name"],
            title=job["title"],
            url=clean_url(job["absolute_url"]),
            location=location,
            remote=says_remote(location),
            seniority=seniority(job["title"]),
            posted_at=moment(job.get("first_published")),
            html=body,
            text=text,
            skills=find_skills(f"{job['title']}\n{text}"),
            **_salary(job.get("pay_input_ranges") or []),
        ).with_stated_pay()


def _salary(ranges: list[dict[str, Any]]) -> dict[str, Any]:
    """Several ranges belong to several places, so only a single one is clear."""
    if len(ranges) != 1:
        return {}
    pay, title = ranges[0], (ranges[0].get("title") or "").lower()
    period = "hour" if "hour" in title else "year" if "annual" in title or "year" in title else None
    return {
        "salary_min": Decimal(pay["min_cents"]) / 100 if pay.get("min_cents") else None,
        "salary_max": Decimal(pay["max_cents"]) / 100 if pay.get("max_cents") else None,
        "salary_currency": pay.get("currency_type"),
        "salary_period": period,
    }
