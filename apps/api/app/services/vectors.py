"""Keeps one vector per listing and per profile, all made by the same model."""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import Embedder
from app.core.errors import AIUnavailableError, ConflictError
from app.core.text import digest
from app.models import Job, Profile
from app.repositories.vectors import VectorRepository
from app.services.resumes import ResumeService

# A feed waits this long for a new profile vector, and then goes on without it.
PROFILE_SECONDS = 4.0


@dataclass(frozen=True)
class VectorRun:
    """What one run did. `stopped` says why listings are still waiting, when the run could not go on."""

    made: int
    waiting: int
    stopped: str = ""
    again_at: datetime | None = None


def job_words(job: Job, text: str) -> str:
    """What a listing is about. The start matters most, because long texts are cut."""
    return "\n".join(part for part in (job.title, ", ".join(job.skills), text) if part)


def profile_words(profile: Profile) -> str:
    """What a person looks for. Never their name, resume, notes or messages."""
    return "\n".join(
        part for part in (", ".join(profile.target_roles), ", ".join(profile.skills), profile.headline) if part
    )


class VectorService:
    """Owns vectors: which listings wait for one, making them, and how alike a profile and a listing are."""

    def __init__(self, db: AsyncSession, embedder: Embedder) -> None:
        self.db, self.embedder, self.repo = db, embedder, VectorRepository(db)

    async def embed_jobs(self, most: int | None = None) -> VectorRun:
        """Give new and changed listings a vector, newest first, until none waits or the free amount is used up.

        Rules: listings of restricted sources and private jobs never get one; what is left waits for the next run.
        Raises ConflictError when the stored vectors come from another model, because the two cannot be compared.
        """
        if other := await self.repo.other_model(self.embedder.name):
            raise ConflictError(
                f"The stored vectors were made by {other}, but the settings name {self.embedder.name}. "
                "Run this command with --replace to delete them and make new ones."
            )
        made, size = 0, self.embedder.config.embeddings.texts_per_call
        stopped, again_at = "", None
        while most is None or made < most:
            jobs = await self.repo.waiting_jobs(size if most is None else min(size, most - made))
            # Ends the transaction, so no connection is held while we wait for the network.
            await self.db.commit()
            if not jobs:
                break
            try:
                vectors = await self.embedder.embed([job_words(job, text) for job, text in jobs])
            except AIUnavailableError as error:
                stopped, again_at = error.message, error.again_at
                break
            found = [(job.id, job.content_hash, vector) for (job, _), vector in zip(jobs, vectors, strict=True)]
            await self.repo.save_jobs(self.embedder.name, found)
            await self.db.commit()
            made += len(jobs)
        return VectorRun(made, await self.repo.waiting(), stopped, again_at)

    async def waiting(self) -> int:
        """Count the open listings without a current vector."""
        return await self.repo.waiting()

    async def replace_model(self) -> int:
        """Delete every vector of another model. Returns how many listings then wait for a new one."""
        gone = await self.repo.delete_other_models(self.embedder.name)
        await self.db.commit()
        return gone

    async def of_profile(self, user_id: uuid.UUID, profile: Profile) -> list[float] | None:
        """The vector of what a person looks for, made when the profile changed.

        Returns None when no model is set up or none answers in time. The score then goes without the meaning.
        """
        words = profile_words(profile)
        if not self.embedder.ready or not words:
            return None
        wanted = digest(words)
        kept = await self.repo.profile(user_id)
        if kept is not None and (kept.content_hash, kept.embedding_model) == (wanted, self.embedder.name):
            return list(kept.embedding)
        safe = await ResumeService(self.db).safe_texts(user_id, [words])
        await self.db.commit()
        try:
            vector = (await self.embedder.embed(safe, seconds=PROFILE_SECONDS))[0]
        except AIUnavailableError:
            return None
        await self.repo.save_profile(user_id, self.embedder.name, wanted, vector)
        await self.db.commit()
        return vector

    async def similarities(self, vector: list[float], job_ids: list[uuid.UUID]) -> dict[uuid.UUID, float]:
        """How alike each listing is to a vector, from -1 to 1. Listings that still wait are left out."""
        return await self.repo.similarities(self.embedder.name, vector, job_ids)
