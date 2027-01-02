"""Starts and stops runs of the agents, and brings the person's decisions to them."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runner import AgentRunner
from app.ai.config import Task
from app.ai.router import AIProvider
from app.core.errors import AIUnavailableError, ConflictError, NotFoundError
from app.core.paging import decode_cursor, encode_cursor
from app.core.text import digest
from app.models import AgentProposal, AgentRun, Application
from app.repositories.agents import WORKING, ProposalRepository, RunRepository
from app.repositories.ai import AllowanceRepository
from app.repositories.applications import ApplicationRepository
from app.repositories.idempotency import IdempotencyRepository
from app.repositories.interviews import InterviewRepository
from app.repositories.jobs import JobRepository
from app.schemas.agents import (
    AIUsageOut,
    Approval,
    EmailIn,
    InterviewIn,
    MatchIn,
    ProposalFilters,
    ProposalOut,
    RunError,
    RunFilters,
    RunIn,
    RunOut,
    TailorIn,
)
from app.services.allowance import next_day, take_run
from app.services.proposals import ProposalService, show
from app.services.resumes import ResumeService
from app.services.runs import LOST_AFTER, end_run

SCOPE = "agent_run"
MOST_AT_ONCE = 2
# What an agent cannot do with keyword rules alone, by agent or by action of the interview agent.
NEEDS_AI = {
    "match": Task.EXPLAIN,
    "tailor": Task.WRITE,
    "pack": Task.WRITE,
    "answer": Task.WRITE,
    "follow_ups": Task.EXPLAIN,
}


class TooManyRunsError(ConflictError):
    code = "run_active"

    def __init__(self) -> None:
        super().__init__("Two AI tasks are already running. Wait until one is finished, or cancel it.")


class AgentService:
    """Owns runs of the agents: starting, limits, reading and cancelling them, and decisions about proposals."""

    def __init__(self, db: AsyncSession, ai: AIProvider, runner: AgentRunner) -> None:
        self.db, self.ai, self.runner = db, ai, runner
        self.runs, self.proposals = RunRepository(db), ProposalService(db)

    # region: start
    async def start(self, user_id: uuid.UUID, body: RunIn, *, idempotency_key: str | None = None) -> RunOut:
        """Start a run and return at once. It goes on in the background.

        Rules: the target must be the person's own; the same task for the same target runs once at a time; at most
        two runs at once and 15 a day per person, where a run without an AI answer does not count. Raises
        NotFoundError, AIUnavailableError when no AI is set up and rules cannot help, TooManyRunsError,
        AIAllowanceError, and ConflictError when a key is reused for different content.
        """
        zone = await self._check_target(user_id, body)
        action = body.action if isinstance(body, InterviewIn) else {"assistant": "chat"}.get(body.agent, body.agent)
        needed = NEEDS_AI.get(action)
        if needed and not self.ai.ready(needed):
            raise AIUnavailableError("AI is not set up on this server. You can still do this by hand.")
        request = body.model_dump(mode="json")
        await self.runs.lock(user_id)
        if idempotency_key and (known := await self._known(user_id, idempotency_key, request)):
            return await self.get(user_id, known)
        working = await self.runs.working(user_id)
        target = {
            "agent": body.agent,
            "action": action,
            **{name: getattr(body, name, None) for name in ("application_id", "job_id", "question_id")},
        }
        if any(target[name] for name in ("application_id", "job_id", "question_id")) and not isinstance(body, EmailIn):
            for run in working:
                if all(getattr(run, name) == value for name, value in target.items()):
                    await self._remember(user_id, idempotency_key, run.id)
                    return await self.get(user_id, run.id)
        if len(working) >= MOST_AT_ONCE:
            raise TooManyRunsError
        now = await take_run(self.db, user_id, self.ai.config.runs_per_user_per_day)
        today = now.astimezone(ZoneInfo(zone)).date().isoformat()
        # Stored before anything runs, so a restart can begin the run again. It is cleared when the run ends.
        stored = {**request, "today": today, "timezone": zone}
        run = await self.runs.add(user_id, {**target, "progress": "Waiting for its turn", "request": stored})
        await self._remember(user_id, idempotency_key, run.id)
        self.runner.start(run.id)
        return show_run(run, None, None)

    # endregion: start

    async def _known(self, user_id: uuid.UUID, key: str, request: dict[str, Any]) -> uuid.UUID | None:
        content = digest(json.dumps(request, sort_keys=True))
        earlier = await IdempotencyRepository(self.db).claim(user_id, SCOPE, key, content)
        if earlier is None:
            return None
        if earlier.request_hash != content or earlier.resource_id is None:
            raise ConflictError("This request was already used for something else. Please try again.")
        return earlier.resource_id

    async def _remember(self, user_id: uuid.UUID, key: str | None, run_id: uuid.UUID) -> None:
        """Save what was done, and which run a repeated request gets."""
        if key:
            await IdempotencyRepository(self.db).finish(user_id, SCOPE, key, run_id)
        await self.db.commit()

    async def _check_target(self, user_id: uuid.UUID, body: RunIn) -> str:
        """Everything a run names must belong to the person. Returns their timezone."""
        applications = ApplicationRepository(self.db)
        application_id = getattr(body, "application_id", None)
        if application_id and await applications.get(user_id, application_id) is None:
            raise NotFoundError("That application was not found.")
        if isinstance(body, MatchIn) and body.job_id:
            if await JobRepository(self.db).get(body.job_id, signed_in=True) is None:
                raise NotFoundError("That job was not found. It may have been removed by the company.")
        elif isinstance(body, TailorIn):
            await ResumeService(self.db).choose(user_id, body.resume_id)
        elif (
            isinstance(body, InterviewIn)
            and body.question_id
            and await InterviewRepository(self.db).question(user_id, body.question_id) is None
        ):
            raise NotFoundError("That question was not found.")
        return await applications.timezone(user_id)

    async def get(self, user_id: uuid.UUID, run_id: uuid.UUID) -> RunOut:
        """Return one run with its result or its proposal. A run that lost its process goes on. Raises NotFoundError."""
        row = await self.runs.get(user_id, run_id)
        if row is None:
            raise NotFoundError("That AI task was not found.")
        run = row[0]
        if run.status in WORKING and run.heartbeat_at < datetime.now(UTC) - LOST_AFTER:
            self.runner.start(run.id)
        return show_run(*row)

    async def list_page(self, user_id: uuid.UUID, filters: RunFilters) -> tuple[list[RunOut], str | None]:
        """List runs, newest first, with the cursor of the next page. Raises InvalidInputError for a damaged one."""
        rows = await self.runs.page(user_id, filters.model_dump(), decode_cursor(filters.cursor), filters.limit + 1)
        more, rows = len(rows) > filters.limit, rows[: filters.limit]
        last = rows[-1][0] if more else None
        return [show_run(*row) for row in rows], encode_cursor(last.created_at, last.id) if last else None

    async def cancel(self, user_id: uuid.UUID, run_id: uuid.UUID) -> RunOut:
        """Stop a run, or turn down the suggestion it waits with. An ended run stays as it is. Raises NotFoundError."""
        row = await self.runs.get(user_id, run_id)
        if row is None:
            raise NotFoundError("That AI task was not found.")
        # The work stops first, so it cannot store anything after the run has ended.
        await self.runner.cancel(run_id)
        # An approval at the same moment is finished first. Then there is nothing left to cancel.
        proposals = ProposalRepository(self.db)
        proposal = await proposals.of_run(run_id, lock=True)
        if proposal is None or proposal.status != "applied":
            await end_run(self.db, run_id, "cancelled")
        if proposal and proposal.status == "pending":
            await proposals.decide(proposal.id, "rejected")
        await self.db.commit()
        return await self.get(user_id, run_id)

    async def usage(self, user_id: uuid.UUID) -> AIUsageOut:
        """Say how much of today's allowance is left, and when the AI services answer again if they are used up."""
        now = datetime.now(UTC)
        ready = self.ai.ready(Task.WRITE)
        return AIUsageOut(
            ready=ready,
            used=await AllowanceRepository(self.db).used(user_id, now.date()),
            limit=self.ai.config.runs_per_user_per_day,
            resets_at=next_day(now),
            again_at=await self.ai.again_at(Task.WRITE) if ready else None,
        )

    async def list_proposals(
        self, user_id: uuid.UUID, filters: ProposalFilters
    ) -> tuple[list[ProposalOut], str | None]:
        """List suggestions, newest first, with the cursor of the next page. Raises InvalidInputError for a bad one."""
        return await self.proposals.list_page(user_id, filters)

    async def approve(self, user_id: uuid.UUID, proposal_id: uuid.UUID, body: Approval) -> ProposalOut:
        """Apply a suggestion once and let its run finish. Raises the errors of ProposalService.approve."""
        decided = await self.proposals.approve(user_id, proposal_id, body)
        self.runner.decided(decided.run_id, decided.status)
        return decided

    async def reject(self, user_id: uuid.UUID, proposal_id: uuid.UUID) -> ProposalOut:
        """Turn a suggestion down and let its run finish. Raises NotFoundError, and ProposalClosedError if applied."""
        decided = await self.proposals.reject(user_id, proposal_id)
        if decided.status == "rejected":
            self.runner.decided(decided.run_id, decided.status)
        return decided


def show_run(run: AgentRun, proposal: AgentProposal | None, application: Application | None) -> RunOut:
    """A stored run as the browser gets it. Counts of tokens and model names stay on the server."""
    values = {name: getattr(run, name) for name in RunOut.model_fields if name not in {"result", "proposal", "error"}}
    stored, error = run.result, None
    if run.error_code:
        error = RunError(code=run.error_code, **{name: (stored or {}).get(name) for name in ("message", "again_at")})
        stored = None
    shown = show(proposal, application) if proposal else None
    return RunOut.model_validate({**values, "result": stored, "proposal": shown, "error": error})
