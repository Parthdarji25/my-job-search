"""Explains a score that code has already worked out. It only reads."""

from langgraph.graph import END, START, StateGraph

from app.agents.context import RunContext, Update
from app.agents.guardrails.match import check_match, score_facts
from app.agents.guardrails.output import tidy
from app.agents.guardrails.untrusted import block
from app.agents.schemas.match import MatchNotes
from app.agents.state import MatchState, RunState
from app.agents.step import step
from app.agents.texts import job_block, profile_block
from app.agents.tools.jobs import get_job
from app.agents.tools.person import get_profile
from app.ai.config import Task
from app.ai.tokens import count
from app.core.errors import InvalidInputError
from app.schemas.agents import MessageResult
from app.schemas.jobs import Match

PROMPT = "match/v1"


@step("Reading the job and your profile")
async def load(state: MatchState, ctx: RunContext) -> Update:
    request = state["request"]
    job = await get_job(ctx, job_id=request.get("job_id"), application_id=request.get("application_id"))
    if job["match"] is None:
        raise InvalidInputError("Add your skills or the roles you want to your profile first. Then there is a score.")
    return {"job": job, "profile": await get_profile(ctx)}


@step("Comparing the two")
async def explain(state: MatchState, ctx: RunContext) -> Update:
    job = state["job"]
    known = f"{block('facts', score_facts(Match.model_validate(job['match'])))}\n\n{profile_block(state['profile'])}"
    room = ctx.room(Task.EXPLAIN, PROMPT, MatchNotes) - count(known)
    notes = await ctx.ask(Task.EXPLAIN, PROMPT, f"{known}\n\n{job_block(job, room)}", MatchNotes)
    return {"notes": notes.model_dump()}


@step("Checking every point")
async def check(state: MatchState, ctx: RunContext) -> Update:
    notes = MatchNotes.model_validate(state["notes"])
    result = check_match(notes, state["job"], state["profile"])
    if notes.not_enough and not result.strengths and not result.gaps:
        return {"result": MessageResult(text=tidy(notes.not_enough)).model_dump(mode="json")}
    return {"result": result.model_dump(mode="json")}


# region: graph
def build() -> StateGraph[MatchState, RunContext, RunState, RunState]:
    graph = StateGraph(MatchState, context_schema=RunContext, input_schema=RunState, output_schema=RunState)
    graph.add_node("load", load)
    graph.add_node("explain", explain)
    graph.add_node("check", check)
    graph.add_edge(START, "load")
    graph.add_edge("load", "explain")
    graph.add_edge("explain", "check")
    graph.add_edge("check", END)
    return graph


# endregion: graph
