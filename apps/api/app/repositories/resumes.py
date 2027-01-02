import uuid
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.models import Application, Resume, ResumeVersion


class ResumeRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def lock(self, user_id: uuid.UUID) -> None:
        """Two uploads at once wait for each other, so the limit of files holds."""
        await self.db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"resume:{user_id}", 0))))

    async def file_count(self, user_id: uuid.UUID) -> int:
        return await self.db.scalar(select(func.count()).where(Resume.user_id == user_id)) or 0

    async def version_count(self, user_id: uuid.UUID) -> int:
        return await self.db.scalar(select(func.count()).where(ResumeVersion.user_id == user_id)) or 0

    async def by_hash(self, user_id: uuid.UUID, content_hash: str) -> ResumeVersion | None:
        """The version made from this exact file, when it was uploaded before."""
        found: ResumeVersion | None = await self.db.scalar(
            select(ResumeVersion)
            .join(Resume, Resume.id == ResumeVersion.resume_id)
            .where(Resume.user_id == user_id, ResumeVersion.user_id == user_id, Resume.content_hash == content_hash)
            .order_by(ResumeVersion.created_at)
            .limit(1)
        )
        return found

    async def add_file(
        self, user_id: uuid.UUID, filename: str, content_type: str, content: bytes, content_hash: str
    ) -> Resume:
        resume = Resume(
            user_id=user_id,
            filename=filename,
            content_type=content_type,
            content=content,
            content_hash=content_hash,
        )
        self.db.add(resume)
        await self.db.flush()
        return resume

    async def add(self, user_id: uuid.UUID, values: dict[str, Any]) -> ResumeVersion:
        version = ResumeVersion(user_id=user_id, **values)
        self.db.add(version)
        await self.db.flush()
        await self.db.refresh(version)
        return version

    async def get(self, user_id: uuid.UUID, version_id: uuid.UUID) -> ResumeVersion | None:
        found: ResumeVersion | None = await self.db.scalar(
            select(ResumeVersion).where(ResumeVersion.user_id == user_id, ResumeVersion.id == version_id)
        )
        return found

    async def update(self, user_id: uuid.UUID, version_id: uuid.UUID, values: dict[str, Any]) -> ResumeVersion | None:
        found: ResumeVersion | None = await self.db.scalar(
            update(ResumeVersion)
            .where(ResumeVersion.user_id == user_id, ResumeVersion.id == version_id)
            .values(**values, updated_at=func.now())
            .returning(ResumeVersion)
            .execution_options(populate_existing=True)
        )
        return found

    async def delete(self, user_id: uuid.UUID, version: ResumeVersion) -> None:
        """Remove a version, and its file when no other version came from it."""
        await self.db.execute(
            delete(ResumeVersion).where(ResumeVersion.user_id == user_id, ResumeVersion.id == version.id)
        )
        if version.resume_id:
            others = select(ResumeVersion.id).where(ResumeVersion.resume_id == version.resume_id)
            await self.db.execute(
                delete(Resume).where(Resume.user_id == user_id, Resume.id == version.resume_id, ~others.exists())
            )

    async def all(self, user_id: uuid.UUID) -> list[tuple[ResumeVersion, str | None, str | None, int]]:
        """Each version with its file name, file type and number of applications, newest first."""
        used = (
            select(func.count())
            .where(Application.resume_version_id == ResumeVersion.id, Application.deleted_at.is_(None))
            .correlate(ResumeVersion)
            .scalar_subquery()
        )
        query = (
            select(ResumeVersion, Resume.filename, Resume.content_type, used)
            .outerjoin(Resume, Resume.id == ResumeVersion.resume_id)
            .where(ResumeVersion.user_id == user_id)
            .order_by(ResumeVersion.created_at.desc(), ResumeVersion.id)
        )
        return [(r[0], r[1], r[2], r[3]) for r in await self.db.execute(query)]

    async def contact_names(self, user_id: uuid.UUID) -> list[str]:
        """The names that stand on the person's resumes. They can differ from the name of the account."""
        name = ResumeVersion.data["contact"]["name"].astext
        found = await self.db.scalars(
            select(name).where(ResumeVersion.user_id == user_id, name.is_not(None)).distinct()
        )
        return [found_name for found_name in found if found_name]

    async def file(self, user_id: uuid.UUID, resume_id: uuid.UUID, *, content: bool = False) -> Resume | None:
        query = select(Resume).where(Resume.user_id == user_id, Resume.id == resume_id)
        if content:
            query = query.options(undefer(Resume.content))
        found: Resume | None = await self.db.scalar(query)
        return found

    async def latest_confirmed(self, user_id: uuid.UUID) -> ResumeVersion | None:
        """The newest resume that is not a tailored copy."""
        found: ResumeVersion | None = await self.db.scalar(
            select(ResumeVersion)
            .where(
                ResumeVersion.user_id == user_id,
                ResumeVersion.confirmed_at.is_not(None),
                ResumeVersion.origin != "tailored",
            )
            .order_by(ResumeVersion.updated_at.desc(), ResumeVersion.id)
            .limit(1)
        )
        return found
