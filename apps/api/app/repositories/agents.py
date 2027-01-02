import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, and_, case, delete, func, or_, select, text, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AgentProposal, AgentRun, Application

WORKING = ("queued", "running")
OPEN = (*WORKING, "waiting")
ENDED = ("succeeded", "failed", "cancelled")

RunRow = tuple[AgentRun, AgentProposal | None, Application | None]
ProposalRow = tuple[AgentProposal, Application | None]


class RunRepository:
    """Runs of the agents. Every change names the status it expects, so a late writer cannot undo a cancel."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def lock(self, user_id: uuid.UUID) -> None:
        """Two starts at once wait for each other, so the limit of runs holds."""
        await self.db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"runs:{user_id}", 0))))

    async def add(self, user_id: uuid.UUID, values: dict[str, Any]) -> AgentRun:
        run = AgentRun(user_id=user_id, **values)
        self.db.add(run)
        await self.db.flush()
        await self.db.refresh(run)
        return run

    async def get(self, user_id: uuid.UUID, run_id: uuid.UUID) -> RunRow | None:
        found = await self.db.execute(self._rows(user_id).where(AgentRun.id == run_id))
        row = found.one_or_none()
        return (row[0], row[1], row[2]) if row else None

    async def page(
        self, user_id: uuid.UUID, filters: dict[str, Any], after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[RunRow]:
        """Runs, newest first."""
        query = self._rows(user_id).order_by(AgentRun.created_at.desc(), AgentRun.id.desc()).limit(limit)
        for name in ("agent", "application_id", "job_id", "question_id"):
            if filters[name]:
                query = query.where(getattr(AgentRun, name) == filters[name])
        if after:
            query = query.where(tuple_(AgentRun.created_at, AgentRun.id) < after)
        return [(r[0], r[1], r[2]) for r in await self.db.execute(query)]

    @staticmethod
    def _rows(user_id: uuid.UUID) -> Any:
        return (
            select(AgentRun, AgentProposal, Application)
            .outerjoin(AgentProposal, AgentProposal.run_id == AgentRun.id)
            .outerjoin(
                Application,
                and_(Application.id == AgentProposal.application_id, Application.deleted_at.is_(None)),
            )
            .where(AgentRun.user_id == user_id)
            .execution_options(populate_existing=True)
        )

    async def working(self, user_id: uuid.UUID) -> list[AgentRun]:
        """Runs that use the computer right now. One that waits for the person does not."""
        query = select(AgentRun).where(AgentRun.user_id == user_id, AgentRun.status.in_(WORKING))
        return list(await self.db.scalars(query.order_by(AgentRun.created_at)))

    async def open_ids(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        query = select(AgentRun.id).where(AgentRun.user_id == user_id, AgentRun.status.in_(OPEN))
        return list(await self.db.scalars(query))

    # region: claim
    async def claim(self, run_id: uuid.UUID, now: datetime, lost_before: datetime) -> AgentRun | None:
        """Take a run to work on it. None when it ended, or when a living process already works on it."""
        free = or_(
            AgentRun.status.in_(("queued", "waiting")),
            and_(AgentRun.status == "running", AgentRun.heartbeat_at < lost_before),
        )
        tries = case((AgentRun.status == "waiting", AgentRun.attempts), else_=AgentRun.attempts + 1)
        claimed: AgentRun | None = await self.db.scalar(
            update(AgentRun)
            .where(AgentRun.id == run_id, free)
            .values(status="running", heartbeat_at=now, attempts=tries)
            .returning(AgentRun)
        )
        return claimed

    # endregion: claim

    async def working_on(self, run_id: uuid.UUID, values: dict[str, Any]) -> bool:
        """Write down what a run does. False when the run is no longer queued or running, so it must stop."""
        found = await self.db.scalar(
            update(AgentRun)
            .where(AgentRun.id == run_id, AgentRun.status.in_(WORKING))
            .values(**values)
            .returning(AgentRun.id)
        )
        return found is not None

    async def add_up(self, run_id: uuid.UUID, *, calls: int = 0, input_tokens: int = 0, output_tokens: int = 0) -> None:
        """Count what a run has used."""
        await self.db.execute(
            update(AgentRun)
            .where(AgentRun.id == run_id)
            .values(
                llm_calls=AgentRun.llm_calls + calls,
                input_tokens=AgentRun.input_tokens + input_tokens,
                output_tokens=AgentRun.output_tokens + output_tokens,
            )
        )

    async def add_answer(self, run_id: uuid.UUID, version: str, model: str, *, weaker: bool) -> None:
        """Remember which prompt and model answered. A run can use several of both."""

        def joined(column: Any, name: str, most: int) -> Any:
            return case(
                (column.is_(None), name),
                (func.strpos(column, name) > 0, column),
                else_=func.left(column + ", " + name, most),
            )

        await self.db.execute(
            update(AgentRun)
            .where(AgentRun.id == run_id)
            .values(
                prompt_version=joined(AgentRun.prompt_version, version, 100),
                model=joined(AgentRun.model, model, 300),
                used_backup=AgentRun.used_backup | weaker,
            )
        )

    async def end(self, run_id: uuid.UUID, status: str, values: dict[str, Any] | None = None) -> AgentRun | None:
        """Close a run that is still open. None when it was closed before, which stays as it is."""
        ended: AgentRun | None = await self.db.scalar(
            update(AgentRun)
            .where(AgentRun.id == run_id, AgentRun.status.in_(OPEN))
            .values(status=status, progress=None, **(values or {}))
            .returning(AgentRun)
            .execution_options(populate_existing=True)
        )
        return ended

    async def lost(self, lost_before: datetime, limit: int = 50) -> list[uuid.UUID]:
        """Runs whose process died, and runs that still wait although the person has decided."""
        query = (
            select(AgentRun.id)
            .outerjoin(AgentProposal, AgentProposal.run_id == AgentRun.id)
            .where(
                AgentRun.heartbeat_at < lost_before,
                or_(
                    AgentRun.status.in_(WORKING),
                    and_(AgentRun.status == "waiting", AgentProposal.status.in_(("applied", "rejected"))),
                ),
            )
            .order_by(AgentRun.created_at)
            .limit(limit)
        )
        return list(await self.db.scalars(query))

    async def delete_old(self, before: datetime) -> int:
        """Ended runs with their proposals and stored state."""
        gone = await self.db.scalars(
            delete(AgentRun).where(AgentRun.status.in_(ENDED), AgentRun.updated_at < before).returning(AgentRun.id)
        )
        return len(gone.all())

    async def delete_stray_state(self) -> int:
        """Stored state without an open run. A process that was cancelled in mid-write can leave some behind."""
        total = 0
        for table in ("checkpoint_writes", "checkpoint_blobs", "checkpoints"):
            stray = await self.db.execute(
                text(
                    f"DELETE FROM {table} c WHERE NOT EXISTS (SELECT 1 FROM agent_runs r "  # noqa: S608 - fixed names
                    "WHERE r.id::text = c.thread_id AND r.status IN ('queued', 'running', 'waiting'))"
                )
            )
            total += stray.rowcount  # type: ignore[attr-defined]
        return total


class ProposalRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(self, user_id: uuid.UUID, run_id: uuid.UUID, values: dict[str, Any]) -> AgentProposal:
        """Store the proposal of a run. A step that runs again gets the first one back."""
        await self.db.execute(
            insert(AgentProposal)
            .values(id=uuid.uuid4(), user_id=user_id, run_id=run_id, status="pending", **values)
            .on_conflict_do_nothing(index_elements=["run_id"])
        )
        stored = await self.db.execute(select(AgentProposal).where(AgentProposal.run_id == run_id))
        return stored.scalar_one()

    async def of_run(self, run_id: uuid.UUID, *, lock: bool = False) -> AgentProposal | None:
        """The proposal of a run. With `lock`, a decision about it is finished first, or waits for this one."""
        query = select(AgentProposal).where(AgentProposal.run_id == run_id)
        if lock:
            query = query.with_for_update()
        found: AgentProposal | None = await self.db.scalar(query.execution_options(populate_existing=True))
        return found

    async def get(self, user_id: uuid.UUID, proposal_id: uuid.UUID, *, lock: bool = False) -> AgentProposal | None:
        """One proposal. With `lock`, a second approval waits here until the first one is saved."""
        query = select(AgentProposal).where(AgentProposal.user_id == user_id, AgentProposal.id == proposal_id)
        if lock:
            query = query.with_for_update()
        found: AgentProposal | None = await self.db.scalar(query.execution_options(populate_existing=True))
        return found

    async def page(
        self,
        user_id: uuid.UUID,
        status: str | None,
        application_id: uuid.UUID | None,
        open_since: datetime,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[ProposalRow]:
        """Proposals with their application, newest first. A pending one from before `open_since` has expired."""
        query = (
            select(AgentProposal, Application)
            .outerjoin(
                Application, and_(Application.id == AgentProposal.application_id, Application.deleted_at.is_(None))
            )
            .where(AgentProposal.user_id == user_id)
            .order_by(AgentProposal.created_at.desc(), AgentProposal.id.desc())
            .limit(limit)
        )
        too_old = and_(AgentProposal.status == "pending", AgentProposal.created_at < open_since)
        if status == "expired":
            query = query.where(or_(AgentProposal.status == status, too_old))
        elif status:
            query = query.where(AgentProposal.status == status, ~too_old)
        if application_id:
            query = query.where(AgentProposal.application_id == application_id)
        if after:
            query = query.where(tuple_(AgentProposal.created_at, AgentProposal.id) < after)
        return [(r[0], r[1]) for r in await self.db.execute(query)]

    async def decide(self, proposal_id: uuid.UUID, status: str, **values: Any) -> AgentProposal:
        decided = await self.db.execute(
            update(AgentProposal)
            .where(AgentProposal.id == proposal_id, AgentProposal.status == "pending")
            .values(status=status, decided_at=func.now(), **values)
            .returning(AgentProposal)
            .execution_options(populate_existing=True)
        )
        return decided.scalar_one()

    async def expire(
        self,
        *,
        ids: Sequence[uuid.UUID] = (),
        application_id: uuid.UUID | None = None,
        before: datetime | None = None,
    ) -> int:
        """End proposals that can no longer be applied, and the runs that waited for them."""
        which: ColumnElement[bool] = AgentProposal.id.in_(ids)
        if application_id:
            which = AgentProposal.application_id == application_id
        elif before:
            which = AgentProposal.created_at < before
        runs = await self.db.scalars(
            update(AgentProposal)
            .where(AgentProposal.status == "pending", which)
            .values(status="expired", decided_at=func.now())
            .returning(AgentProposal.run_id)
        )
        run_ids = list(runs)
        if run_ids:
            await self.db.execute(
                update(AgentRun)
                .where(AgentRun.id.in_(run_ids), AgentRun.status == "waiting")
                .values(status="cancelled", progress=None)
            )
        return len(run_ids)
