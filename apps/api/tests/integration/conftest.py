"""Helpers that several integration tests share."""

import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.text import digest, normalize, normalize_company
from app.models import Company, Job, JobDescription

NOW = datetime.now(UTC)
Add = Callable[..., Awaitable[Job]]


@pytest.fixture
def add(db: AsyncSession) -> Callable[..., Awaitable[Job]]:
    """Store one listing, as ingestion would."""

    async def store(title: str = "Backend Engineer", company: str = "Acme", text: str = "", **values: Any) -> Job:
        key = normalize_company(company)
        owner = await db.scalar(select(Company).where(Company.normalized_name == key))
        if owner is None:
            owner = Company(name=company, normalized_name=key)
            db.add(owner)
            await db.flush()
        base = {
            "source": "greenhouse",
            "external_id": uuid.uuid4().hex,
            "url": f"https://jobs.example.com/{uuid.uuid4().hex}",
            "posted_at": NOW - timedelta(days=1),
            "content_hash": "x",
            "dedupe_key": digest(key, normalize(title), normalize(values.get("location") or "")),
            "search_text": f"{company} {values.get('location') or ''} {text}",
        }
        job = Job(title=title, company_id=owner.id, **{**base, **values})
        db.add(job)
        await db.flush()
        db.add(JobDescription(job_id=job.id, html=f"<p>{text}</p>", text=text))
        await db.commit()
        return job

    return store
