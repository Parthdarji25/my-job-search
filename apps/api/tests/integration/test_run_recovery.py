"""Restarts, cancelling and races, with separate connections and the graphs' state in Postgres, as in production."""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from functools import partial
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import Text, cast, delete, func, literal_column, select, table, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.engine import Engine
from app.agents.runner import MAX_TRIES, AgentRunner, load_engine, open_state
from app.ai.config import Model, ai_config
from app.ai.providers.base import TextReply, TextRequest
from app.ai.router import AIProvider
from app.core.config import Settings
from app.core.db import StatePool, make_engine, make_sessionmaker
from app.main import create_app
from app.models import AgentRun, AIProviderState, AIUsage, Base, User
from app.repositories.account import AccountRepository
from app.services.bundle import service_opener
from app.services.runs import RunStore
from tests.ai import Answers
from tests.conftest import SignIn, make_client
from tests.integration.conftest import add_resume
from tests.integration.test_account import owned_tables
from tests.integration.test_agent_email import INVITATION, READING
from tests.integration.test_agent_tailor import EDITS, JOB, LETTER
from tests.integration.test_applications import add as track

URL = "/api/agents/runs"
STATE = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")


class Hanging(Answers):
    """Answers, but one kind of question gets no answer for as long as the process lives."""

    def __init__(self, hangs: str, **answers: Any) -> None:
        super().__init__(**answers)
        self.hangs, self.reached = hangs, asyncio.Event()

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        if request.shape_name == self.hangs:
            self.reached.set()
            await asyncio.Event().wait()
        return await super().complete(model, request)


class Live:
    """The app as it runs in production, except that the AI is a stand-in."""

    def __init__(self, app: FastAPI, settings: Settings, pool: StatePool) -> None:
        self.app, self.settings, self.pool = app, settings, pool
        self.sessions: async_sessionmaker[AsyncSession] = app.state.sessionmaker
        self.start_process()

    def start_process(self, *, beat_seconds: float = 10.0, **providers: Answers) -> AgentRunner:
        """Like a new process: it knows nothing but the database."""
        state = self.app.state
        state.ai = AIProvider(ai_config(), dict(providers), self.sessions)
        services = service_opener(self.sessions, self.settings, state.embedder)
        load = partial(load_engine, self.pool)
        state.runner = AgentRunner(RunStore(self.sessions), state.ai, services, load, beat_seconds=beat_seconds)
        self.runner: AgentRunner = state.runner
        return self.runner

    async def end_process(self) -> None:
        """The process stops in the middle of its work, and its last sign of life gets old."""
        await self.runner.close()
        await self.write(update(AgentRun).values(heartbeat_at=text("now() - interval '1 minute'")))

    async def write(self, statement: Any) -> None:
        async with self.sessions.begin() as db:
            await db.execute(statement)

    async def run(self, run_id: str) -> AgentRun:
        async with self.sessions() as db:
            found = await db.get(AgentRun, uuid.UUID(run_id))
            assert found
            return found

    async def stored_state(self) -> int:
        async with self.sessions() as db:
            return sum([await db.scalar(select(func.count()).select_from(table(name))) or 0 for name in STATE])


@pytest.fixture
async def live(app: FastAPI, settings: Settings, database_url: str) -> AsyncIterator[Live]:
    engine = make_engine(database_url, 5)
    app.state.sessionmaker = make_sessionmaker(engine)
    async with open_state(database_url) as pool:
        process = Live(app, settings, pool)
        yield process
        await process.runner.close()
        # These tests really save. Without this, the free amount of a minute would end in the middle of the next ones.
        for counters in (AIUsage, AIProviderState):
            await process.write(delete(counters))
    async with app.state.sessionmaker() as db:
        for user_id in await db.scalars(select(User.id).where(User.email.like("%@live.example"))):
            await AccountRepository(db).delete_user(user_id)
        await db.commit()
    await engine.dispose()


async def start(client: httpx.AsyncClient, **body: Any) -> str:
    response = await client.post(URL, json=body)
    assert response.status_code == 202, response.text
    run_id: str = response.json()["id"]
    return run_id


async def reached(provider: Hanging) -> None:
    await asyncio.wait_for(provider.reached.wait(), 20)


async def person(sign_in: SignIn) -> httpx.AsyncClient:
    return await sign_in(f"{uuid.uuid4().hex}@live.example")


