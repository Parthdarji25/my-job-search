"""Helpers that several integration tests share."""

import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.config import ai_config
from app.ai.providers.base import TextProvider
from app.ai.router import AIProvider
from app.core.config import Settings
from app.core.text import digest, normalize, normalize_company
from app.models import Company, Job, JobDescription
from tests.conftest import make_runner

NOW = datetime.now(UTC)
Add = Callable[..., Awaitable[Job]]
UseAI = Callable[..., None]
RunAgent = Callable[..., Awaitable[dict[str, Any]]]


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


RESUME_SECTIONS: list[dict[str, Any]] = [
    {"kind": "summary", "title": "Summary", "lines": [{"text": "Backend developer with 6 years of Python."}]},
    {
        "kind": "experience",
        "title": "Work experience",
        "lines": [
            {"kind": "entry", "text": "Senior Developer, Copper Finch Labs, Jan 2022 - Present"},
            {"kind": "bullet", "text": "Built a billing service in Python and FastAPI for 2 million requests a day."},
            {"kind": "bullet", "text": "Cut the cost of hosting by 30% with Docker."},
            {"kind": "entry", "text": "Developer, Juniper Kettle, Jul 2019 - Dec 2021"},
            {"kind": "bullet", "text": "Moved 14 reports from spreadsheets to PostgreSQL. Call nila@example.com"},
        ],
    },
    {"kind": "skills", "title": "Skills", "lines": [{"text": "Python, FastAPI, PostgreSQL, Redis, Docker"}]},
]
RESUME_CONTACT = {
    "name": "Nila Marrow", "email": "nila@example.com", "phone": "+91 98765 43210", "location": "Pune, India",
    "links": ["linkedin.com/in/nila-marrow"],
}  # fmt: skip


async def add_resume(client: httpx.AsyncClient, sections: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """A confirmed resume of a made-up person. The lines get the IDs L1, L2 and so on."""
    data = {"contact": RESUME_CONTACT, "sections": RESUME_SECTIONS if sections is None else sections}
    response = await client.post("/api/resumes", json={"name": "Main resume", "data": data})
    assert response.status_code == 201, response.text
    made: dict[str, Any] = response.json()
    return made


@pytest.fixture
def use_ai(app: FastAPI, settings: Settings, sessionmaker: async_sessionmaker[AsyncSession]) -> UseAI:
    """Let the app ask stand-ins, such as `use_ai(groq=Answers(...), cloudflare=Answers(...))`."""

    async def no_wait(_: float) -> None:
        return None

    def use(**providers: TextProvider) -> None:
        app.state.ai = AIProvider(ai_config(), providers, sessionmaker, sleep=no_wait)
        app.state.runner = make_runner(app, settings)

    return use


@pytest.fixture
def run_agent(app: FastAPI) -> RunAgent:
    """Start a run through the API, wait until it ended or waits for the person, and return what the browser gets."""

    async def start(client: httpx.AsyncClient, agent: str, **body: Any) -> dict[str, Any]:
        response = await client.post("/api/agents/runs", json={"agent": agent, **body})
        assert response.status_code == 202, response.text
        await app.state.runner.idle()
        shown: dict[str, Any] = (await client.get(f"/api/agents/runs/{response.json()['id']}")).json()
        return shown

    return start
