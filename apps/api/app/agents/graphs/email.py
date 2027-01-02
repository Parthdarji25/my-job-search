"""Reads a pasted email and suggests a stage, an interview and a task. Keyword rules help out without AI."""

from datetime import UTC, date, datetime
from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.agents.context import TAGS, RunContext, Update
from app.agents.guardrails.email import SPEAKS_TO_AI, check_email, plan_change, read_by_rules
from app.agents.guardrails.untrusted import CONTROL, block, gives_orders, mostly_latin
from app.agents.schemas.email import EmailFacts, EmailReading
from app.agents.state import EmailState, RunState
from app.agents.step import step
from app.agents.tools.applications import find_application, get_application
from app.agents.tools.person import hide_details
from app.agents.tools.proposals import ask_person
from app.ai.config import Task
from app.ai.tokens import count, fit
from app.core.errors import AIAnswerError, AIUnavailableError, InvalidInputError
from app.schemas.agents import ApplicationRef, TrackerChange

PROMPT = "email/v1"
NOT_SUPPORTED = (
    "This email is not in English, and no AI can read it right now. Change the application by hand, or try again later."
)


@step("Reading the email")
async def read(state: EmailState, ctx: RunContext) -> Update:
    request = state["request"]
    today, home = date.fromisoformat(request["today"]), request["timezone"]
    # Mail programs hide characters without a width in an email. No model sees them, so no quote has them.
    (text,) = await hide_details(ctx, [CONTROL.sub("", request["text"])])
    head = f"Today is {today:%A}, {today.isoformat()}. The person's timezone is {home}."
    room = ctx.room(Task.CLASSIFY, PROMPT, EmailReading) - count(head) - TAGS
    try:
        reading = await ctx.ask(Task.CLASSIFY, PROMPT, f"{head}\n\n{block('email', fit(text, room))}", EmailReading)
        facts = check_email(reading, text, today, home)
    except (AIUnavailableError, AIAnswerError) as error:
        if not mostly_latin(text):
            raise InvalidInputError(NOT_SUPPORTED) from error
        facts = read_by_rules(text, today, home)
    if gives_orders(text):
        facts.notices.append(SPEAKS_TO_AI)
    return {"reading": facts.model_dump(mode="json")}


@step("Finding the application")
async def find(state: EmailState, ctx: RunContext) -> Update:
    request, facts = state["request"], EmailFacts.model_validate(state["reading"])
    if chosen := request.get("application_id"):
        matches = [ApplicationRef.model_validate(await get_application(ctx, chosen), from_attributes=True)]
    else:
        text = request["text"]
        matches = await find_application(ctx, text, company=facts.company, title=facts.job_title)
        matches = matches or await find_application(ctx, text, title=facts.job_title)
    planned = []
    if len(matches) == 1:
        rounds = (await get_application(ctx, str(matches[0].id))).rounds
        planned = [found.starts_at for found in rounds if found.starts_at]
    plan = plan_change(facts, matches, planned, datetime.now(UTC), request["timezone"])
    name = "suggestion" if isinstance(plan, TrackerChange) else "result"
    return {name: plan.model_dump(mode="json")}


@step("Waiting for your decision")
async def propose(state: EmailState, ctx: RunContext) -> Update:
    change = TrackerChange.model_validate(state["suggestion"])
    return await ask_person(ctx, change, str(change.matches[0].id) if len(change.matches) == 1 else None)


def after_find(state: EmailState) -> Literal["propose", "__end__"]:
    return "propose" if "suggestion" in state else "__end__"


def build() -> StateGraph[EmailState, RunContext, RunState, RunState]:
    graph = StateGraph(EmailState, context_schema=RunContext, input_schema=RunState, output_schema=RunState)
    graph.add_node("read", read)
    graph.add_node("find", find)
    graph.add_node("propose", propose)
    graph.add_edge(START, "read")
    graph.add_edge("read", "find")
    graph.add_conditional_edges("find", after_find, ["propose", END])
    graph.add_edge("propose", END)
    return graph
