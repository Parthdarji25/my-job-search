"""What every step of every graph does: count itself, say what happens, and stop a run that goes too far."""

from collections.abc import Awaitable, Callable

from langgraph.runtime import Runtime

from app.agents.context import MAX_STEPS, RunContext, Update
from app.core.errors import AILimitError


# region: step
def step[S](label: str) -> Callable[[Callable[[S, RunContext], Awaitable[Update]]], Callable[..., Awaitable[Update]]]:
    """Make a graph step: it is counted in the stored state, shown to the person, and stops a run that goes too far."""

    def wrap(work: Callable[[S, RunContext], Awaitable[Update]]) -> Callable[..., Awaitable[Update]]:
        async def counted(state: S, runtime: Runtime[RunContext]) -> Update:
            number = int(state.get("steps", 0)) + 1  # type: ignore[attr-defined]
            if number > MAX_STEPS:
                raise AILimitError("This needed too many steps, so it was stopped. Nothing was changed.")
            await runtime.context.on_step(number, label)
            return {**await work(state, runtime.context), "steps": number}

        return counted

    return wrap


# endregion: step