async def test_a_restart_goes_on_after_the_last_finished_step(live: Live, sign_in: SignIn) -> None:
    first = Hanging("CoverLetter", ResumeEdits=EDITS)
    live.start_process(groq=first)
    client = await person(sign_in)
    await add_resume(client)
    mine = await track(client, company="Northwind", description=JOB)
    run_id = await start(client, agent="tailor", application_id=mine["id"])
    await reached(first)
    await live.runner.close()
    assert (await live.run(run_id)).status == "running" and await live.stored_state() > 0

    second = Answers(ResumeEdits=EDITS, CoverLetter=LETTER)
    live.start_process(groq=second)
    await live.runner.recover(pauses=(0,))
    assert second.asked == [], "the other process may still be alive, so the run is left alone"
    await live.end_process()
    live.start_process(groq=second)
    await live.runner.recover(pauses=(0,))
    await live.runner.idle()
    run = await live.run(run_id)
    assert (run.status, run.attempts, run.steps) == ("waiting", 2, 4)
    assert run.llm_calls == 3, "the question that was open when the process stopped counts too"
    assert [request.shape_name for _, request in second.asked] == ["CoverLetter"], "the first step is not repeated"
    suggestion = (await client.get(f"{URL}/{run_id}")).json()["proposal"]["suggestion"]
    assert suggestion["changes"] and suggestion["letter"]


async def test_graphs_that_load_slowly_or_not_at_all_lose_no_run(live: Live, sign_in: SignIn) -> None:
    runner, load = live.start_process(groq=Answers(ResumeEdits=EDITS, CoverLetter=LETTER)), live.runner.load
    loading = 0.0

    async def broken() -> Engine:
        raise OSError

    async def slow() -> Engine:
        nonlocal loading
        began = time.monotonic()
        await asyncio.sleep(0.5)
        engine = await load()
        loading = time.monotonic() - began
        return engine

    client = await person(sign_in)
    await add_resume(client)
    mine = await track(client, company="Northwind", description=JOB)
    runner.load = broken
    run_id = await start(client, agent="tailor", application_id=mine["id"])
    await runner.idle()
    assert (await live.run(run_id)).status == "queued"
    runner.load, began = slow, time.monotonic()
    runner.start(uuid.UUID(run_id))
    await runner.idle()
    working = time.monotonic() - began - loading
    run = await live.run(run_id)
    assert run.status == "waiting" and run.latency_ms is not None
    assert run.latency_ms <= 1000 * working + 1, "loading is not part of the time a run may take"


async def test_looking_at_a_lost_run_brings_it_back(live: Live, sign_in: SignIn) -> None:
    first = Hanging("EmailReading")
    live.start_process(groq=first)
    client = await person(sign_in)
    await track(client, company="Acorn", stage="applied")
    run_id = await start(client, agent="email", text=INVITATION)
    await reached(first)
    await live.end_process()
    live.start_process(groq=Answers(EmailReading=READING))
    assert (await client.get(f"{URL}/{run_id}")).json()["status"] == "running"
    await live.runner.idle()
    assert (await client.get(f"{URL}/{run_id}")).json()["status"] == "waiting"


@pytest.mark.parametrize("begun", [True, False], ids=["state-lost", "never-begun"])
async def test_a_run_without_stored_state_begins_again(live: Live, sign_in: SignIn, begun: bool) -> None:
    """The request is stored with the run, so a restart never loses the email that someone pasted."""
    client = await person(sign_in)
    await track(client, company="Acorn", stage="applied")
    provider = Hanging("EmailReading")
    live.start_process(groq=provider)
    if not begun:
        # Two other runs take both places, so this one waits.
        live.runner.slots = asyncio.Semaphore(0)
    run_id = await start(client, agent="email", text=INVITATION)
    if begun:
        await reached(provider)
    await live.end_process()
    for name in STATE:
        await live.write(delete(table(name)))
    exported = (await client.get("/api/export.json")).json()["agent_runs"]
    assert [run["request"]["text"] for run in exported] == [INVITATION.strip()], "the person can see what is stored"
    live.start_process(groq=Answers(EmailReading=READING))
    await live.runner.recover(pauses=(0,))
    await live.runner.idle()
    run = (await client.get(f"{URL}/{run_id}")).json()
    assert run["status"] == "waiting" and run["proposal"]["suggestion"]["stage"] == "interview"


async def test_the_time_before_a_crash_counts(live: Live, sign_in: SignIn) -> None:
    provider = Hanging("EmailReading")
    live.start_process(groq=provider, beat_seconds=0.05)
    client = await person(sign_in)
    run_id = await start(client, agent="email", text=INVITATION)
    await reached(provider)
    before = (await live.run(run_id)).latency_ms
    await asyncio.sleep(0.4)
    assert (await live.run(run_id)).latency_ms >= before + 200, "saved while the step is still open"


