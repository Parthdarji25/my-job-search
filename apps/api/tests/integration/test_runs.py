"""Runs of agents: who may start, see and stop them, what they may use, and what happens when AI fails."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.context import MAX_STEPS
from app.agents.graphs import match
from app.agents.step import step
from app.ai.providers.base import ProviderError
from app.core.errors import AILimitError
from app.models import AgentProposal, AgentRun, AICache, AIUsage, AIUserUsage, User
from app.services.runs import RunStore
from tests.ai import Answers
from tests.conftest import SignIn
from tests.integration.conftest import Add, RunAgent, UseAI, add_resume
from tests.integration.test_agent_email import INVITATION, READING
from tests.integration.test_agent_match import NOTES, PROFILE, TEXT
from tests.integration.test_agent_tailor import EDITS, JOB, LETTER
from tests.integration.test_applications import add as track
from tests.integration.test_interviews import add_round, ask

URL = "/api/agents/runs"


async def user_id(db: AsyncSession, client: httpx.AsyncClient) -> uuid.UUID:
    email = (await client.get("/api/auth/me")).json()["email"]
    found = await db.scalar(select(User.id).where(User.email == email))
    assert found
    return found


async def working_run(db: AsyncSession, owner: uuid.UUID, **values: Any) -> AgentRun:
    """A run that some process works on right now."""
    run = AgentRun(user_id=owner, **{"agent": "email", "action": "email", "status": "running", **values})
    db.add(run)
    await db.commit()
    return run


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"agent": "match"}, "body"),
        ({"agent": "match", "job_id": str(uuid.uuid4()), "application_id": str(uuid.uuid4())}, "body"),
        ({"agent": "email", "text": "too short"}, "text"),
        ({"agent": "email", "text": "a\x00b" * 20}, "text"),
        ({"agent": "email", "text": INVITATION, "user_id": str(uuid.uuid4())}, "user_id"),
        ({"agent": "interview", "action": "pack"}, "body"),
        ({"agent": "interview", "action": "answer", "application_id": str(uuid.uuid4())}, "body"),
        ({"agent": "tailor", "application_id": str(uuid.uuid4()), "parts": []}, "parts"),
        ({"agent": "assistant", "text": "Hi", "history": [{"role": "system", "text": "x"}]}, "history.0.role"),
        ({"agent": "root"}, "body"),
    ],
)
async def test_requests_that_make_no_sense_are_refused(sign_in: SignIn, body: dict[str, Any], field: str) -> None:
    response = await (await sign_in()).post(URL, json=body)
    assert response.status_code == 422 and list(response.json()["error"]["fields"]) == [field], response.text


async def test_every_route_hides_what_belongs_to_someone_else(
    sign_in: SignIn, client: httpx.AsyncClient, use_ai: UseAI, run_agent: RunAgent
) -> None:
    use_ai(groq=Answers(EmailReading=READING))
    owner, other = await sign_in(), await sign_in()
    mine = await track(owner, company="Acorn", stage="applied", description=JOB)
    resume = await add_resume(owner)
    [question] = await ask(owner, (await add_round(owner, mine["id"]))["id"], "Why us?")
    run = await run_agent(owner, "email", text=INVITATION)
    proposal = f"/api/proposals/{run['proposal']['id']}"
    approval = {"kind": "update_application", "application_id": mine["id"], "version": 1, "stage": "interview"}
    starts: list[dict[str, Any]] = [
        {"agent": "match", "application_id": mine["id"]},
        {"agent": "tailor", "application_id": mine["id"]},
        {"agent": "email", "text": INVITATION, "application_id": mine["id"]},
        {"agent": "interview", "action": "pack", "application_id": mine["id"]},
        {"agent": "interview", "action": "answer", "question_id": question["id"]},
    ]
    theirs = await track(other, description=JOB)
    starts.append({"agent": "tailor", "application_id": theirs["id"], "resume_id": resume["id"]})
    calls: list[tuple[str, str, Any]] = [
        ("GET", f"{URL}/{run['id']}", None),
        ("POST", f"{URL}/{run['id']}/cancel", None),
        ("POST", f"{proposal}/approve", approval),
        ("POST", f"{proposal}/reject", None),
        *(("POST", URL, body) for body in starts),
    ]
    for method, url, body in calls:
        assert (await other.request(method, url, json=body)).status_code == 404, (method, url, body)
    for method, url, body in calls[:5]:
        assert (await client.request(method, url, json=body)).status_code == 401, (method, url)
    for url in (URL, "/api/proposals"):
        assert (await other.get(url)).json()["items"] == []
        assert (await client.get(url)).status_code == 401
    assert (await client.get("/api/agents/usage")).status_code == 401
    assert (await owner.get(f"{URL}/{run['id']}")).json()["status"] == "waiting"


async def test_a_repeated_request_starts_one_run(
    sign_in: SignIn, use_ai: UseAI, app: FastAPI, db: AsyncSession
) -> None:
    use_ai(groq=Answers(EmailReading=READING))
    client = await sign_in()
    body, headers = {"agent": "email", "text": INVITATION}, {"Idempotency-Key": "click-0001"}
    first = await client.post(URL, json=body, headers=headers)
    await app.state.runner.idle()
    second = await client.post(URL, json=body, headers=headers)
    await app.state.runner.idle()
    assert first.status_code == second.status_code == 202 and first.json()["id"] == second.json()["id"]
    assert await db.scalar(select(func.count()).select_from(AgentRun)) == 1
    changed = await client.post(URL, json={**body, "text": INVITATION + "!"}, headers=headers)
    assert (changed.status_code, changed.json()["error"]["code"]) == (409, "conflict")


async def test_the_same_task_is_not_started_twice_at_once(
    sign_in: SignIn, use_ai: UseAI, add: Add, db: AsyncSession
) -> None:
    use_ai(groq=Answers(MatchNotes=NOTES))
    client, job = await sign_in(), await add(text=TEXT)
    going = await working_run(db, await user_id(db, client), agent="match", action="match", job_id=job.id)
    body, headers = {"agent": "match", "job_id": str(job.id)}, {"Idempotency-Key": "click-0002"}
    for _ in range(2):
        response = await client.post(URL, json=body, headers=headers)
        assert (response.status_code, response.json()["id"]) == (202, str(going.id))
    assert await db.scalar(select(func.count()).select_from(AgentRun)) == 1


async def test_two_runs_at_once_are_the_most(sign_in: SignIn, use_ai: UseAI, db: AsyncSession) -> None:
    use_ai(groq=Answers(EmailReading=READING))
    client = await sign_in()
    owner = await user_id(db, client)
    await working_run(db, owner)
    await working_run(db, owner, status="queued")
    await working_run(db, owner, status="waiting")
    response = await client.post(URL, json={"agent": "email", "text": INVITATION})
    assert (response.status_code, response.json()["error"]["code"]) == (409, "run_active")


async def test_the_daily_allowance_has_an_end_and_says_when_it_comes_back(
    sign_in: SignIn, use_ai: UseAI, db: AsyncSession
) -> None:
    use_ai(groq=Answers(EmailReading=READING))
    client = await sign_in()
    today = datetime.now(UTC)
    db.add(AIUserUsage(user_id=await user_id(db, client), day=today.date(), runs=15))
    await db.commit()
    response = await client.post(URL, json={"agent": "email", "text": INVITATION})
    error = response.json()["error"]
    assert (response.status_code, error["code"]) == (429, "ai_allowance")
    again = datetime.fromisoformat(error["fields"]["again_at"])
    assert again == datetime.combine(today.date() + timedelta(days=1), datetime.min.time(), UTC)
    assert 0 < int(response.headers["retry-after"]) <= 86_400
    usage = (await client.get("/api/agents/usage")).json()
    assert (usage["ready"], usage["used"], usage["limit"], usage["again_at"]) == (True, 15, 15, None)
    assert await db.scalar(select(func.count()).select_from(AgentRun)) == 0


async def test_starting_runs_is_rate_limited(sign_in: SignIn) -> None:
    client = await sign_in()
    body = {"agent": "match", "job_id": str(uuid.uuid4())}
    answers = [(await client.post(URL, json=body)).status_code for _ in range(11)]
    assert answers == [404] * 10 + [429]
    # Another person with the same address can still start one.
    other = await sign_in("other@example.com")
    assert (await other.post(URL, json=body)).status_code == 404


async def test_without_any_ai_a_task_that_needs_it_says_so_at_once(sign_in: SignIn, add: Add, db: AsyncSession) -> None:
    client, job = await sign_in(), await add(text=TEXT)
    response = await client.post(URL, json={"agent": "match", "job_id": str(job.id)})
    assert (response.status_code, response.json()["error"]["code"]) == (503, "ai_unavailable")
    assert "by hand" in response.json()["error"]["message"]
    usage = (await client.get("/api/agents/usage")).json()
    assert (usage["ready"], usage["used"]) == (False, 0)
    assert await db.scalar(select(func.count()).select_from(AgentRun)) == 0


async def test_a_provider_that_fails_half_way_is_replaced_without_repeating_work(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession
) -> None:
    """EDGE-26: the first step is done by Groq, then Groq goes down, and Cloudflare writes only what is missing."""
    groq = Answers(ResumeEdits=EDITS, CoverLetter=ProviderError("busy"))
    cloudflare = Answers(ResumeEdits=EDITS, CoverLetter=LETTER)
    use_ai(groq=groq, cloudflare=cloudflare)
    client = await sign_in()
    await add_resume(client)
    mine = await track(client, company="Northwind", description=JOB)
    run = await run_agent(client, "tailor", application_id=mine["id"])
    assert run["status"] == "waiting" and run["proposal"]["suggestion"]["letter"] and not run["used_backup"]
    assert [request.shape_name for _, request in groq.asked] == ["ResumeEdits", "CoverLetter", "CoverLetter"]
    assert [request.shape_name for _, request in cloudflare.asked] == ["CoverLetter"]
    row = (await db.scalars(select(AgentRun))).one()
    assert (row.llm_calls, row.model) == (4, "groq/openai/gpt-oss-120b, cloudflare/openai/gpt-oss-120b")


async def test_a_weaker_model_is_named_as_a_backup(sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent) -> None:
    groq = Answers(ResumeEdits=EDITS, CoverLetter=LETTER)
    groq.broken = {"groq/openai/gpt-oss-120b"}
    use_ai(groq=groq)
    client = await sign_in()
    await add_resume(client)
    mine = await track(client, company="Northwind", description=JOB)
    run = await run_agent(client, "tailor", application_id=mine["id"], parts=["resume"])
    assert run["status"] == "waiting" and run["used_backup"]


@pytest.mark.parametrize(
    ("steps", "code", "calls"),
    [
        (["not json", "{}"], "ai_answer", 2),
        (ProviderError("busy"), "ai_unavailable", 3),
        (ProviderError("limit", until_tomorrow=True), "ai_unavailable", 1),
    ],
    ids=["unusable-twice", "down", "used-up"],
)
async def test_when_ai_cannot_answer_the_run_ends_with_a_reason_and_costs_nothing(
    sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent, steps: Any, code: str, calls: int
) -> None:
    """EDGE-27: a clear message, nothing changed, and no run taken from the day's allowance."""
    groq = Answers(MatchNotes=steps)
    use_ai(groq=groq)
    client, job = await sign_in(), await add(text=TEXT)
    await client.patch("/api/profile", json=PROFILE)
    run = await run_agent(client, "match", job_id=str(job.id))
    assert (run["status"], run["result"], run["error"]["code"], len(groq.asked)) == ("failed", None, code, calls)
    used = (await client.get("/api/agents/usage")).json()
    if code == "ai_answer":
        assert "Nothing was changed" in run["error"]["message"] and used["used"] == 1, "the model did answer"
    else:
        assert used["used"] == 0


