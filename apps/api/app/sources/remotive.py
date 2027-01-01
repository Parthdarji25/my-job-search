"""Remotive: remote jobs. Shown only on the page that needs no login, with a link back."""

from collections.abc import AsyncIterator
from datetime import timedelta

from app.core.skills import find_skills
from app.core.text import clean_url
from app.sources.base import JobIn, RawJob, Source, SourceInfo
from app.sources.clean import job_type, moment, plain_text, safe_html, seniority

API = "https://remotive.com/api/remote-jobs"


class Remotive(Source):
    info = SourceInfo(
        name="remotive",
        label="Remotive",
        homepage="https://remotive.com",
        hosts=frozenset({"remotive.com"}),
        # Its terms allow at most 4 requests a day.
        min_interval=timedelta(hours=5, minutes=45),
        public_only=True,
        attribution=True,
    )

    async def fetch(self) -> AsyncIterator[RawJob]:
        found = await self.client.json(API)
        for job in found["jobs"]:
            yield RawJob(self.own_id(job.get("id")), job)

    def normalize(self, raw: RawJob) -> JobIn:
        job = raw.data
        body = safe_html(job.get("description") or "")
        text = plain_text(body)
        return JobIn(
            external_id=raw.external_id,
            company=job["company_name"],
            title=job["title"],
            url=clean_url(job["url"]),
            location=job.get("candidate_required_location") or None,
            remote=True,
            seniority=seniority(job["title"]),
            employment_type=job_type(job.get("job_type")),
            # The salary is free text such as "$75k - $95k", which does not say which dollar. It stays empty.
            posted_at=moment(job.get("publication_date")),
            html=body,
            text=text,
            skills=find_skills(f"{job['title']}\n{text}"),
        )
