"""Filling the Add form from a job text that a person pasted."""

from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import ProviderError
from app.models import AIUserUsage, Application
from tests.ai import Answers
from tests.conftest import SignIn
from tests.integration.conftest import UseAI
from tests.integration.test_runs import user_id

URL = "/api/job-text"
TEXT = """Platform Engineer at Copper Finch Labs
Berlin, Germany. Hybrid, full-time.
You will run our services on Kubernetes and write Python.
The salary is €60,000 to €75,000 a year.
Questions? Write to Anna Keller, anna.keller@copperfinch.example, +49 30 1234567.
Privacy: https://copperfinch.example/privacy
Apply: https://jobs.lever.co/copperfinch/5ac21346-8e0c-4494-8e7a-3eb92ff77902
"""
FACTS: dict[str, Any] = {
    "title": "Platform Engineer",
    "company": "Copper Finch Labs",
    "location": "Berlin, Germany",
    "work_mode": "hybrid",
    "employment_type": "Full-time",
    "seniority": None,
    "pay_sentence": "The salary is €60,000 to €75,000 a year.",
    "skills": ["Kubernetes", "Python"],
}


async def used(client: httpx.AsyncClient) -> int:
    runs: int = (await client.get("/api/agents/usage")).json()["used"]
    return runs


async def test_a_pasted_text_fills_the_form_and_saves_nothing(sign_in: SignIn, use_ai: UseAI, db: AsyncSession) -> None:
    groq, gemini = Answers(JobFacts=FACTS), Answers(JobFacts=FACTS)
    use_ai(groq=groq, gemini=gemini)
    client = await sign_in()
    response = await client.post(URL, json={"text": TEXT})
    assert response.status_code == 200, response.text
    assert response.json() == {
        "url": "https://jobs.lever.co/copperfinch/5ac21346-8e0c-4494-8e7a-3eb92ff77902",
        "title": "Platform Engineer",
        "company": "Copper Finch Labs",
        "location": "Berlin, Germany",
        "work_mode": "hybrid",
        "employment_type": "Full-time",
        "salary_min": "60000",
        "salary_max": "75000",
        "salary_currency": "EUR",
        "salary_period": "year",
        "source": None,
        "description": TEXT.strip(),
    }
    assert await db.scalar(select(func.count()).select_from(Application)) == 0 and await used(client) == 1
    [question] = groq.questions("JobFacts")
    assert "anna.keller@" not in question and "1234567" not in question, "no model needs the recruiter's details"
    assert gemini.asked == [], "a pasted text is personal, so it never goes to Gemini"


async def test_what_the_text_does_not_state_stays_empty(sign_in: SignIn, use_ai: UseAI) -> None:
    guess = {**FACTS, "title": "Senior Cloud Architect", "work_mode": "remote", "pay_sentence": "We pay €90,000."}
    use_ai(groq=Answers(JobFacts=guess))
    found = (await (await sign_in()).post(URL, json={"text": TEXT})).json()
    assert (found["title"], found["work_mode"], found["salary_min"]) == (None, None, None)
    assert found["company"] == "Copper Finch Labs"


async def test_the_backup_reads_it_when_the_first_provider_is_down(sign_in: SignIn, use_ai: UseAI) -> None:
    backup = Answers(JobFacts=FACTS)
    use_ai(groq=Answers(JobFacts=ProviderError("busy")), cloudflare=backup)
    found = (await (await sign_in()).post(URL, json={"text": TEXT})).json()
    assert found["title"] == "Platform Engineer" and len(backup.asked) == 1


@pytest.mark.parametrize("keys", [False, True], ids=["no-keys", "down"])
async def test_without_an_answer_the_person_types_and_loses_nothing(sign_in: SignIn, use_ai: UseAI, keys: bool) -> None:
    if keys:
        use_ai(groq=Answers(JobFacts=ProviderError("busy")))
    client = await sign_in()
    response = await client.post(URL, json={"text": TEXT})
    assert (response.status_code, response.json()["error"]["code"]) == (503, "ai_unavailable")
    assert await used(client) == 0


async def test_it_counts_for_the_daily_allowance(sign_in: SignIn, use_ai: UseAI, db: AsyncSession) -> None:
    use_ai(groq=Answers(JobFacts=FACTS))
    client = await sign_in()
    db.add(AIUserUsage(user_id=await user_id(db, client), day=datetime.now(UTC).date(), runs=15))
    await db.commit()
    response = await client.post(URL, json={"text": TEXT})
    assert (response.status_code, response.json()["error"]["code"]) == (429, "ai_allowance")


async def test_bad_input_and_missing_sign_in_are_refused(client: httpx.AsyncClient, sign_in: SignIn) -> None:
    assert (await client.post(URL, json={"text": TEXT})).status_code == 401
    short = await (await sign_in()).post(URL, json={"text": "A job"})
    assert short.status_code == 422 and list(short.json()["error"]["fields"]) == ["text"]
