"""Runs the agents inside this process: two at a time, with limits, and with their state in Postgres."""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from functools import cached_property, partial
from typing import Any

import structlog
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from app.agents.context import MAX_CALLS, MAX_SECONDS, RunContext
from app.agents.graphs import email, interview, match, supervisor, tailor
from app.ai.router import AIProvider, Budget
from app.core.db import make_state_pool
from app.core.errors import AILimitError, AIUnavailableError, DomainError
from app.services.bundle import OpenServices
from app.services.runs import LOST_AFTER, Claim, RunStore

log = structlog.get_logger()

GRAPHS: dict[str, Callable[[], StateGraph[Any, RunContext, Any, Any]]] = {
    "match": match.build,
    "tailor": tailor.build,
    "email": email.build,
    "interview": interview.build,
    "assistant": supervisor.build,
}
SLOTS = 2
BEAT_SECONDS = 10.0
MAX_TRIES = 3
# After a decision only code runs, so it gets a little time even when the run has used all of its own.
LAST_SECONDS = 20.0
# Questions to a model end this long before the run does, so the steps that are finished can still be shown.
WRAP_UP_SECONDS = 5.0
# Supersteps of one graph. The limit of 6 steps is kept in the state, because this one starts again after a pause.
RECURSION_LIMIT = 12


class Clock:
    """How long a run has worked, over all its tries. Waiting for a free place does not count."""

    def __init__(self) -> None:
        self.before_ms, self.started = 0, 0.0

    def start(self, before_ms: int) -> None:
        """Begin to count, after what earlier tries have used."""
        self.before_ms, self.started = before_ms, time.monotonic()

    def spent(self) -> int | None:
        """Milliseconds of work, or None before it has begun."""
        return self.before_ms + round(1000 * (time.monotonic() - self.started)) if self.started else None


class RunStoppedError(Exception):
    """Someone ended the run, such as the person who cancelled it."""


class InterruptedRunError(DomainError):
    code = "interrupted"

    def __init__(self) -> None:
        super().__init__("The server restarted before this was finished. Nothing was changed. Please start again.")


@asynccontextmanager
async def open_state(database_url: str) -> AsyncIterator[AsyncPostgresSaver]:
    """Where graphs keep their state. Only plain data is loaded back, so a changed row can never run code."""
    pool = make_state_pool(database_url)
    await pool.open()
    try:
        saver = AsyncPostgresSaver(pool, serde=JsonPlusSerializer(allowed_msgpack_modules=None))
        # Neon's pooler gives every transaction another connection, which a pipeline does not expect.
        saver.supports_pipeline = False
        yield saver
    finally:
        await pool.close()


