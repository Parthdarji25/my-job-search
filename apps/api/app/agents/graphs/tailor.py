"""Suggests resume changes and a letter for one job. Every claim must stand in the resume."""

from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.agents.context import RunContext, Update
from app.agents.guardrails.output import tidy
from app.agents.guardrails.tailor import check_edits, check_letter, facts_of, full_letter
from app.agents.guardrails.untrusted import mostly_latin, order_notice
from app.agents.schemas.tailor import CoverLetter, ResumeEdits
from app.agents.state import RunState, TailorState
from app.agents.step import step
from app.agents.texts import job_and_resume
from app.agents.tools.jobs import get_job
from app.agents.tools.person import get_resume, restore_lines
from app.agents.tools.proposals import ask_person
from app.ai.config import Task
from app.core.errors import AIAnswerError, AILimitError, AIUnavailableError, InvalidInputError
from app.schemas.agents import MessageResult, Removed, Sentence, SuggestedLine, TailoredResume

EDITS, LETTER = "tailor_resume/v1", "tailor_letter/v1"
NOT_SUPPORTED = (
    "AI changes work only for a resume in Latin letters, such as English. You can still edit your resume by hand."
)
NO_LETTER = "Your resume proved too little of the draft letter, so no letter is suggested."
LETTER_FAILED = "AI could not write the letter this time. You can ask for a letter alone later."
NOTHING = "Nothing in your resume could be reworded for this job without adding something it does not say."


@step("Reading the job and your resume")
async def load(state: TailorState, ctx: RunContext) -> Update:
    request = state["request"]
    job = await get_job(ctx, application_id=request["application_id"])
    resume = await get_resume(ctx, request.get("resume_id"))
    if not mostly_latin("\n".join(line["text"] for line in resume["lines"])):
        raise InvalidInputError(NOT_SUPPORTED)
    return {"job": job, "resume": resume, "notices": order_notice(job["text"])}


@step("Rewording lines of your resume")
async def edit(state: TailorState, ctx: RunContext) -> Update:
    job, resume = state["job"], state["resume"]
    text = job_and_resume(job, resume, ctx.room(Task.WRITE, EDITS, ResumeEdits))
    draft = await ctx.ask(Task.WRITE, EDITS, text, ResumeEdits)
    edits, removed = check_edits(draft, facts_of(resume["lines"]), job)
    return {"edits": edits, "removed": removed}


@step("Writing the letter")
async def write(state: TailorState, ctx: RunContext) -> Update:
    job, resume = state["job"], state["resume"]
    text = job_and_resume(job, resume, ctx.room(Task.WRITE, LETTER, CoverLetter))
    try:
        draft = await ctx.ask(Task.WRITE, LETTER, text, CoverLetter)
    except (AIUnavailableError, AIAnswerError, AILimitError):
        if not state.get("edits"):
            raise
        # The resume changes are finished, so they are shown without a letter.
        return {"notices": [*state["notices"], LETTER_FAILED]}
    paragraphs, removed = check_letter(draft, facts_of(resume["lines"]), job)
    notices = state["notices"] + ([] if paragraphs else [tidy(draft.not_enough) or NO_LETTER])
    return {"sentences": paragraphs, "removed": state.get("removed", []) + removed, "notices": notices}


@step("Waiting for your decision")
async def review(state: TailorState, ctx: RunContext) -> Update:
    job, resume, paragraphs = state["job"], state["resume"], state.get("sentences", [])
    edits = {edit["line_id"]: edit for edit in state.get("edits", [])}
    lines, name = await restore_lines(ctx, resume["id"], {line_id: edit["text"] for line_id, edit in edits.items()})
    removed = [Removed.model_validate(entry) for entry in state.get("removed", [])]
    sections = {line["id"]: line["section"] for line in resume["lines"]}
    words = {line["id"]: line["text"] for line in resume["lines"]}
    changes = [
        SuggestedLine(
            line_id=line_id,
            section=sections[line_id],
            before=before,
            after=after,
            why=edits[line_id]["why"],
            proof=[words[source] for source in edits[line_id]["sources"] if source != line_id],
            to_confirm=edits[line_id]["to_confirm"],
        )
        for line_id, (before, after) in lines.items()
    ]
    if not changes and not paragraphs:
        return {"result": MessageResult(text=NOTHING, removed=removed).model_dump(mode="json")}
    suggestion = TailoredResume(
        resume_id=resume["id"],
        resume_name=resume["name"],
        name=f"{resume['name']} for {job['company']}"[:120],
        changes=changes,
        letter=full_letter(paragraphs, job["company"], name) if paragraphs else None,
        sentences=[
            Sentence(
                text=sentence["text"],
                proof=[words[source] for source in sentence["sources"]],
                to_confirm=sentence["to_confirm"],
            )
            for paragraph in paragraphs
            for sentence in paragraph
        ],
        removed=removed,
        notices=state["notices"],
    )
    return await ask_person(ctx, suggestion, job["application_id"])


def first_part(state: TailorState) -> Literal["edit", "write"]:
    return "edit" if "resume" in state["request"]["parts"] else "write"


def second_part(state: TailorState) -> Literal["write", "review"]:
    return "write" if "letter" in state["request"]["parts"] else "review"


def build() -> StateGraph[TailorState, RunContext, RunState, RunState]:
    graph = StateGraph(TailorState, context_schema=RunContext, input_schema=RunState, output_schema=RunState)
    graph.add_node("load", load)
    graph.add_node("edit", edit)
    graph.add_node("write", write)
    graph.add_node("review", review)
    graph.add_edge(START, "load")
    graph.add_conditional_edges("load", first_part, ["edit", "write"])
    graph.add_conditional_edges("edit", second_part, ["write", "review"])
    graph.add_edge("write", "review")
    graph.add_edge("review", END)
    return graph
