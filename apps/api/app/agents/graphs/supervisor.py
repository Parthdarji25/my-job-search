"""The assistant: answers questions about the tracker, or hands the request on to one of the other agents."""

from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from langgraph.graph import END, START, StateGraph

from app.agents.context import TAGS, RunContext, Update
from app.agents.graphs import email, interview, match, tailor
from app.agents.guardrails.assistant import HELP, check_answer, check_route, route_by_rules
from app.agents.guardrails.untrusted import block
from app.agents.schemas.assistant import Route, TrackerAnswer
from app.agents.state import AssistantState, FoundRow, RunState
from app.agents.step import step
from app.agents.tools.applications import find_application, get_application, search_my_applications
from app.agents.tools.jobs import search_jobs
from app.agents.tools.person import hide_details
from app.ai.config import Task
from app.ai.tokens import count, fit
from app.core.errors import AIAnswerError, AIUnavailableError
from app.schemas.agents import ApplicationRef, AssistantResult, JobRef
from app.schemas.applications import ApplicationFilters, ApplicationSummary
from app.schemas.jobs import JobSearch

ROUTE, ANSWER = "assistant_route/v1", "assistant_answer/v1"
AGENTS: dict[str, dict[str, Any]] = {
    "explain_match": {"agent": "match"},
    "tailor": {"agent": "tailor", "parts": ["resume", "letter"]},
    "prepare": {"agent": "interview", "action": "pack"},
}
MOST_ROWS = 20
Target = Literal["match", "tailor", "email", "interview", "look", "__end__"]


async def _with_chat(ctx: RunContext, request: dict[str, Any], label: str, room: int) -> str:
    """The message after the last turns of the chat, which get at most a third of the room."""
    said = "\n".join(f"{turn['role']}: {turn['text']}" for turn in request.get("history", []))
    turns, text = await hide_details(ctx, [said, request["text"]])
    chat = f"{block('chat', fit(turns, room // 3))}\n\n" if turns else ""
    return f"{chat}{block(label, fit(text, room - count(chat) - TAGS))}"


def _said(text: str, applications: list[ApplicationRef] | None = None, *, by_rules: bool = False) -> Update:
    result = AssistantResult(text=text, applications=applications or [], by_rules=by_rules)
    return {"result": result.model_dump(mode="json")}


# region: route
@step("Understanding your question")
async def route(state: AssistantState, ctx: RunContext) -> Update:
    request, text, by_rules = state["request"], state["request"]["text"], False
    try:
        question = await _with_chat(ctx, request, "message", ctx.room(Task.CLASSIFY, ROUTE, Route))
        choice = check_route(await ctx.ask(Task.CLASSIFY, ROUTE, question, Route), question)
    except (AIUnavailableError, AIAnswerError):
        choice, by_rules = route_by_rules(text), True
    update: Update = {"route": choice.model_dump(), "by_rules": by_rules}
    if choice.action == "help":
        return update | _said(HELP, by_rules=by_rules)
    if choice.action == "read_email":
        return update | {"request": {**request, "agent": "email", "application_id": None}}
    if choice.action not in {*AGENTS, "one_application"}:
        return update
    found = await find_application(ctx, text, company=choice.company, title=choice.job_title)
    if not found:
        named = choice.company or choice.job_title
        return update | _said(f"I found no application for {named} in your tracker." if named else HELP)
    if len(found) > 1:
        return update | _said("Several of your applications fit. Which one do you mean?", found)
    target = {"application_id": str(found[0].id)}
    return update | {"request": {**request, **AGENTS.get(choice.action, {}), **target}}


# endregion: route


def after_route(state: AssistantState) -> Target:
    if "result" in state:
        return "__end__"
    targets: dict[str, Target] = {
        "explain_match": "match",
        "tailor": "tailor",
        "prepare": "interview",
        "read_email": "email",
    }
    return targets.get(state["route"]["action"], "look")


def _day(value: date | datetime | None, zone: ZoneInfo) -> str:
    if isinstance(value, datetime):
        return f"{value.astimezone(zone):%d %B %Y, %H:%M}"
    return f"{value:%d %B %Y}" if value else ""


def _application_row(item: ApplicationSummary, now: datetime, zone: ZoneInfo) -> FoundRow:
    parts = [item.title, item.company, f"stage {item.stage}"]
    if item.applied_at:
        parts.append(f"applied on {_day(item.applied_at, zone)}")
    parts.append(f"no change for {(now - item.stage_changed_at).days} days")
    if item.next_step:
        parts.append(f"next: {item.next_step} {_day(item.next_step_at, zone)}".strip())
    parts.append(f"{item.interview_count} interview rounds, {item.question_count} questions")
    reference = ApplicationRef.model_validate(item, from_attributes=True)
    return {"text": " | ".join(parts), "application": reference.model_dump(mode="json"), "job": None}


