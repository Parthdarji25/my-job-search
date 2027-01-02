"""Tools that read what the person told us about themselves."""

import uuid
from collections.abc import Sequence

from app.agents.context import RunContext
from app.agents.state import ProfileData, ResumeLines
from app.core.errors import InvalidInputError


async def get_profile(ctx: RunContext) -> ProfileData:
    """Skills, target roles and wishes."""
    async with ctx.services() as services:
        profile = await services.profiles.get(ctx.user_id)
        (headline,) = await services.resumes.safe_texts(ctx.user_id, [profile.headline])
    return {
        "headline": headline,
        "roles": list(profile.target_roles),
        "skills": list(profile.skills),
        "places": list(profile.target_locations),
        "level": profile.seniority,
        "remote_ok": profile.remote_ok,
    }


async def get_resume(ctx: RunContext, resume_id: str | None = None) -> ResumeLines:
    """The lines of a confirmed resume with their IDs, without name, email, phone, address and links."""
    async with ctx.services() as services:
        version = await services.resumes.choose(ctx.user_id, uuid.UUID(resume_id) if resume_id else None)
        lines = await services.resumes.safe_lines(ctx.user_id, version)
    return {
        "id": str(version.id),
        "name": version.name,
        "lines": [{"id": line.id, "section": line.section, "kind": line.kind, "text": line.text} for line in lines],
    }


async def hide_details(ctx: RunContext, texts: Sequence[str]) -> list[str]:
    """Other texts of the person, such as an email or an answer, without contact details and without their name."""
    async with ctx.services() as services:
        return await services.resumes.safe_texts(ctx.user_id, texts)


async def find_resume(ctx: RunContext, resume_id: str | None = None) -> ResumeLines | None:
    """Like `get_resume`, or None when the person has no confirmed resume."""
    try:
        return await get_resume(ctx, resume_id)
    except InvalidInputError:
        return None


async def restore_lines(
    ctx: RunContext, resume_id: str, texts: dict[str, str]
) -> tuple[dict[str, tuple[str, str]], str]:
    """Each line as it is and as it would be, with hidden contact details put back, and the name to sign with.

    This is the only place where contact details come near an agent, after the last question to a model.
    """
    async with ctx.services() as services:
        version = await services.resumes.choose(ctx.user_id, uuid.UUID(resume_id))
        lines = await services.resumes.restored(ctx.user_id, version, texts)
        return lines, await services.resumes.signature(ctx.user_id, version)