async def test_a_run_that_takes_too_long_is_stopped(
    live: Live, sign_in: SignIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def forever(*_: Any) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr("app.agents.runner.MAX_SECONDS", 0.5)
    monkeypatch.setattr("app.agents.graphs.email.hide_details", forever)
    live.start_process(groq=Answers(EmailReading=READING))
    client = await person(sign_in)
    run_id = await start(client, agent="email", text=INVITATION)
    await asyncio.wait_for(live.runner.idle(), 20)
    run = (await client.get(f"{URL}/{run_id}")).json()
    assert (run["status"], run["error"]["code"]) == ("failed", "ai_limit") and "too long" in run["error"]["message"]
    assert await live.stored_state() == 0 and (await live.run(run_id)).request is None


async def test_a_run_that_was_tried_too_often_ends_with_a_reason(live: Live, sign_in: SignIn) -> None:
    client = await person(sign_in)
    await track(client, company="Acorn", stage="applied")
    provider = Hanging("EmailReading")
    live.start_process(groq=provider)
    run_id = await start(client, agent="email", text=INVITATION)
    await reached(provider)
    await live.end_process()
    await live.write(update(AgentRun).values(attempts=MAX_TRIES))
    live.start_process(groq=Answers(EmailReading=READING))
    await live.runner.recover(pauses=(0,))
    await live.runner.idle()
    run = (await client.get(f"{URL}/{run_id}")).json()
    assert (run["status"], run["error"]["code"]) == ("failed", "interrupted")
    assert "start again" in run["error"]["message"] and await live.stored_state() == 0
    assert (await client.get("/api/agents/usage")).json()["used"] == 0, "no model answered, so it does not count"


async def test_a_decision_made_just_before_a_crash_is_not_lost(live: Live, sign_in: SignIn) -> None:
    live.start_process(groq=Answers(EmailReading=READING))
    client = await person(sign_in)
    mine = await track(client, company="Acorn", stage="applied")
    run_id = await start(client, agent="email", text=INVITATION)
    await live.runner.idle()
    shown = (await client.get(f"{URL}/{run_id}")).json()
    approval = {"kind": "update_application", "application_id": mine["id"], "version": 1, "stage": "interview"}
    response = await client.post(f"/api/proposals/{shown['proposal']['id']}/approve", json=approval)
    assert response.status_code == 200, response.text
    await live.end_process()
    assert (await live.run(run_id)).status in {"waiting", "running"}
    live.start_process()
    await live.runner.recover(pauses=(0,))
    await live.runner.idle()
    run = await live.run(run_id)
    assert (run.status, run.result) == ("succeeded", {"kind": "decided", "status": "applied"})


async def test_cancelling_stops_the_question_to_the_model(live: Live, sign_in: SignIn) -> None:
    provider = Hanging("EmailReading")
    live.start_process(groq=provider)
    client = await person(sign_in)
    run_id = await start(client, agent="email", text=INVITATION)
    await reached(provider)
    cancelled = (await client.post(f"{URL}/{run_id}/cancel")).json()
    assert cancelled["status"] == "cancelled" and live.runner.tasks == {}
    assert await live.stored_state() == 0 and (await client.get("/api/agents/usage")).json()["used"] == 0


async def test_a_run_that_another_process_cancelled_stops_here_too(live: Live, sign_in: SignIn) -> None:
    provider = Hanging("EmailReading")
    live.start_process(groq=provider, beat_seconds=0.05)
    client = await person(sign_in)
    run_id = await start(client, agent="email", text=INVITATION)
    await reached(provider)
    assert await RunStore(live.sessions).claim(uuid.UUID(run_id)) is None, "a living run cannot be taken"
    await live.write(update(AgentRun).where(AgentRun.id == uuid.UUID(run_id)).values(status="cancelled"))
    await asyncio.wait_for(live.runner.idle(), 20)
    assert (await live.run(run_id)).status == "cancelled"


async def test_deleting_the_account_stops_its_run_and_leaves_nothing(live: Live, sign_in: SignIn) -> None:
    """EDGE-34, with a run that waits for a model and one that waits for the person."""
    provider = Hanging("CoverLetter", ResumeEdits=EDITS, EmailReading=READING)
    live.start_process(groq=provider)
    email = f"{uuid.uuid4().hex}@live.example"
    client, other = await sign_in(email), await person(sign_in)
    await add_resume(client)
    mine = await track(client, company="Acorn", stage="applied", description=JOB)
    waiting = await start(client, agent="email", text=INVITATION)
    await live.runner.idle()
    assert (await live.run(waiting)).status == "waiting"
    feed = (await client.post("/api/calendar")).json()["url"]
    await start(client, agent="tailor", application_id=mine["id"])
    await reached(provider)
    async with live.sessions() as db:
        user_id = await db.scalar(select(User.id).where(User.email == email))
    response = await client.request("DELETE", "/api/account", json={"confirm_email": email})
    assert response.status_code == 204 and live.runner.tasks == {}
    async with live.sessions() as db:
        for name, column in owned_tables().items():
            owned = Base.metadata.tables[name]
            assert (await db.scalars(select(owned).where(owned.c[column] == user_id))).all() == [], name
    assert await live.stored_state() == 0
    assert (await other.get(feed)).status_code == 404 and (await client.get("/api/home")).status_code == 401


async def test_two_approvals_at_the_same_time_change_things_once(live: Live, sign_in: SignIn) -> None:
    live.start_process(groq=Answers(EmailReading=READING))
    client = await person(sign_in)
    mine = await track(client, company="Acorn", stage="applied")
    run_id = await start(client, agent="email", text=INVITATION)
    await live.runner.idle()
    proposal = (await client.get(f"{URL}/{run_id}")).json()["proposal"]
    approval = {
        "kind": "update_application", "application_id": mine["id"], "version": 1, "stage": "interview",
        "interview": proposal["suggestion"]["interview"],
    }  # fmt: skip
    url = f"/api/proposals/{proposal['id']}/approve"
    answers = await asyncio.gather(*(client.post(url, json=approval) for _ in range(4)))
    assert [(answer.status_code, answer.json()["status"]) for answer in answers] == [(200, "applied")] * 4
    await live.runner.idle()
    assert len((await client.get(f"/api/applications/{mine['id']}/interviews")).json()["items"]) == 1
    assert (await client.get(f"/api/applications/{mine['id']}")).json()["version"] == 2


async def test_approving_and_cancelling_at_the_same_time_agree(live: Live, sign_in: SignIn) -> None:
    """Whoever is first wins, and the run says the same as its suggestion."""
    live.start_process(groq=Answers(EmailReading=READING))
    client = await person(sign_in)
    for number in range(4):
        mine = await track(client, company=f"Acorn {number}", stage="applied")
        run_id = await start(client, agent="email", text=INVITATION, application_id=mine["id"])
        await live.runner.idle()
        proposal = (await client.get(f"{URL}/{run_id}")).json()["proposal"]["id"]
        approval = {"kind": "update_application", "application_id": mine["id"], "version": 1, "stage": "interview"}
        approve = client.post(f"/api/proposals/{proposal}/approve", json=approval)
        cancel = client.post(f"{URL}/{run_id}/cancel")
        both = [approve, cancel] if number % 2 else [cancel, approve]
        codes = sorted(answer.status_code for answer in await asyncio.gather(*both))
        await live.runner.idle()
        shown = (await client.get(f"{URL}/{run_id}")).json()
        stage = (await client.get(f"/api/applications/{mine['id']}")).json()["stage"]
        ends = (shown["status"], shown["proposal"]["status"], stage, codes)
        assert ends in (
            ("succeeded", "applied", "interview", [200, 200]),
            ("cancelled", "rejected", "applied", [200, 409]),
        )


async def test_a_pasted_email_is_forgotten_when_its_run_ends(live: Live, sign_in: SignIn) -> None:
    live.start_process(groq=Answers(EmailReading=READING))
    client = await person(sign_in)
    await track(client, company="Acorn", stage="applied")
    run_id = await start(client, agent="email", text=INVITATION)
    await live.runner.idle()
    assert await live.stored_state() > 0, "while it waits, the run keeps what it needs to go on"
    proposal = (await client.get(f"{URL}/{run_id}")).json()["proposal"]
    await client.post(f"/api/proposals/{proposal['id']}/reject")
    await live.runner.idle()
    assert (await live.run(run_id)).status == "succeeded" and await live.stored_state() == 0
    async with live.sessions() as db:
        for stored in Base.metadata.sorted_tables:
            whole_row = cast(literal_column(stored.name), Text)
            query = select(func.count()).select_from(stored).where(whole_row.contains("Tom Ferris"))
            assert await db.scalar(query) == 0, stored.name


async def test_the_checkpoint_tables_are_what_the_library_expects(live: Live) -> None:
    """Our migration made them, so the library must find nothing left to do."""
    async with live.sessions() as db:
        done = (await db.scalars(text("SELECT v FROM checkpoint_migrations ORDER BY v"))).all()
    assert list(done) == list(range(len(AsyncPostgresSaver.MIGRATIONS)))


async def test_a_started_server_runs_agents_without_any_key(settings: Settings, live: Live) -> None:
    """The real start-up with its own pools. No AI is set up, so the keyword rules read the email."""
    app = create_app(settings)
    async with app.router.lifespan_context(app), make_client(app) as client:
        email = f"{uuid.uuid4().hex}@live.example"
        assert (await client.post("/api/auth/test", json={"email": email})).status_code == 200
        await track(client, company="Acorn", stage="applied")
        run_id = await start(client, agent="email", text=INVITATION)
        await asyncio.wait_for(app.state.runner.idle(), 20)
        run = (await client.get(f"{URL}/{run_id}")).json()
        assert run["status"] == "waiting" and run["proposal"]["suggestion"]["by_rules"]