async def test_when_the_free_amount_is_used_up_the_run_says_when_it_returns(
    sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent
) -> None:
    use_ai(groq=Answers(MatchNotes=ProviderError("limit", until_tomorrow=True)))
    client, job = await sign_in(), await add(text=TEXT)
    await client.patch("/api/profile", json=PROFILE)
    await run_agent(client, "match", job_id=str(job.id))
    run = await run_agent(client, "match", job_id=str(job.id))
    assert run["error"]["message"] == "The free AI amount is used up for now."
    tomorrow = datetime.combine(datetime.now(UTC).date() + timedelta(days=1), datetime.min.time(), UTC)
    assert datetime.fromisoformat(run["error"]["again_at"]) == tomorrow
    assert datetime.fromisoformat((await client.get("/api/agents/usage")).json()["again_at"]) == tomorrow


async def test_a_bug_in_a_step_ends_the_run_without_details(
    sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: Any) -> None:
        raise KeyError("secret detail")

    monkeypatch.setattr(match, "check_match", broken)
    use_ai(groq=Answers(MatchNotes=NOTES))
    client, job = await sign_in(), await add(text=TEXT)
    await client.patch("/api/profile", json=PROFILE)
    run = await run_agent(client, "match", job_id=str(job.id))
    assert (run["status"], run["error"]["code"]) == ("failed", "error")
    assert "secret detail" not in str(run) and "Please try again" in run["error"]["message"]


