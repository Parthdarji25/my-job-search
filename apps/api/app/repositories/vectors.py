"""Queries for the vectors of listings and profiles. Vectors of two models are never compared."""

import uuid
from collections.abc import Sequence

from sqlalchemy import ColumnElement, and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job, JobDescription, JobEmbedding, ProfileEmbedding
from app.repositories.jobs import listed_at, visible


class VectorRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def _needs_one() -> list[ColumnElement[bool]]:
        """Open listings whose text has no vector, or a vector of an older text. Restricted sources never get one."""
        old = or_(JobEmbedding.job_id.is_(None), JobEmbedding.content_hash != Job.content_hash)
        return [visible(Job, signed_in=True), Job.closed_at.is_(None), old]

    async def waiting_jobs(self, limit: int) -> list[tuple[Job, str]]:
        """The newest listings that need a vector, with their text."""
        query = (
            select(Job, func.coalesce(JobDescription.text, ""))
            .outerjoin(JobEmbedding, JobEmbedding.job_id == Job.id)
            .outerjoin(JobDescription, JobDescription.job_id == Job.id)
            .where(*self._needs_one())
            .order_by(listed_at(Job).desc(), Job.id.desc())
            .limit(limit)
        )
        return [(job, text) for job, text in await self.db.execute(query)]

    async def waiting(self) -> int:
        query = select(func.count()).select_from(Job).outerjoin(JobEmbedding, JobEmbedding.job_id == Job.id)
        return await self.db.scalar(query.where(*self._needs_one())) or 0

    async def save_jobs(self, model: str, found: Sequence[tuple[uuid.UUID, str, list[float]]]) -> int:
        """Store vectors by job. Jobs that were deleted in the meantime are left out."""
        kept = set(
            await self.db.scalars(
                select(Job.id).where(Job.id.in_([job_id for job_id, _, _ in found])).with_for_update(key_share=True)
            )
        )
        rows = [
            {"job_id": job_id, "content_hash": content_hash, "embedding": vector, "embedding_model": model}
            for job_id, content_hash, vector in found
            if job_id in kept
        ]
        if rows:
            statement = insert(JobEmbedding).values(rows)
            new = {name: statement.excluded[name] for name in ("embedding", "embedding_model", "content_hash")}
            await self.db.execute(
                statement.on_conflict_do_update(index_elements=["job_id"], set_={**new, "created_at": func.now()})
            )
        return len(rows)

    async def other_model(self, model: str) -> str | None:
        """The name of a different model that made stored vectors, when there is one."""
        return await self.db.scalar(
            select(JobEmbedding.embedding_model).where(JobEmbedding.embedding_model != model).limit(1)
        )

    async def delete_other_models(self, model: str) -> int:
        """Remove every vector that this model did not make."""
        jobs = await self.db.scalars(
            delete(JobEmbedding).where(JobEmbedding.embedding_model != model).returning(JobEmbedding.job_id)
        )
        await self.db.execute(delete(ProfileEmbedding).where(ProfileEmbedding.embedding_model != model))
        return len(jobs.all())

    async def profile(self, user_id: uuid.UUID) -> ProfileEmbedding | None:
        return await self.db.get(ProfileEmbedding, user_id, populate_existing=True)

    async def save_profile(self, user_id: uuid.UUID, model: str, content_hash: str, vector: list[float]) -> None:
        values = {"embedding": vector, "embedding_model": model, "content_hash": content_hash}
        statement = insert(ProfileEmbedding).values(user_id=user_id, **values)
        await self.db.execute(
            statement.on_conflict_do_update(index_elements=["user_id"], set_={**values, "created_at": func.now()})
        )

    async def similarities(
        self, model: str, vector: list[float], job_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, float]:
        """The cosine similarity of each listing to a vector, for those that have one."""
        if not job_ids:
            return {}
        found = await self.db.execute(
            select(JobEmbedding.job_id, 1 - JobEmbedding.embedding.cosine_distance(vector)).where(
                and_(JobEmbedding.job_id.in_(job_ids), JobEmbedding.embedding_model == model)
            )
        )
        return {job_id: float(similarity) for job_id, similarity in found}
