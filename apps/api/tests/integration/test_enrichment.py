"""Filling in details that a public listing states but our rules did not find."""

from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.config import ai_config
from app.ai.providers.base import ProviderError
from app.ai.router import AIProvider
from app.models import Job
from app.services.extraction import ExtractionService
from tests.ai import Answers
from tests.conftest import SignIn
from tests.integration.conftest import NOW, Add

Sessions = async_sessionmaker[AsyncSession]
TEXT = (
    "We run warehouses and look for a person who keeps them running. You will plan shifts and talk to drivers. "
    "You know SAP EWM and Blue Yonder. This is a full-time role, and you can work from home. "
    "For this job we pay a salary that starts at 52 and ends at 61 thousand EUR, which is €52,000 and €61,000 a year. "
    "Write to our recruiter at anna.keller@warehouse.example or call +49 30 1234567."
)
NOTHING: dict[str, Any] = {
    "title": None, "company": None, "location": None, "work_mode": None, "employment_type": None, "seniority": None,
    "pay_sentence": None, "skills": [],
}  # fmt: skip


def service(db: AsyncSession, sessions: Sessions, **providers: Any) -> ExtractionService:
    return ExtractionService(db, AIProvider(ai_config(), providers, sessions))


async def test_only_what_the_text_states_is_filled_in(db: AsyncSession, sessionmaker: Sessions, add: Add) -> None:
    text = TEXT.replace("€52,000 and €61,000 a year", "€52,000 to €61,000 a year")
    job = await add("Warehouse Lead", text=text, location="Berlin")
    fake = Answers(
        JobFacts={
            **NOTHING,
            "work_mode": "remote",
            "employment_type": "Full-time",
            "seniority": "lead",
            "pay_sentence": "For this job we pay a salary that starts at 52 and ends at 61 thousand EUR, which is "
            "€52,000 to €61,000 a year.",
            "skills": ["SAP EWM", "Blue Yonder", "Kubernetes", "communication"],
        }
    )
    run = await service(db, sessionmaker, gemini=fake).enrich()
    assert (run.read, run.filled, run.waiting, run.stopped) == (1, 1, 0, "")
    await db.refresh(job)
    assert job.skills == ["SAP EWM", "Blue Yonder"], "the other two are not in the text"
    assert (job.salary_min, job.salary_max, job.salary_currency) == (Decimal(52000), Decimal(61000), "EUR")
    assert (job.employment_type, job.remote, job.seniority) == ("Full-time", True, None)
    # Gemini may see public text, and still gets no contact details.
    [(model, request)] = fake.asked
    assert model.startswith("gemini/")
    assert "Blue Yonder" in request.user and "anna.keller" not in request.user and "1234567" not in request.user


async def test_a_pay_sentence_that_is_not_in_the_text_is_ignored(
    db: AsyncSession, sessionmaker: Sessions, add: Add
) -> None:
    job = await add("Warehouse Lead", text=TEXT)
    fake = Answers(JobFacts={**NOTHING, "pay_sentence": "The salary is €90,000 to €95,000 a year."})
    run = await service(db, sessionmaker, gemini=fake).enrich()
    await db.refresh(job)
    assert (run.read, run.filled, job.salary_min) == (1, 0, None)


async def test_only_listings_that_need_it_and_may_be_used_are_read(
    db: AsyncSession, sessionmaker: Sessions, add: Add, sign_in: SignIn
) -> None:
    await add("Needs reading", text=TEXT)
    await add("Has skills and no pay words", text="We write Python. " * 20, skills=["Python"])
    await add("Has pay", text=TEXT, skills=["Python"], salary_min=1, salary_max=2, salary_currency="EUR")
    await add("Too short", text="Call us.")
    await add("Restricted", text=TEXT, public_only=True, source="adzuna")
    await add("Closed", text=TEXT, closed_at=NOW)
    client = await sign_in()
    await client.post("/api/applications", json={"title": "Private", "company": "Acme", "description": TEXT})
    fake = Answers(JobFacts=NOTHING)
    extraction = service(db, sessionmaker, gemini=fake)
    assert (await extraction.enrich()).read == 1
    assert "Needs reading" in fake.questions("JobFacts")[0]
    assert (await extraction.enrich()).read == 0, "a text is read once"
    await db.execute(update(Job).where(Job.title == "Needs reading").values(content_hash="new"))
    assert (await extraction.enrich()).read == 1, "a changed text is read again"


async def test_a_run_stops_when_no_model_answers_and_goes_on_later(
    db: AsyncSession, sessionmaker: Sessions, add: Add
) -> None:
    await add("One", text=TEXT)
    await add("Two", text=TEXT + " Two.")
    down = service(db, sessionmaker, gemini=Answers(JobFacts=ProviderError("refused")))
    run = await down.enrich()
    assert (run.read, run.waiting) == (0, 2) and run.stopped
    assert (await service(db, sessionmaker, gemini=Answers(JobFacts=NOTHING)).enrich()).read == 2


async def test_an_unusable_answer_is_not_asked_for_again(db: AsyncSession, sessionmaker: Sessions, add: Add) -> None:
    await add("One", text=TEXT)
    extraction = service(db, sessionmaker, gemini=Answers(JobFacts="no json"))
    run = await extraction.enrich()
    assert (run.read, run.filled, run.waiting) == (1, 0, 0)


async def test_the_backup_gets_public_text_when_gemini_is_down(
    db: AsyncSession, sessionmaker: Sessions, add: Add
) -> None:
    await add("One", text=TEXT)
    backup = Answers(JobFacts={**NOTHING, "skills": ["SAP EWM"]})
    both = service(db, sessionmaker, gemini=Answers(JobFacts=ProviderError("refused")), groq=backup)
    assert (await both.enrich()).filled == 1
    assert backup.asked[0][0] == "groq/openai/gpt-oss-20b"


@pytest.mark.parametrize("most", [1, 2])
async def test_a_run_reads_at_most_this_many(db: AsyncSession, sessionmaker: Sessions, add: Add, most: int) -> None:
    for number in range(3):
        await add(f"Job {number}", text=f"{TEXT} {number}")
    run = await service(db, sessionmaker, gemini=Answers(JobFacts=NOTHING)).enrich(most)
    assert (run.read, run.waiting) == (most, 3 - most)
