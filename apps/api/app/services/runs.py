"""What the runner writes down about a run. Every method is one short transaction, so nothing waits for a model."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.router import Call
from app.models import AgentRun
from app.repositories.agents import ProposalRepository, RunRepository
from app.repositories.ai import AICleanupRepository
from app.services.allowance import give_back

# A living process says so every 10 seconds. After this long without a word, another one may take the run.
LOST_AFTER = timedelta(seconds=45)
DECIDED = {"applied", "rejected"}
KEEP_RUNS = timedelta(days=90)
KEEP_COUNTERS = timedelta(days=30)


@dataclass(frozen=True)
class Claim:
    """A run that this process may work on, and what earlier tries have used."""

    run_id: uuid.UUID
    user_id: uuid.UUID
    agent: str
    attempts: int
    llm_calls: int
    latency_ms: int
    # What the person asked for, to begin a run that has no stored state yet.
    request: dict[str, Any] | None


async def end_run(
    db: AsyncSession, run_id: uuid.UUID, status: str, values: dict[str, Any] | None = None
) -> AgentRun | None:
    """Close an open run. One that got no answer from a model does not count for the day. The caller commits."""
    ended = await RunRepository(db).end(run_id, status, values)
    if ended and ended.output_tokens == 0:
        await give_back(db, ended.user_id, ended.created_at)
    return ended


class RunStore:
    """The only way the runner touches the database."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions

    async def claim(self, run_id: uuid.UUID) -> Claim | None:
        """Take a run, or return None when it ended or another process works on it."""
        now = datetime.now(UTC)
        async with self.sessions.begin() as db:
            run = await RunRepository(db).claim(run_id, now, now - LOST_AFTER)
            if run is None:
                return None
            return Claim(run.id, run.user_id, run.agent, run.attempts, run.llm_calls, run.latency_ms, run.request)

    async def beat(self, run_id: uuid.UUID, latency_ms: int | None) -> bool:
        """Say that this process still works on the run, and for how long it has. False when someone else ended it."""
        used = {} if latency_ms is None else {"latency_ms": latency_ms}
        async with self.sessions.begin() as db:
            return await RunRepository(db).working_on(run_id, {"heartbeat_at": datetime.now(UTC), **used})

    async def on_step(self, run_id: uuid.UUID, number: int, label: str, latency_ms: int) -> bool:
        """Write down the step that begins. False when the run was ended by someone else."""
        values = {"steps": number, "progress": label, "latency_ms": latency_ms, "heartbeat_at": datetime.now(UTC)}
        async with self.sessions.begin() as db:
            return await RunRepository(db).working_on(run_id, values)

    async def on_call(self, run_id: uuid.UUID) -> None:
        """Count a question before it is sent, so a run that is started again cannot ask more often than it may."""
        async with self.sessions.begin() as db:
            await RunRepository(db).add_up(run_id, calls=1)

    async def on_reply(self, run_id: uuid.UUID, call: Call) -> None:
        """Count the tokens of a question and its answer."""
        async with self.sessions.begin() as db:
            await RunRepository(db).add_up(run_id, input_tokens=call.input_tokens, output_tokens=call.output_tokens)

    async def on_answer(self, run_id: uuid.UUID, version: str, model: str, *, weaker: bool) -> None:
        """Note which prompt and model answered."""
        async with self.sessions.begin() as db:
            await RunRepository(db).add_answer(run_id, version, model, weaker=weaker)

    async def wait(self, run_id: uuid.UUID, latency_ms: int) -> str | None:
        """Leave the run to the person. Returns their decision when they were faster than this."""
        async with self.sessions.begin() as db:
            runs = RunRepository(db)
            if not await runs.working_on(run_id, {"latency_ms": latency_ms, "heartbeat_at": datetime.now(UTC)}):
                return None
            proposal = await ProposalRepository(db).of_run(run_id)
            if proposal and proposal.status in DECIDED:
                return proposal.status
            if proposal and proposal.status == "pending":
                await runs.working_on(run_id, {"status": "waiting"})
            else:
                await end_run(db, run_id, "cancelled")
            return None

    async def decision(self, run_id: uuid.UUID) -> str | None:
        """What the person decided about this run, when they have."""
        async with self.sessions() as db:
            proposal = await ProposalRepository(db).of_run(run_id)
            return proposal.status if proposal and proposal.status in DECIDED else None

    async def end(self, run_id: uuid.UUID, status: str, values: dict[str, Any]) -> None:
        """Close the run, unless someone else has. Its stored state goes with it."""
        async with self.sessions.begin() as db:
            await end_run(db, run_id, status, values)

    async def lost(self) -> list[uuid.UUID]:
        """Runs that no living process works on."""
        async with self.sessions() as db:
            return await RunRepository(db).lost(datetime.now(UTC) - LOST_AFTER)

    async def clean_up(self, cache_days: int) -> dict[str, int]:
        """Delete what no one needs any more: old runs with their suggestions, stray state, AI counters and answers."""
        now = datetime.now(UTC)
        async with self.sessions.begin() as db:
            runs, old = RunRepository(db), AICleanupRepository(db)
            return {
                "old_ai_runs": await runs.delete_old(now - KEEP_RUNS),
                "stray_run_state": await runs.delete_stray_state(),
                "old_ai_counters": await old.delete_old_counters(now - KEEP_COUNTERS),
                "old_ai_answers": await old.delete_old_answers(now - timedelta(days=cache_days)),
            }
