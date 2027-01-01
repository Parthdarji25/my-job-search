"""Arbeitnow: a feed of jobs in Europe and remote, newest first."""

from collections.abc import AsyncIterator

from app.core.skills import find_skills
from app.core.text import clean_url
from app.sources.base import JobIn, RawJob, Source, SourceInfo
from app.sources.clean import job_type, moment, plain_text, safe_html, seniority

API = "https://www.arbeitnow.com/api/job-board-api"
MAX_PAGES = 5


class Arbeitnow(Source):
    info = SourceInfo(
        name="arbeitnow",
        label="Arbeitnow",
        homepage="https://www.arbeitnow.com",
        hosts=frozenset({"www.arbeitnow.com"}),
        attribution=True,
    )

    async def fetch(self) -> AsyncIterator[RawJob]:
        oldest = None
        for page in range(1, MAX_PAGES + 1):
            found = await self.client.json(API, {"page": page})
            for job in found["data"]:
                oldest = moment(job.get("created_at")) or oldest
                yield RawJob(self.own_id(job.get("slug")), job)
            if not (found.get("links") or {}).get("next"):
                return
        self.covers_from = oldest

    def normalize(self, raw: RawJob) -> JobIn:
        job = raw.data
        body = safe_html(job.get("description") or "")
        text = plain_text(body)
        kinds = job.get("job_types") or []
        return JobIn(
            external_id=raw.external_id,
            company=job["company_name"],
            title=job["title"],
            url=clean_url(job["url"]),
            location=job.get("location") or None,
            remote=job.get("remote"),
            seniority=seniority(job["title"]),
            employment_type=job_type(kinds[0]) if len(kinds) == 1 else None,
            posted_at=moment(job.get("created_at")),
            html=body,
            text=text,
            skills=find_skills(f"{job['title']}\n{text}"),
        ).with_stated_pay()