class AgentRunner:
    """Starts, pauses, resumes and stops runs. The database knows their status, so any process can take one over."""

    def __init__(
        self,
        store: RunStore,
        ai: AIProvider,
        services: OpenServices,
        saver: BaseCheckpointSaver[Any],
        *,
        beat_seconds: float = BEAT_SECONDS,
    ) -> None:
        self.store, self.ai, self.services, self.saver = store, ai, services, saver
        self.beat_seconds = beat_seconds
        self.slots = asyncio.Semaphore(SLOTS)
        self.tasks: dict[uuid.UUID, asyncio.Task[None]] = {}

    @cached_property
    def graphs(self) -> dict[str, CompiledStateGraph[Any, RunContext, Any, Any]]:
        """Compiled when the first run needs them."""
        return {name: build().compile(checkpointer=self.saver) for name, build in GRAPHS.items()}

    def start(self, run_id: uuid.UUID) -> None:
        """Begin a run, or go on after the last finished step when another process left it behind. Returns at once."""
        if run_id not in self.tasks:
            self._spawn(run_id, None)

    def decided(self, run_id: uuid.UUID, decision: str) -> None:
        """Go on with a run that waited for the person."""
        self._spawn(run_id, Command(resume=decision))

    async def cancel(self, run_id: uuid.UUID) -> None:
        """Stop the work on a run in this process, and wait until it has stopped."""
        if task := self.tasks.get(run_id):
            task.cancel()
            await asyncio.wait([task])

    async def recover(self, pauses: Sequence[float] = (0.0, LOST_AFTER.total_seconds() + 5)) -> None:
        """Take over lost runs: now, and again when the last sign of life of an earlier process is old enough."""
        for pause in pauses:
            await asyncio.sleep(pause)
            try:
                for run_id in await self.store.lost():
                    self.start(run_id)
            except Exception as error:
                log.warning("run recovery failed", error_type=type(error).__name__)

    async def idle(self) -> None:
        """Wait until nothing runs."""
        while self.tasks:
            await asyncio.wait(list(self.tasks.values()))

    async def close(self) -> None:
        """Stop all work without ending the runs, so the next process can go on with them."""
        for task in list(self.tasks.values()):
            task.cancel()
        await self.idle()

    def _spawn(self, run_id: uuid.UUID, given: Command[Any] | None) -> None:
        task = asyncio.create_task(self._work(run_id, given, self.tasks.get(run_id)), name=f"run-{run_id}")
        self.tasks[run_id] = task

        def forget(done: asyncio.Task[None]) -> None:
            if self.tasks.get(run_id) is done:
                del self.tasks[run_id]

        task.add_done_callback(forget)

    async def _work(self, run_id: uuid.UUID, given: Command[Any] | None, before: asyncio.Task[None] | None) -> None:
        if before:
            await asyncio.wait([before])
        clock = Clock()
        beating = asyncio.create_task(self._beat(run_id, asyncio.current_task(), clock))
        try:
            async with self.slots:
                if claim := await self.store.claim(run_id):
                    clock.start(claim.latency_ms)
                    await self._run(claim, given, clock)
        except Exception as error:
            # The run keeps its status, so it is found again as a lost one. The message may hold text, so only its type.
            log.warning("run crashed", run_id=str(run_id), error_type=type(error).__name__)
        finally:
            beating.cancel()

    async def _beat(self, run_id: uuid.UUID, work: asyncio.Task[None] | None, clock: Clock) -> None:
        while True:
            await asyncio.sleep(self.beat_seconds)
            try:
                alive = await self.store.beat(run_id, clock.spent())
            except Exception as error:
                log.warning("heartbeat failed", run_id=str(run_id), error_type=type(error).__name__)
                continue
            if not alive and work:
                work.cancel()

    # region: run
    async def _run(self, claim: Claim, given: Command[Any] | None, clock: Clock) -> None:
        run_id = claim.run_id
        try:
            result = await self._through_graph(claim, given, clock)
            if result is None:
                return
            status, values = "succeeded", {"result": result}
        except RunStoppedError:
            return
        except TimeoutError:
            error = AILimitError("This took too long, so it was stopped. Nothing was changed. Please try again.")
            status, values = "failed", _problem(error)
        except DomainError as error:
            status, values = "failed", _problem(error)
        except Exception as error:
            log.error("run failed", run_id=str(run_id), agent=claim.agent, error_type=type(error).__name__)
            unknown = DomainError("Something went wrong on our side. Nothing was changed. Please try again.")
            status, values = "failed", _problem(unknown)
        await self.store.end(run_id, status, {**values, "latency_ms": clock.spent()})

    # endregion: run

    async def _through_graph(self, claim: Claim, decided: Command[Any] | None, clock: Clock) -> dict[str, Any] | None:
        """Run the graph to its end, or to the next pause. None when it now waits for the person."""
        graph, run_id = self.graphs[claim.agent], claim.run_id
        config: RunnableConfig = {"configurable": {"thread_id": str(run_id)}, "recursion_limit": RECURSION_LIMIT}
        given: dict[str, Any] | Command[Any] | None = decided
        if given is None:
            state = await graph.aget_state(config)
            if claim.attempts > MAX_TRIES:
                raise InterruptedRunError
            if not state.values:
                # It has not begun yet, here or in a process that stopped before the first step.
                if claim.request is None:
                    raise InterruptedRunError
                given = {"request": claim.request, "steps": 0}
            elif not state.next:
                finished: dict[str, Any] = state.values["result"]
                return finished
            elif decision := await self.store.decision(run_id):
                given = Command(resume=decision)
        left = MAX_SECONDS - claim.latency_ms / 1000

        async def on_step(number: int, label: str) -> None:
            if not await self.store.on_step(run_id, number, label, clock.spent() or 0):
                raise RunStoppedError

        async def on_answer(version: str, model: str, weaker: bool) -> None:
            await self.store.on_answer(run_id, version, model, weaker=weaker)

        context = RunContext(
            run_id=run_id,
            user_id=claim.user_id,
            ai=self.ai,
            budget=Budget(
                calls=max(0, MAX_CALLS - claim.llm_calls),
                seconds=left - WRAP_UP_SECONDS,
                spend=partial(self.store.on_call, run_id),
                record=partial(self.store.on_reply, run_id),
            ),
            services=self.services,
            on_step=on_step,
            on_answer=on_answer,
        )
        async with asyncio.timeout(max(left, LAST_SECONDS if isinstance(given, Command) else 0)):
            while True:
                output = await graph.ainvoke(given, config, context=context, durability="sync", version="v2")
                if not output.interrupts:
                    result: dict[str, Any] = output.value["result"]
                    return result
                early = await self.store.wait(run_id, clock.spent() or 0)
                if early is None:
                    return None
                given = Command(resume=early)


def _problem(error: DomainError) -> dict[str, Any]:
    again_at = error.again_at if isinstance(error, AIUnavailableError) else None
    shown = {"kind": "error", "message": error.message, "again_at": again_at.isoformat() if again_at else None}
    return {"error_code": error.code, "result": shown}
