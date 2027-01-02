"""The assistant. A model chooses what to look up, code looks it up, and the numbers come from code."""

from typing import Any

import pytest

from app.ai.providers.base import ProviderError
from tests.ai import Answers
from tests.conftest import SignIn
from tests.integration.conftest import Add, RunAgent, UseAI, add_resume
from tests.integration.test_agent_email import INVITATION, READING
from tests.integration.test_agent_tailor import EDITS, JOB, LETTER
from tests.integration.test_applications import add as track

ROUTE: dict[str, Any] = {
    "action": "applications", "company": None, "job_title": None, "stages": [], "applied_within_days": None,
    "no_reply_days": None, "words": None, "location": None, "remote": False,
}  # fmt: skip


async def test_a_question_about_the_tracker_is_answered_from_its_rows(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    groq = Answers(
        Route={**ROUTE, "stages": ["interview"]},
        TrackerAnswer={"text": "You have 1 interview, at Acorn.", "rows": [1, 7]},
    )
    use_ai(groq=groq)
    client, other = await sign_in(), await sign_in()
    await track(client, company="Birch", stage="applied")
    mine = await track(client, company="Acorn", stage="interview")
    await track(other, company="Cedar", stage="interview")
    run = await run_agent(client, "assistant", text="Where do I have interviews?")
    assert (run["status"], run["steps"]) == ("succeeded", 3)
    assert run["result"]["text"] == "You have 1 interview, at Acorn."
    assert [found["id"] for found in run["result"]["applications"]] == [mine["id"]]
    assert run["result"]["by_rules"] is False
    [question] = groq.questions("TrackerAnswer")
    assert "1 applied, 1 interview" in question and "1 of them fit this question" in question
    assert "Birch" not in question and "Cedar" not in question, "only the rows that fit, and only the person's own"


async def test_a_number_that_no_row_has_is_replaced_by_plain_words(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    use_ai(groq=Answers(Route=ROUTE, TrackerAnswer={"text": "You have 250 applications.", "rows": [1]}))
    client = await sign_in()
    await track(client, company="Acorn", stage="applied")
    result = (await run_agent(client, "assistant", text="How many applications do I have?"))["result"]
    assert result["text"] == "All your applications: 1 applied. 1 of them fit this question." and result["by_rules"]


async def test_open_jobs_come_from_the_own_feed(sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent) -> None:
    job = await add("Python Developer", remote=True, skills=["Python"])
    await add("Python Trainer", remote=True, skills=["Python"], public_only=True, source="remotive")
    use_ai(
        groq=Answers(
            Route={**ROUTE, "action": "find_jobs", "words": "python", "remote": True},
            TrackerAnswer={"text": "One remote job fits: Python Developer at Acme.", "rows": [1]},
        )
    )
    client = await sign_in()
    await client.patch("/api/profile", json={"skills": ["Python"]})
    result = (await run_agent(client, "assistant", text="Any remote python jobs?"))["result"]
    assert [found["id"] for found in result["jobs"]] == [str(job.id)] and result["jobs"][0]["score"] is not None


async def test_a_request_is_handed_on_to_the_right_agent(sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent) -> None:
    route = {**ROUTE, "action": "tailor", "company": "Northwind"}
    use_ai(groq=Answers(Route=route, ResumeEdits=EDITS, CoverLetter=LETTER))
    client = await sign_in()
    await add_resume(client)
    await track(client, company="Birch", description=JOB)
    mine = await track(client, company="Northwind", description=JOB)
    run = await run_agent(client, "assistant", text="Please tailor my resume for Northwind")
    assert (run["status"], run["steps"], run["proposal"]["suggestion"]["kind"]) == ("waiting", 5, "tailored_resume")
    assert run["proposal"]["application"]["id"] == mine["id"]
    # The approval finishes the run of the assistant, through the step of the other agent.
    change = {"line_id": "L3", "text": run["proposal"]["suggestion"]["changes"][0]["after"]}
    body = {"kind": "tailored_resume", "version": mine["version"], "name": "For Northwind", "changes": [change]}
    assert (await client.post(f"/api/proposals/{run['proposal']['id']}/approve", json=body)).status_code == 200


async def test_an_email_pasted_into_the_chat_is_read(sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent) -> None:
    client = await sign_in()
    await track(client, company="Acorn", stage="applied")
    by_rules = await run_agent(client, "assistant", text=INVITATION)
    assert by_rules["proposal"]["suggestion"]["stage"] == "interview" and by_rules["status"] == "waiting"
    use_ai(groq=Answers(Route={**ROUTE, "action": "read_email"}, EmailReading=READING))
    run = await run_agent(client, "assistant", text=INVITATION)
    assert run["proposal"]["suggestion"]["interview"]["kind"] == "technical"


async def test_an_unclear_or_unknown_company_gets_a_question_back(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    groq = Answers(
        Route=[
            {**ROUTE, "action": "prepare", "company": "Acorn"},
            {**ROUTE, "action": "explain_match", "company": "Cedar"},
        ]
    )
    use_ai(groq=groq)
    client, other = await sign_in(), await sign_in()
    await track(client, company="Acorn", title="Data Analyst")
    await track(client, company="Acorn", title="Office Manager")
    await track(other, company="Cedar", description=JOB)
    which = (await run_agent(client, "assistant", text="Prepare me for Acorn"))["result"]
    assert which["text"].endswith("Which one do you mean?") and len(which["applications"]) == 2
    unknown = (await run_agent(client, "assistant", text="Why do I fit at Cedar?"))["result"]
    assert unknown["text"] == "I found no application for Cedar in your tracker."


@pytest.mark.parametrize(
    ("text", "answer"),
    [
        ("Which applications had no reply for two weeks?", "Nothing in your tracker fits."),
        # The three examples that the web app shows.
        ("Which applications got no reply for 14 days?", "Nothing in your tracker fits."),
        ("What is in the interview stage?", "Nothing in your tracker fits."),
        ("Find remote Python jobs", "No open job fits this search."),
        ("What did I apply to this week?", "1 of them fit this question."),
        ("Do I have any offers?", "1 of them fit this question."),
        ("Tell me a joke", "I can answer questions about your applications"),
    ],
)
async def test_without_ai_rules_answer_from_the_same_rows(
    sign_in: SignIn, run_agent: RunAgent, text: str, answer: str
) -> None:
    client = await sign_in()
    await track(client, company="Acorn", stage="applied")
    await track(client, company="Birch", stage="offer", applied_at="2026-01-05")
    run = await run_agent(client, "assistant", text=text)
    assert run["status"] == "succeeded" and run["result"]["by_rules"] and answer in run["result"]["text"]


async def test_a_provider_that_fails_after_the_look_up_still_leaves_an_answer(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    use_ai(groq=Answers(Route=ROUTE, TrackerAnswer=ProviderError("busy")))
    client = await sign_in()
    await track(client, company="Acorn", stage="applied")
    run = await run_agent(client, "assistant", text="What is going on?")
    assert run["result"]["text"].startswith("All your applications: 1 applied") and run["result"]["by_rules"]


async def test_the_last_turns_of_the_chat_come_along_but_are_not_kept(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    groq = Answers(Route=ROUTE, TrackerAnswer={"text": "One application is open.", "rows": [1]})
    use_ai(groq=groq)
    client = await sign_in()
    await track(client, company="Acorn", stage="applied")
    history = [
        {"role": "person", "text": "Write to me at nila@example.com"},
        {"role": "assistant", "text": "I can only answer here."},
    ]
    run = await run_agent(client, "assistant", text="And the others?", history=history)
    [first] = groq.questions("Route")
    assert "assistant: I can only answer here." in first and "nila@example.com" not in first
    assert "nila" not in str(run) and "And the others" not in str(run)