async def test_a_run_that_takes_too_many_steps_is_stopped() -> None:
    @step("Going round in circles")
    async def work(state: dict[str, Any], ctx: Any) -> dict[str, Any]:
        raise AssertionError("must not run")

    with pytest.raises(AILimitError):
        await work({"steps": MAX_STEPS}, None)


async def test_cancelling_ends_a_run_and_turns_its_suggestion_down(
    sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent, db: AsyncSession
) -> None:
    use_ai(groq=Answers(EmailReading=READING))
    client = await sign_in()
    await track(client, company="Acorn", stage="applied")
    run = await run_agent(client, "email", text=INVITATION)
    for _ in range(2):
        cancelled = (await client.post(f"{URL}/{run['id']}/cancel")).json()
        assert (cancelled["status"], cancelled["proposal"]["status"]) == ("cancelled", "rejected")
    going = await working_run(db, await user_id(db, client))
    assert (await client.post(f"{URL}/{going.id}/cancel")).json()["status"] == "cancelled"
    done = await working_run(db, await user_id(db, client), status="succeeded", result=run["result"])
    assert (await client.post(f"{URL}/{done.id}/cancel")).json()["status"] == "succeeded"


async def test_runs_are_listed_newest_first_by_what_they_were_about(
    sign_in: SignIn, add: Add, db: AsyncSession
) -> None:
    client, job = await sign_in(), await add(text=TEXT)
    owner = await user_id(db, client)
    problem = {"kind": "error", "message": "This took too long.", "again_at": None}
    made = [await working_run(db, owner, status="failed", error_code="ai_limit", result=problem) for _ in range(3)]
    about = await working_run(db, owner, agent="match", action="match", status="cancelled", job_id=job.id)
    start = datetime.now(UTC)
    for minutes, run in enumerate([*made, about]):
        await db.execute(
            update(AgentRun).where(AgentRun.id == run.id).values(created_at=start + timedelta(minutes=minutes))
        )
    await db.commit()
    first = (await client.get(URL, params={"limit": 3})).json()
    assert [item["id"] for item in first["items"]] == [str(about.id), str(made[2].id), str(made[1].id)]
    rest = (await client.get(URL, params={"limit": 3, "cursor": first["next_cursor"]})).json()
    assert [item["id"] for item in rest["items"]] == [str(made[0].id)] and rest["next_cursor"] is None
    assert rest["items"][0]["error"] == {"code": "ai_limit", "message": "This took too long.", "again_at": None}
    only = (await client.get(URL, params={"job_id": str(job.id)})).json()["items"]
    assert [item["id"] for item in only] == [str(about.id)]
    assert (await client.get(URL, params={"cursor": "broken"})).status_code == 422
    assert await db.scalar(select(func.count()).select_from(AgentProposal)) == 0


