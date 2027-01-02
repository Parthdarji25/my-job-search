"""Prepares an interview, and helps with one recorded question."""

from typing import Any, Literal

from langgraph.graph import END, START, StateGraph

from app.agents.context import TAGS, RunContext, Update
from app.agents.guardrails.interview import check_answer, check_pack, check_topic, topic_by_rules
from app.agents.guardrails.output import tidy
from app.agents.guardrails.tailor import facts_of
from app.agents.guardrails.untrusted import block, mostly_latin, order_notice
from app.agents.schemas.interview import FollowUps, InterviewPack, SpokenAnswer, TopicName
from app.agents.state import AskedQuestion, InterviewState, JobData, ResumeLines, RunState
from app.agents.step import step
from app.agents.texts import asked_block, job_and_resume, job_block, resume_block
from app.agents.tools.applications import ApplicationWithRounds, get_application
from app.agents.tools.interviews import get_asked_questions, get_question
from app.agents.tools.jobs import get_job
from app.agents.tools.person import find_resume, hide_details
from app.agents.tools.proposals import ask_person
from app.ai.config import Task
from app.ai.tokens import count, fit
from app.core.errors import AIAnswerError, AIUnavailableError, InvalidInputError
from app.schemas.agents import (
    BetterAnswer,
    FollowUpsResult,
    MessageResult,
    PackResult,
    QuestionTopic,
    Removed,
    Sentence,
    Suggestion,
)

PACK, ANSWER = "interview_pack/v1", "interview_answer/v1"
TOPIC, FOLLOW_UPS = "interview_topic/v1", "interview_follow_ups/v1"
NO_RESUME = "Add a resume in Latin letters to get outlines for your answers."
NO_JOB = "This application has no job description, so the questions rest on its title and on your records."
NO_TOPIC = "No clear topic was found. You can type one yourself."
NO_ANSWER = (
    "Your resume and your notes say too little for a better answer. Write down what you remember, then try again."
)


async def _usable_resume(ctx: RunContext, application: ApplicationWithRounds) -> ResumeLines | None:
    chosen = str(application.resume_version_id) if application.resume_version_id else None
    resume = await find_resume(ctx, chosen)
    text = "\n".join(line["text"] for line in resume["lines"]) if resume else ""
    return resume if text and mostly_latin(text) else None


@step("Reading your notes, the job and your resume")
async def load(state: InterviewState, ctx: RunContext) -> Update:
    request = state["request"]
    if request["action"] == "pack":
        application = await get_application(ctx, request["application_id"])
        try:
            job: JobData | None = await get_job(ctx, application_id=request["application_id"])
        except InvalidInputError:
            job = None
        rounds = [
            f"{found.kind} round, {found.mode or 'place not stated'}, "
            f"{found.starts_at.date().isoformat() if found.starts_at else 'no date'}, {found.result}"
            for found in application.rounds
        ]
        return {
            "job": job,
            "resume": await _usable_resume(ctx, application),
            "asked": await get_asked_questions(ctx, request["application_id"]),
            "question": {"title": application.title, "company": application.company, "rounds": rounds},
        }
    question, topics = await get_question(ctx, request["question_id"])
    application = await get_application(ctx, str(question.application_id))
    return {
        "resume": await _usable_resume(ctx, application) if request["action"] == "answer" else None,
        "question": {"text": question.question, "answer": question.my_answer, "topics": topics},
    }


