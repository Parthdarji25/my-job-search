"""The only tool that stores something: a suggestion, which changes nothing until the person approves it."""

import uuid

from langgraph.types import interrupt

from app.agents.context import RunContext, Update
from app.schemas.agents import DecidedResult, Suggestion


# region: propose
async def propose_update(ctx: RunContext, suggestion: Suggestion, application_id: str | None) -> str:
    """Store a suggestion, then pause until the person decides. Returns their decision: "applied" or "rejected".

    The pause ends the process's work on this run. After the decision the step runs again from its start, and storing
    the suggestion a second time gives back the first one.
    """
    async with ctx.services() as services:
        target = uuid.UUID(application_id) if application_id else None
        proposal_id = await services.proposals.propose(ctx.user_id, ctx.run_id, suggestion, target)
    return str(interrupt({"proposal_id": str(proposal_id)}))


# endregion: propose


async def ask_person(ctx: RunContext, suggestion: Suggestion, application_id: str | None) -> Update:
    """The last step of every agent that suggests a change."""
    decision = await propose_update(ctx, suggestion, application_id)
    return {"result": DecidedResult.model_validate({"status": decision}).model_dump(mode="json")}
