"""Tools that read recorded interview questions."""

import uuid

from app.agents.context import RunContext
from app.agents.state import AskedQuestion
from app.schemas.interviews import BankQuestion


async def get_asked_questions(ctx: RunContext, application_id: str) -> list[AskedQuestion]:
    """Questions the person was asked for this application, then others from the same company."""
    async with ctx.services() as services:
        found = await services.interviews.asked_before(ctx.user_id, uuid.UUID(application_id))
    return [
        {
            "id": f"Q{number}",
            "question": row.question,
            "topic": row.topic,
            "outcome": row.outcome,
            "company": row.company,
            "round": row.kind,
        }
        for number, row in enumerate(found, 1)
    ]


async def get_question(ctx: RunContext, question_id: str) -> tuple[BankQuestion, list[str]]:
    """One recorded question, and the topics the person already uses."""
    async with ctx.services() as services:
        question = await services.interviews.question(ctx.user_id, uuid.UUID(question_id))
        return question, await services.interviews.topics(ctx.user_id)
