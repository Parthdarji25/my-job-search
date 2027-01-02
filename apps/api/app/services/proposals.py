"""Changes that AI suggests. The person decides, and a change is applied once or not at all."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.core.paging import decode_cursor, encode_cursor
from app.models import AgentProposal, Application
from app.repositories.agents import ProposalRepository
from app.repositories.applications import ApplicationRepository
from app.schemas.agents import (
    ApplicationRef,
    Approval,
    ApproveAnswer,
    ApproveTailored,
    ApproveTopic,
    ApproveTrackerChange,
    BetterAnswer,
    ProposalFilters,
    ProposalOut,
    QuestionTopic,
    Suggestion,
    TailoredResume,
)
from app.schemas.applications import ApplicationUpdate, StageChange
from app.schemas.interviews import QuestionUpdate
from app.schemas.tasks import TaskCreate
from app.services.applications import ApplicationService
from app.services.interviews import InterviewService
from app.services.reminders import ReminderService
from app.services.resumes import LineChange, ResumeService

OPEN_FOR = timedelta(days=7)
SUGGESTION: TypeAdapter[Suggestion] = TypeAdapter(Suggestion)
ASSISTANT = "assistant"


class ProposalClosedError(ConflictError):
    code = "proposal_closed"


class ProposalService:
    """Owns suggestions of the agents: storing them, and applying what the person approved."""

    def __init__(self, db: AsyncSession) -> None:
        self.db, self.repo, self.applications = db, ProposalRepository(db), ApplicationRepository(db)

    async def propose(
        self, user_id: uuid.UUID, run_id: uuid.UUID, suggestion: Suggestion, application_id: uuid.UUID | None
    ) -> uuid.UUID:
        """Store what a run suggests, without changing anything else.

        Rules: a run has one proposal, so a step that runs again after a restart gets the first one back. Raises
        NotFoundError when the application was deleted while the agent was working.
        """
        version = None
        if application_id:
            application = await self.applications.get(user_id, application_id)
            if application is None:
                raise NotFoundError("That application was deleted while the AI was working.")
            version = application.version
        values = {
            "kind": suggestion.kind,
            "payload": suggestion.model_dump(mode="json"),
            "application_id": application_id,
            "application_version": version,
        }
        stored = await self.repo.add(user_id, run_id, values)
        await self.db.commit()
        return stored.id

    async def list_page(self, user_id: uuid.UUID, filters: ProposalFilters) -> tuple[list[ProposalOut], str | None]:
        """List suggestions, newest first, with the cursor of the next page. Raises InvalidInputError for a bad one."""
        rows = await self.repo.page(
            user_id,
            filters.status,
            filters.application_id,
            datetime.now(UTC) - OPEN_FOR,
            decode_cursor(filters.cursor),
            filters.limit + 1,
        )
        more, rows = len(rows) > filters.limit, rows[: filters.limit]
        last = rows[-1][0] if more else None
        return [show(*row) for row in rows], encode_cursor(last.created_at, last.id) if last else None

    # region: approve
    async def approve(self, user_id: uuid.UUID, proposal_id: uuid.UUID, body: Approval) -> ProposalOut:
        """Apply what the person approved, which may differ from what was suggested.

        Rules: everything is saved in one transaction, or nothing; a second approval waits for the first one and then
        changes nothing. Raises NotFoundError, ProposalClosedError when it was rejected, is older than 7 days or its
        application is gone, VersionConflictError when the application changed after the person saw it, and
        InvalidInputError when the approval does not fit the suggestion.
        """
        proposal = await self.repo.get(user_id, proposal_id, lock=True)
        if proposal is None:
            raise NotFoundError("That suggestion was not found.")
        if proposal.status != "applied":
            await self._check_open(user_id, proposal)
            if body.kind != proposal.kind:
                raise InvalidInputError("This approval does not fit the suggestion.")
            async with self._as_one() as db:
                application_id = await self._apply(db, user_id, proposal, body)
            proposal = await self.repo.decide(proposal.id, "applied", application_id=application_id)
            await self.db.commit()
        return await self._out(user_id, proposal)

    # endregion: approve

    async def reject(self, user_id: uuid.UUID, proposal_id: uuid.UUID) -> ProposalOut:
        """Turn a suggestion down. Nothing changes. Raises NotFoundError, and ProposalClosedError after approval."""
        proposal = await self.repo.get(user_id, proposal_id, lock=True)
        if proposal is None:
            raise NotFoundError("That suggestion was not found.")
        if proposal.status == "applied":
            raise ProposalClosedError("You already approved this suggestion.")
        if proposal.status == "pending":
            proposal = await self.repo.decide(proposal.id, "rejected")
            await self.db.commit()
        return await self._out(user_id, proposal)

    async def expire_old(self) -> int:
        """End suggestions that nobody decided about for 7 days, for every user. Returns how many."""
        ended = await self.repo.expire(before=datetime.now(UTC) - OPEN_FOR)
        await self.db.commit()
        return ended

    async def _check_open(self, user_id: uuid.UUID, proposal: AgentProposal) -> None:
        if proposal.status == "rejected":
            raise ProposalClosedError("You already rejected this suggestion. Ask the AI again if you need it.")
        gone = proposal.application_id and not await self.applications.get(user_id, proposal.application_id)
        if gone or proposal.status == "expired" or proposal.created_at < datetime.now(UTC) - OPEN_FOR:
            await self.repo.expire(ids=[proposal.id])
            await self.db.commit()
            reason = "its application was deleted" if gone else "it was open for more than 7 days"
            raise ProposalClosedError(f"This suggestion can no longer be used, because {reason}. Ask the AI again.")

    @asynccontextmanager
    async def _as_one(self) -> AsyncIterator[AsyncSession]:
        """A session for several services that save on their own. It all counts only when this service commits."""
        connection = await self.db.connection()
        async with AsyncSession(connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as db:
            yield db

    async def _apply(
        self, db: AsyncSession, user_id: uuid.UUID, proposal: AgentProposal, body: Approval
    ) -> uuid.UUID | None:
        suggestion = SUGGESTION.validate_python(proposal.payload)
        if isinstance(body, ApproveTrackerChange):
            await self._change_tracker(db, user_id, body)
            return body.application_id
        if isinstance(body, ApproveTailored) and isinstance(suggestion, TailoredResume) and proposal.application_id:
            await self._tailor(db, user_id, proposal.application_id, suggestion, body)
        elif isinstance(body, ApproveAnswer) and isinstance(suggestion, BetterAnswer):
            update = QuestionUpdate(better_answer=body.text)
            await InterviewService(db).update_question(user_id, suggestion.question_id, update)
        elif isinstance(body, ApproveTopic) and isinstance(suggestion, QuestionTopic):
            await InterviewService(db).update_question(
                user_id, suggestion.question_id, QuestionUpdate(topic=body.topic)
            )
        return proposal.application_id

    @staticmethod
    async def _change_tracker(db: AsyncSession, user_id: uuid.UUID, body: ApproveTrackerChange) -> None:
        if body.stage:
            change = StageChange(version=body.version, stage=body.stage, applied_at=body.applied_at)
            await ApplicationService(db).change_stage(user_id, body.application_id, change, actor=ASSISTANT)
        if body.interview:
            await InterviewService(db).add_round(user_id, body.application_id, body.interview)
        if body.task:
            task = TaskCreate(**body.task.model_dump(), application_id=body.application_id)
            await ReminderService(db).create_task(user_id, task)

    @staticmethod
    async def _tailor(
        db: AsyncSession,
        user_id: uuid.UUID,
        application_id: uuid.UUID,
        suggestion: TailoredResume,
        body: ApproveTailored,
    ) -> None:
        if {change.line_id for change in body.changes} - {change.line_id for change in suggestion.changes}:
            raise InvalidInputError("This approval does not fit the suggestion.")
        values: dict[str, object] = {}
        if body.changes:
            resumes = ResumeService(db)
            base = await resumes.choose(user_id, suggestion.resume_id)
            changes = [LineChange(change.line_id, change.text) for change in body.changes]
            values["resume_version_id"] = (await resumes.add_tailored(user_id, base, body.name, changes)).id
            await db.commit()
        if body.letter:
            values["cover_letter"] = body.letter
        update = ApplicationUpdate.model_validate({"version": body.version, **values})
        await ApplicationService(db).update(user_id, application_id, update, actor=ASSISTANT)

    async def _out(self, user_id: uuid.UUID, proposal: AgentProposal) -> ProposalOut:
        application_id = proposal.application_id
        return show(proposal, await self.applications.get(user_id, application_id) if application_id else None)


def show(proposal: AgentProposal, application: Application | None) -> ProposalOut:
    """A stored proposal as the browser gets it, next to the application as it is now."""
    expires_at = proposal.created_at + OPEN_FOR
    late = proposal.status == "pending" and expires_at < datetime.now(UTC)
    return ProposalOut.model_validate(
        {
            "id": proposal.id,
            "run_id": proposal.run_id,
            "status": "expired" if late else proposal.status,
            "suggestion": proposal.payload,
            "application": ApplicationRef.model_validate(application) if application else None,
            "changed_since": bool(
                proposal.status == "pending" and application and application.version != proposal.application_version
            ),
            "created_at": proposal.created_at,
            "expires_at": expires_at,
            "decided_at": proposal.decided_at,
        }
    )
