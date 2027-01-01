"""Show each AI provider, and what is left of its free amount today: python -m app.jobs.ai_status

For the person who runs the server: it needs the database address, and it never prints a key.
"""

import asyncio
from datetime import datetime

import httpx

from app.ai.config import Task
from app.ai.embeddings import Embedder
from app.ai.quotas import ModelState, tomorrow, utc_now
from app.ai.router import AIProvider
from app.ai.setup import make_ai
from app.core.config import get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.loop import new_event_loop
from app.services.vectors import VectorService


def left(used: int, limit: int | None) -> str:
    return f"{max(0, limit - used):,} of {limit:,}" if limit is not None else "no limit"


def state_of(state: ModelState, *, ready: bool) -> str:
    if not ready:
        return "no key"
    if state.paused_until:
        return f"paused until {state.paused_until:%H:%M} UTC"
    return "used up" if state.used_up else "ready"


def table(ai: AIProvider, embedder: Embedder, states: list[ModelState], now: datetime) -> str:
    """One line per model, then one line per kind of work."""
    lines = [f"{'model':<36}{'state':<24}{'requests left':<18}{'tokens left':<22}{'neurons left'}"]
    for state in states:
        limits = state.model.limits
        ready = embedder.ready if state.model is embedder.model else state.model.provider in ai.providers
        lines.append(
            f"{state.model.name:<36}{state_of(state, ready=ready):<24}"
            f"{left(state.requests, limits.requests_per_day):<18}{left(state.tokens, limits.tokens_per_day):<22}"
            f"{left(state.neurons, state.neurons_limit)}"
        )
    lines += ["", f"Free amounts start again at 00:00 UTC, in {(tomorrow(now) - now).seconds // 3600} hours.", ""]
    for task in Task:
        names = [ai.config.models[choice.use].name for choice in ai.choices(task, ai.config.tasks[task].privacy)]
        lines.append(f"{task.value:<18}{' -> '.join(names) or 'not set up, done by hand or by rules in code'}")
    return "\n".join(lines)


async def main() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url.get_secret_value(), settings.db_pool_size)
    try:
        async with httpx.AsyncClient() as http:
            ai, embedder = make_ai(settings, http, make_sessionmaker(engine))
            now = utc_now()
            print(table(ai, embedder, await ai.quotas.report(now), now))
            async with make_sessionmaker(engine)() as db:
                print(f"\n{await VectorService(db, embedder).waiting():,} listings wait for a vector.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    with asyncio.Runner(loop_factory=new_event_loop) as runner:
        runner.run(main())
