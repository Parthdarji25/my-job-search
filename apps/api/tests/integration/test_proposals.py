"""Suggestions: applied as the person approved them, once, in one piece, or not at all."""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InvalidInputError
from app.models import AgentProposal, AgentRun, ApplicationEvent, Interview, ResumeVersion, Task
from app.services.proposals import ProposalService
from app.services.reminders import ReminderService
from tests.ai import Answers
from tests.conftest import SignIn
from tests.integration.conftest import RunAgent, UseAI, add_resume
from tests.integration.test_agent_email import COMING, INVITATION, READING, person
from tests.integration.test_agent_tailor import EDITS, JOB, LETTER
from tests.integration.test_applications import add as track
from tests.integration.test_interviews import add_round, ask


async def suggested(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> tuple[httpx.AsyncClient, dict[str, Any], dict[str, Any], dict[str, Any]]:
    """A person, their application, a run that waits, and the approval of everything it suggests."""
    use_ai(groq=Answers(EmailReading=READING))
    client = await person(sign_in)
    mine = await track(client, company="Acorn", stage="applied", applied_at="2026-12-20")
    run = await run_agent(client, "email", text=INVITATION)
    wanted = run["proposal"]["suggestion"]
    approval = {
        "kind": "update_application",
        "application_id": mine["id"],
        "version": run["proposal"]["application"]["version"],
        "stage": wanted["stage"],
        "interview": wanted["interview"],
        "task": wanted["task"],
    }
    return client, mine, run, approval


async def test_everything_that_was_approved_is_saved_once(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, app: FastAPI, db: AsyncSession
) -> None:
    client, mine, run, approval = await suggested(sign_in, use_ai, run_agent)
    url = f"/api/proposals/{run['proposal']['id']}"
    for _ in range(2):
        response = await client.post(f"{url}/approve", json=approval)
        assert response.status_code == 200, response.text
        assert (response.json()["status"], response.json()["changed_since"]) == ("applied", False)
        await app.state.runner.idle()
    now = (await client.get(f"/api/applications/{mine['id']}")).json()
    assert (now["stage"], now["applied_at"]) == ("interview", "2026-12-20")
    [round_] = (await client.get(f"/api/applications/{mine['id']}/interviews")).json()["items"]
    assert (round_["kind"], round_["starts_at"]) == ("technical", f"{COMING}T09:30:00Z")
    [task] = (await client.get("/api/tasks", params={"application_id": mine["id"]})).json()["items"]
    assert task["title"] == "Send a link to a project"
    events = list(await db.scalars(select(ApplicationEvent).where(ApplicationEvent.kind == "stage_changed")))
    assert [(event.actor, event.to_stage) for event in events] == [("assistant", "interview")]
    finished = (await client.get(f"/api/agents/runs/{run['id']}")).json()
    assert (finished["status"], finished["result"]) == ("succeeded", {"kind": "decided", "status": "applied"})
    closed = await client.post(f"{url}/reject")
    assert (closed.status_code, closed.json()["error"]["code"]) == (409, "proposal_closed")


async def test_the_person_can_change_a_suggestion_before_it_is_saved(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    client, mine, run, approval = await suggested(sign_in, use_ai, run_agent)
    edited = {**approval, "stage": "screening", "task": None}
    edited["interview"] = {**approval["interview"], "kind": "hr", "starts_at": f"{COMING}T12:00:00Z", "ends_at": None}
    assert (await client.post(f"/api/proposals/{run['proposal']['id']}/approve", json=edited)).status_code == 200
    now = (await client.get(f"/api/applications/{mine['id']}")).json()
    [round_] = (await client.get(f"/api/applications/{mine['id']}/interviews")).json()["items"]
    assert (now["stage"], round_["kind"], round_["starts_at"]) == ("screening", "hr", f"{COMING}T12:00:00Z")
    assert (await client.get("/api/tasks")).json()["items"] == []


async def counts(db: AsyncSession) -> list[int | None]:
    return [await db.scalar(select(func.count()).select_from(table)) for table in (Interview, Task, ResumeVersion)]


async def test_a_change_made_in_the_meantime_stops_the_approval(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession
) -> None:
    client, mine, run, approval = await suggested(sign_in, use_ai, run_agent)
    url = f"/api/applications/{mine['id']}"
    assert (await client.patch(url, json={"version": mine["version"], "location": "Pune"})).status_code == 200
    shown = (await client.get(f"/api/agents/runs/{run['id']}")).json()["proposal"]
    assert shown["changed_since"] and shown["application"]["version"] == mine["version"] + 1
    refused = await client.post(f"/api/proposals/{run['proposal']['id']}/approve", json=approval)
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "version_conflict")
    assert await counts(db) == [0, 0, 0] and (await client.get(url)).json()["stage"] == "applied"
    again = {**approval, "version": shown["application"]["version"]}
    assert (await client.post(f"/api/proposals/{run['proposal']['id']}/approve", json=again)).status_code == 200


async def test_when_one_part_cannot_be_saved_nothing_is(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, mine, run, approval = await suggested(sign_in, use_ai, run_agent)

    async def refuse(*_: Any) -> None:
        raise InvalidInputError("This task cannot be saved.")

    with monkeypatch.context() as patch:
        patch.setattr(ReminderService, "create_task", refuse)
        response = await client.post(f"/api/proposals/{run['proposal']['id']}/approve", json=approval)
    assert response.status_code == 422
    assert await counts(db) == [0, 0, 0]
    now = (await client.get(f"/api/applications/{mine['id']}")).json()
    assert (now["stage"], now["version"]) == ("applied", mine["version"])
    assert (await client.get(f"/api/agents/runs/{run['id']}")).json()["proposal"]["status"] == "pending"


async def test_deleting_the_application_ends_its_suggestion(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession
) -> None:
    """EDGE-28: also when the application is restored later, the old suggestion stays closed."""
    client, mine, run, approval = await suggested(sign_in, use_ai, run_agent)
    assert (await client.delete(f"/api/applications/{mine['id']}")).status_code == 204
    shown = (await client.get(f"/api/agents/runs/{run['id']}")).json()
    assert (shown["status"], shown["proposal"]["status"]) == ("cancelled", "expired")
    for restored in (False, True):
        if restored:
            assert (await client.post(f"/api/applications/{mine['id']}/restore")).status_code == 200
        refused = await client.post(f"/api/proposals/{run['proposal']['id']}/approve", json=approval)
        assert (refused.status_code, refused.json()["error"]["code"]) == (409, "proposal_closed")
    assert await counts(db) == [0, 0, 0]


async def test_a_suggestion_is_open_for_seven_days(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession
) -> None:
    client, _, run, approval = await suggested(sign_in, use_ai, run_agent)
    old = datetime.now(UTC) - timedelta(days=7, minutes=1)
    await db.execute(update(AgentProposal).values(created_at=old))
    await db.commit()
    shown = (await client.get(f"/api/agents/runs/{run['id']}")).json()["proposal"]
    assert shown["status"] == "expired"
    assert (await client.get("/api/proposals", params={"status": "pending"})).json()["items"] == []
    assert len((await client.get("/api/proposals", params={"status": "expired"})).json()["items"]) == 1
    refused = await client.post(f"/api/proposals/{run['proposal']['id']}/approve", json=approval)
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "proposal_closed")
    assert "7 days" in refused.json()["error"]["message"]


async def test_the_daily_job_ends_old_suggestions_and_their_runs(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession
) -> None:
    await suggested(sign_in, use_ai, run_agent)
    service = ProposalService(db)
    assert await service.expire_old() == 0
    await db.execute(update(AgentProposal).values(created_at=datetime.now(UTC) - timedelta(days=8)))
    assert await service.expire_old() == 1
    assert (await db.scalars(select(AgentRun.status))).all() == ["cancelled"]


async def test_a_rejected_suggestion_changes_nothing_and_stays_rejected(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, app: FastAPI, db: AsyncSession
) -> None:
    client, _, run, approval = await suggested(sign_in, use_ai, run_agent)
    url = f"/api/proposals/{run['proposal']['id']}"
    for _ in range(2):
        assert (await client.post(f"{url}/reject")).json()["status"] == "rejected"
        await app.state.runner.idle()
    assert (await client.post(f"{url}/approve", json=approval)).json()["error"]["code"] == "proposal_closed"
    finished = (await client.get(f"/api/agents/runs/{run['id']}")).json()
    assert (finished["status"], finished["result"]["status"]) == ("succeeded", "rejected")
    assert await counts(db) == [0, 0, 0]


async def test_an_approval_must_fit_and_stay_within_the_own_tracker(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession
) -> None:
    client, _, run, approval = await suggested(sign_in, use_ai, run_agent)
    url = f"/api/proposals/{run['proposal']['id']}/approve"
    other = await sign_in()
    theirs = await track(other, company="Acorn", stage="applied")
    stolen = await client.post(url, json={**approval, "application_id": theirs["id"], "version": theirs["version"]})
    assert stolen.status_code == 404
    assert (await other.get(f"/api/applications/{theirs['id']}")).json()["stage"] == "applied"
    assert (await client.post(url, json={"kind": "question_topic", "topic": "SQL"})).status_code == 422
    nothing = {**approval, "stage": None, "interview": None, "task": None}
    assert (await client.post(url, json=nothing)).status_code == 422
    assert await counts(db) == [0, 0, 0]


async def test_accepted_lines_become_a_copy_of_the_resume(sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent) -> None:
    second = {"line_id": "L6", "new_text": "Moved 14 spreadsheets reports to PostgreSQL. Call [email]", "sources": [],
              "why": "It names PostgreSQL first."}  # fmt: skip
    edits = {"edits": [*EDITS["edits"], second], "not_enough": None}
    use_ai(groq=Answers(ResumeEdits=edits, CoverLetter=LETTER))
    client = await sign_in()
    resume = await add_resume(client)
    mine = await track(client, company="Northwind", description=JOB)
    run = await run_agent(client, "tailor", application_id=mine["id"])
    changes = {change["line_id"]: change for change in run["proposal"]["suggestion"]["changes"]}
    assert changes["L6"]["after"].endswith("Call nila@example.com"), "the hidden detail is back in its place"
    url = f"/api/proposals/{run['proposal']['id']}/approve"
    accepted = {
        "kind": "tailored_resume",
        "version": mine["version"],
        "name": "Resume for Northwind",
        "changes": [{"line_id": "L3", "text": "Built a billing service, in my own words."}],
        "letter": "Dear team,\n\nmy own letter.",
    }
    unknown = {**accepted, "changes": [{"line_id": "L4", "text": "Cut costs by 90%."}]}
    assert (await client.post(url, json=unknown)).status_code == 422, "only suggested lines can be approved"
    assert (await client.post(url, json=accepted)).status_code == 200
    now = (await client.get(f"/api/applications/{mine['id']}")).json()
    assert now["cover_letter"] == accepted["letter"]
    copy = (await client.get(f"/api/resumes/{now['resume_version_id']}")).json()
    assert (copy["name"], copy["origin"], copy["based_on_id"]) == ("Resume for Northwind", "tailored", resume["id"])
    texts = {line["id"]: line["text"] for section in copy["data"]["sections"] for line in section["lines"]}
    before = {line["id"]: line["text"] for section in resume["data"]["sections"] for line in section["lines"]}
    assert texts == {**before, "L3": "Built a billing service, in my own words."}
    assert (await client.get(f"/api/resumes/{resume['id']}")).json()["data"] == resume["data"], "the first one stays"


async def test_a_better_answer_and_a_topic_are_saved_on_the_question(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    answer = {"sentences": [{"text": "An index is a sorted copy.", "sources": ["answer"]}], "not_enough": None}
    use_ai(groq=Answers(SpokenAnswer=answer, TopicName={"topic": "Databases"}))
    client = await sign_in()
    mine = await track(client)
    made = await ask(client, (await add_round(client, mine["id"]))["id"], "How does an index work?", "Why us?")
    first = await run_agent(client, "interview", action="answer", question_id=made[0]["id"])
    body = {"kind": "better_answer", "text": "It is a sorted copy, which makes a search short."}
    assert (await client.post(f"/api/proposals/{first['proposal']['id']}/approve", json=body)).status_code == 200
    second = await run_agent(client, "interview", action="topic", question_id=made[0]["id"])
    body = {"kind": "question_topic", "topic": "SQL"}
    assert (await client.post(f"/api/proposals/{second['proposal']['id']}/approve", json=body)).status_code == 200
    stored = (await client.get("/api/questions", params={"q": "index"})).json()["items"][0]
    assert (stored["better_answer"], stored["topic"]) == ("It is a sorted copy, which makes a search short.", "SQL")
    third = await run_agent(client, "interview", action="topic", question_id=made[1]["id"])
    assert (await client.delete(f"/api/questions/{made[1]['id']}")).status_code == 204
    gone = await client.post(f"/api/proposals/{third['proposal']['id']}/approve", json=body)
    assert gone.status_code == 404


async def test_suggestions_are_listed_for_one_application_or_all(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    client, mine, run, _ = await suggested(sign_in, use_ai, run_agent)
    other = await track(client, company="Birch")
    for params, expected in (
        ({}, [run["proposal"]["id"]]),
        ({"application_id": mine["id"], "status": "pending"}, [run["proposal"]["id"]]),
        ({"application_id": other["id"]}, []),
        ({"status": "applied"}, []),
    ):
        items = (await client.get("/api/proposals", params=params)).json()["items"]
        assert [item["id"] for item in items] == expected, params