async def test_the_daily_cleanup_removes_only_what_is_old(
    sign_in: SignIn, db: AsyncSession, sessionmaker: async_sessionmaker[AsyncSession]
) -> None:
    owner, now = await user_id(db, await sign_in()), datetime.now(UTC)
    long_ago = now - timedelta(days=91)
    ended = await working_run(db, owner, status="failed")
    still_open = await working_run(db, owner, status="waiting")
    await db.execute(update(AgentRun).values(updated_at=long_ago))
    recent = await working_run(db, owner, status="succeeded")
    for thread in (str(still_open.id), str(recent.id), str(uuid.uuid4())):
        await db.execute(
            text("INSERT INTO checkpoints (thread_id, checkpoint_id, checkpoint) VALUES (:thread, '1', '{}')"),
            {"thread": thread},
        )
    for days in (0, 31):
        start = now - timedelta(days=days)
        db.add(AIUsage(provider="groq", model="m", period="day", window_start=start))
        db.add(AIUserUsage(user_id=owner, day=start.date(), runs=1))
        db.add(AICache(key=str(days), task="write", model="m", value={}, created_at=start))
    await db.commit()
    done = await RunStore(sessionmaker).clean_up(cache_days=30)
    assert done == {"old_ai_runs": 1, "stray_run_state": 2, "old_ai_counters": 2, "old_ai_answers": 1}
    left = set(await db.scalars(select(AgentRun.id)))
    assert left == {still_open.id, recent.id} and ended.id not in left