@step("Looking it up")
async def look(state: AssistantState, ctx: RunContext) -> Update:
    request, choice = state["request"], Route.model_validate(state["route"])
    now, zone = datetime.now(UTC), ZoneInfo(request["timezone"])
    if choice.action == "find_jobs":
        search = JobSearch(q=choice.words, location=choice.location, remote=choice.remote, limit=10)
        jobs, total = await search_jobs(ctx, search)
        rows: list[FoundRow] = [
            {
                "text": " | ".join(
                    [job.title, job.company, job.location or "place not stated"]
                    + ([f"fits {job.match.score} of 100"] if job.match else [])
                ),
                "application": None,
                "job": JobRef(
                    id=job.id,
                    title=job.title,
                    company=job.company,
                    location=job.location,
                    score=job.match.score if job.match else None,
                ).model_dump(mode="json"),
            }
            for job in jobs
        ]
        fitting = {0: "No open job fits", 1: "1 open job fits"}.get(total, f"{total} open jobs fit")
        return {"rows": rows, "totals": f"{fitting} this search."}
    if choice.action == "one_application":
        found = await get_application(ctx, request["application_id"])
        rounds = [
            f"{item.kind} round {_day(item.starts_at, zone) or 'without a date'}, {item.result}"
            for item in found.rounds
        ]
        facts = [found.title, found.company, f"stage {found.stage} since {_day(found.stage_changed_at, zone)}"]
        facts += [f"applied on {_day(found.applied_at, zone)}"] if found.applied_at else []
        facts += [f"follow up on {_day(found.next_follow_up_at, zone)}"] if found.next_follow_up_at else []
        reference = ApplicationRef.model_validate(found, from_attributes=True).model_dump(mode="json")
        row: FoundRow = {"text": " | ".join([*facts, *rounds]), "application": reference, "job": None}
        return {"rows": [row], "totals": f"{found.title} at {found.company}: {found.stage}."}
    since = date.fromisoformat(request["today"]) - timedelta(days=choice.applied_within_days or 0)
    filters = ApplicationFilters(
        stage=choice.stages,
        company=choice.company,
        no_reply_days=choice.no_reply_days,
        applied_from=since if choice.applied_within_days else None,
        applied_only=bool(choice.applied_within_days),
        limit=MOST_ROWS,
    )
    items, more, counts = await search_my_applications(ctx, filters)
    stages = ", ".join(f"{total} {stage}" for stage, total in counts.items() if total) or "none yet"
    fitting = f"More than {MOST_ROWS}" if more else str(len(items))
    totals = f"All your applications: {stages}. {fitting} of them fit this question."
    return {"rows": [_application_row(item, now, zone) for item in items], "totals": totals}


@step("Writing the answer")
async def answer(state: AssistantState, ctx: RunContext) -> Update:
    request, rows, totals = state["request"], state["rows"], state["totals"]
    searched = state["route"]["action"] == "find_jobs"
    text = totals if rows or searched else f"Nothing in your tracker fits. {totals}"
    used, by_rules = list[int](), True
    if rows and not state["by_rules"]:
        listed = "\n".join([totals, *(f"{number}. {row['text']}" for number, row in enumerate(rows, 1))])
        room = ctx.room(Task.EXPLAIN, ANSWER, TrackerAnswer)
        found = block("rows", fit(f"Today is {request['today']}.\n{listed}", room * 2 // 3))
        question = await _with_chat(ctx, request, "question", room - count(found))
        try:
            draft = await ctx.ask(Task.EXPLAIN, ANSWER, f"{question}\n\n{found}", TrackerAnswer)
            if checked := check_answer(draft, f"{found}\n{request['text']}", len(rows)):
                (text, used), by_rules = checked, False
        except (AIUnavailableError, AIAnswerError):
            pass
    shown = [rows[number - 1] for number in used] or rows[:5]
    result = AssistantResult(
        text=text,
        applications=[ApplicationRef.model_validate(row["application"]) for row in shown if row["application"]],
        jobs=[JobRef.model_validate(row["job"]) for row in shown if row["job"]],
        by_rules=by_rules,
    )
    return {"result": result.model_dump(mode="json")}


def build() -> StateGraph[AssistantState, RunContext, RunState, RunState]:
    graph = StateGraph(AssistantState, context_schema=RunContext, input_schema=RunState, output_schema=RunState)
    graph.add_node("route", route)
    graph.add_node("look", look)
    graph.add_node("answer", answer)
    # The other agents are steps of this graph, so their work is stored, limited and resumed in the same way.
    graph.add_node("match", match.build().compile())
    graph.add_node("tailor", tailor.build().compile())
    graph.add_node("email", email.build().compile())
    graph.add_node("interview", interview.build().compile())
    graph.add_edge(START, "route")
    graph.add_conditional_edges("route", after_route, ["match", "tailor", "email", "interview", "look", END])
    graph.add_edge("look", "answer")
    for name in ("answer", "match", "tailor", "email", "interview"):
        graph.add_edge(name, END)
    return graph