async def _pack_text(state: InterviewState, ctx: RunContext, tokens: int) -> str:
    about, job, resume = state["question"], state["job"], state["resume"]
    parts = [block("rounds", "\n".join(about["rounds"][-6:]) or "none yet")]
    if asked := state["asked"]:
        safe = await hide_details(ctx, [row["question"] for row in asked])
        rows: list[AskedQuestion] = [{**row, "question": text} for row, text in zip(asked, safe, strict=True)]
        parts.append(asked_block(rows, tokens // 4))
    left = tokens - sum(count(part) for part in parts)
    if job and resume:
        parts.append(job_and_resume(job, resume, left))
    elif job:
        parts.append(job_block(job, left))
    else:
        known = block("job", f"Title: {about['title']}\nCompany: {about['company']}\nThere is no job text.")
        parts += [known, *([resume_block(resume, left - count(known), about["title"])] if resume else [])]
    return "\n\n".join(parts)


async def _question_text(question: dict[str, Any], ctx: RunContext, tokens: int) -> str:
    text, answer = await hide_details(ctx, [question["text"], question["answer"] or ""])
    parts = [block("question", text)]
    if answer:
        parts.append(block("answer", fit(answer, tokens - TAGS - count(parts[0]))))
    return "\n\n".join(parts)


@step("Writing")
async def write(state: InterviewState, ctx: RunContext) -> Update:
    action, question = state["request"]["action"], state["question"]
    draft: InterviewPack | SpokenAnswer | TopicName | FollowUps
    if action == "pack":
        text = await _pack_text(state, ctx, ctx.room(Task.WRITE, PACK, InterviewPack))
        draft = await ctx.ask(Task.WRITE, PACK, text, InterviewPack)
    elif action == "answer":
        room = ctx.room(Task.WRITE, ANSWER, SpokenAnswer)
        text, resume = await _question_text(question, ctx, room // 2), state["resume"]
        if resume:
            text = f"{text}\n\n{resume_block(resume, room - count(text), question['text'])}"
        draft = await ctx.ask(Task.WRITE, ANSWER, text, SpokenAnswer)
    elif action == "topic":
        topics = "\n".join(question["topics"][:40]) or "none"
        (safe,) = await hide_details(ctx, [question["text"]])
        text = f"{block('topics', topics)}\n\n{block('question', safe)}"
        try:
            draft = await ctx.ask(Task.CLASSIFY, TOPIC, text, TopicName)
        except (AIUnavailableError, AIAnswerError):
            return {"draft": {"topic": topic_by_rules(question["text"], question["topics"]) or "", "by_rules": True}}
    else:
        text = await _question_text(question, ctx, ctx.room(Task.EXPLAIN, FOLLOW_UPS, FollowUps))
        draft = await ctx.ask(Task.EXPLAIN, FOLLOW_UPS, text, FollowUps)
    return {"draft": draft.model_dump()}


@step("Checking every sentence")
async def check(state: InterviewState, ctx: RunContext) -> Update:
    request, question, draft = state["request"], state["question"], state["draft"]
    resume = state.get("resume")
    facts = facts_of(resume["lines"] if resume else [])
    if request["action"] == "pack":
        pack, job = InterviewPack.model_validate(draft), state["job"]
        names = f"{question['title']}\n{question['company']}"
        items = check_pack(pack, state["asked"], facts, job["skills"] if job else [], names)
        if not items:
            return _result(MessageResult(text=tidy(pack.not_enough) or NO_JOB))
        notices = [*(order_notice(job["text"]) if job else [NO_JOB]), *([] if resume else [NO_RESUME])]
        return _result(PackResult(title=question["title"], company=question["company"], items=items, notices=notices))
    if request["action"] == "follow_ups":
        known = f"{question['text']}\n{question['answer'] or ''}"
        asked = [tidy(text, 300, known=known) for text in FollowUps.model_validate(draft).questions]
        return _result(
            FollowUpsResult(question=question["text"], questions=list(dict.fromkeys(filter(None, asked)))[:5])
        )
    if request["action"] == "topic":
        topic = check_topic(draft["topic"], question["topics"])
        if topic is None:
            return _result(MessageResult(text=NO_TOPIC))
        by_rules = bool(draft.get("by_rules"))
        return _suggestion(
            QuestionTopic(question_id=request["question_id"], question=question["text"], topic=topic, by_rules=by_rules)
        )
    answer = SpokenAnswer.model_validate(draft)
    kept, removed = check_answer(answer, facts, question["answer"] or "")
    if not kept:
        text = tidy(answer.not_enough) or NO_ANSWER
        return _result(MessageResult(text=text, removed=[Removed.model_validate(entry) for entry in removed]))
    return _suggestion(
        BetterAnswer(
            question_id=request["question_id"],
            question=question["text"],
            my_answer=question["answer"],
            text=" ".join(sentence["text"] for sentence in kept),
            sentences=[Sentence.model_validate(sentence) for sentence in kept],
            removed=[Removed.model_validate(entry) for entry in removed],
        )
    )


def _result(found: PackResult | FollowUpsResult | MessageResult) -> Update:
    return {"result": found.model_dump(mode="json")}


def _suggestion(found: Suggestion) -> Update:
    return {"suggestion": found.model_dump(mode="json")}


@step("Waiting for your decision")
async def propose(state: InterviewState, ctx: RunContext) -> Update:
    stored = state["suggestion"]
    answer = stored["kind"] == "better_answer"
    suggestion = BetterAnswer.model_validate(stored) if answer else QuestionTopic.model_validate(stored)
    return await ask_person(ctx, suggestion, None)


def after_check(state: InterviewState) -> Literal["propose", "__end__"]:
    return "propose" if "suggestion" in state else "__end__"


def build() -> StateGraph[InterviewState, RunContext, RunState, RunState]:
    graph = StateGraph(InterviewState, context_schema=RunContext, input_schema=RunState, output_schema=RunState)
    graph.add_node("load", load)
    graph.add_node("write", write)
    graph.add_node("check", check)
    graph.add_node("propose", propose)
    graph.add_edge(START, "load")
    graph.add_edge("load", "write")
    graph.add_edge("write", "check")
    graph.add_conditional_edges("check", after_check, ["propose", END])
    graph.add_edge("propose", END)
    return graph
