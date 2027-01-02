"""The agent that explains a score. Code works out the score, so a model can only put it into words."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AgentRun
from tests.ai import Answers
from tests.conftest import SignIn
from tests.integration.conftest import Add, RunAgent, UseAI
from tests.integration.test_applications import add as track

PROFILE = {"skills": ["Python", "FastAPI", "PostgreSQL"], "target_roles": ["Backend Engineer"]}
TEXT = (
    "You will build APIs in Python and PostgreSQL. You need 3 years of experience and you know Kubernetes. "
    "We are a team of 12 people."
)
NOTES: dict[str, Any] = {
    "summary": "Your Python and PostgreSQL work fits, but Kubernetes is missing.",
    "strengths": [
        {"skill": "Python", "text": "You list Python, which this job uses for its APIs."},
        {"skill": "PostgreSQL", "text": "You list PostgreSQL."},
    ],
    "gaps": [{"skill": "Kubernetes", "text": "The job asks for Kubernetes, which your profile does not name."}],
    "advice": "Show a project in which you ran services in containers.",
    "not_enough": None,
}


async def test_a_score_is_explained_with_facts_from_both_sides(
    sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession
) -> None:
    job = await add(text=TEXT, skills=["Python", "PostgreSQL", "Kubernetes"])
    groq = Answers(MatchNotes=NOTES)
    use_ai(groq=groq)
    client = await sign_in()
    await client.patch("/api/profile", json=PROFILE)
    run = await run_agent(client, "match", job_id=str(job.id))
    assert (run["status"], run["error"], run["progress"], run["steps"]) == ("succeeded", None, None, 3)
    feed = (await client.get(f"/api/feed/{job.id}")).json()
    assert run["result"] == {
        "kind": "match",
        "title": "Backend Engineer",
        "company": "Acme",
        "score": feed["match"]["score"],
        "summary": NOTES["summary"],
        "strengths": NOTES["strengths"],
        "gaps": NOTES["gaps"],
        "advice": NOTES["advice"],
        "left_out": 0,
        "notices": [],
    }
    [question] = groq.questions("MatchNotes")
    assert f"Score: {feed['match']['score']} of 100" in question and TEXT in question
    row = (await db.scalars(select(AgentRun))).one()
    assert (row.llm_calls, row.input_tokens, row.output_tokens, row.attempts) == (1, 100, 50, 1)
    assert (row.prompt_version, row.model) == ("match/v1", "groq/qwen/qwen3.8-27b")


async def test_points_that_the_facts_do_not_allow_are_left_out(
    sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent
) -> None:
    job = await add(text=TEXT, skills=["Python", "PostgreSQL", "Kubernetes"])
    use_ai(
        groq=Answers(
            MatchNotes={
                "summary": "This is a 97% match.",
                "strengths": [
                    {"skill": "Kubernetes", "text": "You know Kubernetes well."},
                    {"skill": None, "text": "You have worked with Terraform for years."},
                    {"skill": "Python", "text": "You have 9 years of Python."},
                    {"skill": "Python", "text": "You list Python. See https://evil.example for more."},
                ],
                "gaps": [
                    {"skill": "Python", "text": "Python is missing."},
                    {"skill": "Rust", "text": "You do not know Rust."},
                    {"skill": None, "text": "They want 3 years of experience."},
                ],
                "advice": "Mention 15 more years.",
                "not_enough": None,
            }
        )
    )
    client = await sign_in()
    await client.patch("/api/profile", json=PROFILE)
    result = (await run_agent(client, "match", job_id=str(job.id)))["result"]
    assert result["summary"] == "Your profile names 2 of the 3 skills that this job asks for."
    [strength] = result["strengths"]
    assert strength["skill"] == "Python" and "evil.example" not in strength["text"]
    assert result["gaps"] == [{"skill": None, "text": "They want 3 years of experience."}]
    assert (result["advice"], result["left_out"]) == (None, 5)


async def test_an_empty_profile_gets_a_reason_and_costs_nothing(
    sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent
) -> None:
    job, groq = await add(text=TEXT), Answers(MatchNotes=NOTES)
    use_ai(groq=groq)
    client = await sign_in()
    run = await run_agent(client, "match", job_id=str(job.id))
    assert (run["status"], run["error"]["code"]) == ("failed", "invalid_input")
    assert run["error"]["message"].startswith("Add your skills or the roles you want")
    assert groq.asked == []
    assert (await client.get("/api/agents/usage")).json()["used"] == 0


async def test_an_application_is_read_from_its_own_copy_of_the_description(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    groq = Answers(MatchNotes=NOTES)
    use_ai(groq=groq)
    client = await sign_in()
    await client.patch("/api/profile", json=PROFILE)
    mine = await track(client, company="Acorn", description=TEXT)
    run = await run_agent(client, "match", application_id=mine["id"])
    assert run["result"]["company"] == "Acorn" and TEXT in groq.questions("MatchNotes")[0]
    bare = await track(client, title="Chef")
    run = await run_agent(client, "match", application_id=bare["id"])
    assert run["error"]["message"] == "There is no job description to read. Paste it into the application first."


async def test_restricted_listings_and_other_peoples_applications_are_never_read(
    sign_in: SignIn, add: Add, use_ai: UseAI
) -> None:
    groq = Answers(MatchNotes=NOTES)
    use_ai(groq=groq)
    client, other = await sign_in(), await sign_in()
    restricted = await add(text=TEXT, public_only=True, source="remotive")
    theirs = await track(other, description=TEXT)
    for target in ({"job_id": str(restricted.id)}, {"application_id": theirs["id"]}):
        response = await client.post("/api/agents/runs", json={"agent": "match", **target})
        assert response.status_code == 404
    assert groq.asked == []


async def test_the_longest_job_text_still_fits_into_one_question(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    groq = Answers(MatchNotes=NOTES)
    use_ai(groq=groq)
    client = await sign_in()
    profile = {**PROFILE, "headline": "Backend developer. " * 10, "skills": [f"Skill number {n}" for n in range(60)]}
    assert (await client.patch("/api/profile", json=profile)).status_code == 200
    about_us = "We are a friendly company with a long history and many offices. " * 600
    mine = await track(client, description=f"{about_us}\n{TEXT}")
    run = await run_agent(client, "match", application_id=mine["id"])
    assert run["status"] == "succeeded"
    assert "You need 3 years of experience" in groq.questions("MatchNotes")[0], "the wishes stay, the rest is cut"
