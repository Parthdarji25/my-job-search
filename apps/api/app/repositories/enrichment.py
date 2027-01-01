"""Queries for filling in details that a public listing states but our rules did not find."""

import uuid
from typing import Any

from sqlalchemy import ColumnElement, and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Company, Job, JobDescription
from app.repositories.jobs import listed_at, visible

SHORTEST = 200
PAY_HINT = r"(salary|compensation|pay range|ctc|lpa|gehalt).{0,160}([$€£₹]|usd|eur|gbp|inr)"


class EnrichmentRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def _worth_reading() -> list[ColumnElement[bool]]:
        """Open listings that nobody read yet, without any skill we know, or with pay that the rules left unclear."""
        no_pay = and_(Job.salary_min.is_(None), Job.salary_max.is_(None))
        return [
            visible(Job, signed_in=True),
            Job.closed_at.is_(None),
            Job.enriched_hash.is_distinct_from(Job.content_hash),
            func.length(JobDescription.text) >= SHORTEST,
            or_(func.cardinality(Job.skills) == 0, and_(no_pay, JobDescription.text.op("~*")(PAY_HINT))),
        ]

    async def waiting_jobs(self, limit: int) -> list[tuple[Job, str, str]]:
        """The newest of them, with company name and text."""
        query = (
            select(Job, Company.name, JobDescription.text)
            .join(Company, Company.id == Job.company_id)
            .join(JobDescription, JobDescription.job_id == Job.id)
            .where(*self._worth_reading())
            .order_by(listed_at(Job).desc(), Job.id.desc())
            .limit(limit)
        )
        return [(job, company, text) for job, company, text in await self.db.execute(query)]

    async def waiting(self) -> int:
        query = select(func.count()).select_from(Job).join(JobDescription, JobDescription.job_id == Job.id)
        return await self.db.scalar(query.where(*self._worth_reading())) or 0

    async def save(self, job_id: uuid.UUID, content_hash: str, values: dict[str, Any]) -> None:
        """Store what was found and remember that this text was read, unless the listing changed in the meantime."""
        kept = {} if values else {"updated_at": Job.updated_at}
        await self.db.execute(
            update(Job)
            .where(Job.id == job_id, Job.content_hash == content_hash)
            .values(**values, **kept, enriched_hash=content_hash)
            .execution_options(synchronize_session=False)
        )
