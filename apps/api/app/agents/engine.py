"""The part of the runner that needs LangGraph: our graphs, and where they keep their state.

Loading it takes more than a second of processor time, and the free server has a tenth of a processor. So the app
starts without this module, and `load_engine` in runner.py gets it later.
"""

from collections.abc import Callable
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import StateGraph
from langgraph.types import Command

from app.agents.context import RunContext
from app.agents.graphs import email, interview, match, supervisor, tailor
from app.core.db import StatePool

GRAPHS: dict[str, Callable[[], StateGraph[Any, RunContext, Any, Any]]] = {
    "match": match.build,
    "tailor": tailor.build,
    "email": email.build,
    "interview": interview.build,
    "assistant": supervisor.build,
}


class Engine:
    """The graphs, ready to run."""

    def __init__(self, saver: BaseCheckpointSaver[Any]) -> None:
        self.graphs = {name: build().compile(checkpointer=saver) for name, build in GRAPHS.items()}

    @staticmethod
    def answer(decision: str) -> Command[Any]:
        """What a graph gets that waits for the person."""
        return Command(resume=decision)


def postgres_saver(pool: StatePool) -> AsyncPostgresSaver:
    """Where graphs keep their state. Only plain data is loaded back, so a changed row can never run code."""
    saver = AsyncPostgresSaver(pool, serde=JsonPlusSerializer(allowed_msgpack_modules=None))
    # Neon's pooler gives every transaction another connection, which a pipeline does not expect.
    saver.supports_pipeline = False
    return saver
