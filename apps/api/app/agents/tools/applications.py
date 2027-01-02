"""Tools that read the person's tracker. None of them can change it."""

import uuid

from pydantic import Field

from app.agents.context import RunContext
from app.schemas.agents import ApplicationRef
from app.schemas.applications import ApplicationFilters, ApplicationOut, ApplicationSummary
from app.schemas.interviews import InterviewOut


async def search_my_applications(
    ctx: RunContext, filters: ApplicationFilters
) -> tuple[list[ApplicationSummary], bool, dict[str, int]]:
    """Applications that fit the filters, whether there are more, and how many there are in each stage."""
    async with ctx.services() as services:
        rows, following = await services.applications.list_page(ctx.user_id, filters)
        return rows, following is not None, await services.applications.stage_counts(ctx.user_id)


class ApplicationWithRounds(ApplicationOut):
    rounds: list[InterviewOut] = Field(default_factory=list)


async def get_application(ctx: RunContext, application_id: str) -> ApplicationWithRounds:
    """One application with its interview rounds."""
    async with ctx.services() as services:
        found = ApplicationWithRounds.model_validate(
            await services.applications.get(ctx.user_id, uuid.UUID(application_id))
        )
        found.rounds, _ = await services.interviews.rounds(ctx.user_id, found.id, None, 50)
        return found


async def find_application(
    ctx: RunContext, text: str, *, company: str | None = None, title: str | None = None
) -> list[ApplicationRef]:
    """The applications that a text is about, best first. More than one when they fit equally well."""
    async with ctx.services() as services:
        return await services.applications.mentioned_in(ctx.user_id, text, company=company, title=title)
