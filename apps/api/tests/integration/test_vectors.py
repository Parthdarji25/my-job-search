"""Vectors: who gets one, when they are made again, and what they change in the feed."""

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.config import AIConfig, ai_config
from app.ai.embeddings import Embedder
from app.ai.providers.base import ProviderError, VectorReply
from app.ai.providers.fake import FakeVectors
from app.core.config import Settings
from app.core.errors import ConflictError
from app.models import Job, JobEmbedding, ProfileEmbedding
from app.services import vectors as module
from app.services.matching import MatchingService
from app.services.vectors import VectorService
from tests.conftest import SignIn
from tests.integration.conftest import NOW, Add

Sessions = async_sessionmaker[AsyncSession]


def embedder_of(sessions: Sessions, fake: FakeVectors | None = None, config: AIConfig | None = None) -> Embedder:
    return Embedder(config or ai_config(), fake or FakeVectors(1024), sessions)


async def stored(db: AsyncSession) -> dict[str, str]:
    """The model of each listing's vector, by title."""
    rows = await db.execute(select(Job.title, JobEmbedding.embedding_model).join(JobEmbedding))
    return {title: model for title, model in rows}


async def test_only_open_listings_that_may_be_used_get_a_vector(
    db: AsyncSession, sessionmaker: Sessions, add: Add, sign_in: SignIn
) -> None:
    await add("Open Role", text="Build billing services")
    await add("Restricted Role", public_only=True, source="adzuna")
    await add("Closed Role", closed_at=NOW)
    client = await sign_in()
    await client.post("/api/applications", json={"title": "Private Role", "company": "Acme"})
    fake = FakeVectors(1024)
    service = VectorService(db, embedder_of(sessionmaker, fake))
    run = await service.embed_jobs()
    assert (run.made, run.waiting, run.stopped) == (1, 0, "")
    assert await stored(db) == {"Open Role": "cloudflare/baai/bge-m3"}
    assert fake.asked == ["Open Role\nBuild billing services"]
    assert (await service.embed_jobs()).made == 0, "a second run has nothing to do"


async def test_a_changed_listing_gets_a_new_vector(db: AsyncSession, sessionmaker: Sessions, add: Add) -> None:
    job = await add("Backend Engineer", text="Python")
    service = VectorService(db, embedder_of(sessionmaker))
    await service.embed_jobs()
    await db.execute(update(Job).where(Job.id == job.id).values(content_hash="y"))
    assert await service.waiting() == 1
    assert (await service.embed_jobs()).made == 1
    assert await db.scalar(select(JobEmbedding.content_hash)) == "y"


async def test_what_does_not_fit_in_the_free_amount_waits(db: AsyncSession, sessionmaker: Sessions, add: Add) -> None:
    for number in range(5):
        await add(f"Role {number}", text="words " * 200)
    config = ai_config()
    small = config.model_copy(
        update={
            "embeddings": config.embeddings.model_copy(update={"texts_per_call": 2}),
            "providers": config.providers
            | {"cloudflare": config.providers["cloudflare"].model_copy(update={"neurons_for_embeddings": 2})},
        }
    )
    run = await VectorService(db, embedder_of(sessionmaker, config=small)).embed_jobs()
    assert (run.made, run.waiting) == (4, 1)
    assert "used up" in run.stopped and run.again_at and run.again_at > datetime.now(UTC)
    assert (await VectorService(db, embedder_of(sessionmaker)).embed_jobs()).made == 1


async def test_a_run_can_be_limited(db: AsyncSession, sessionmaker: Sessions, add: Add) -> None:
    for number in range(3):
        await add(f"Role {number}")
    run = await VectorService(db, embedder_of(sessionmaker)).embed_jobs(most=2)
    assert (run.made, run.waiting) == (2, 1)


async def test_vectors_of_two_models_are_never_mixed(db: AsyncSession, sessionmaker: Sessions, add: Add) -> None:
    await add("Backend Engineer", text="Python")
    await VectorService(db, embedder_of(sessionmaker)).embed_jobs()
    other = embedder_of(sessionmaker, config=ai_config().with_local("any", "other-model"))
    service = VectorService(db, other)
    with pytest.raises(ConflictError, match="--replace"):
        await service.embed_jobs()
    assert await service.replace_model() == 1
    assert (await service.embed_jobs()).made == 1
    assert await stored(db) == {"Backend Engineer": "ollama/other-model"}


async def test_a_listing_deleted_meanwhile_is_left_out(db: AsyncSession, sessionmaker: Sessions, add: Add) -> None:
    gone, kept = await add("Gone"), await add("Kept")

    class Slow(FakeVectors):
        async def embed(self, model: object, texts: list[str]) -> VectorReply:
            await db.execute(delete(Job).where(Job.id == gone.id))
            return await super().embed(model, texts)  # type: ignore[arg-type]

    await VectorService(db, embedder_of(sessionmaker, Slow(1024))).embed_jobs()
    assert list(await db.scalars(select(JobEmbedding.job_id))) == [kept.id]


PROFILE = {"skills": ["Python"], "target_roles": ["Backend Engineer"], "headline": "I like billing systems"}


async def feed(client: httpx.AsyncClient) -> dict[str, dict[str, int | None]]:
    items = (await client.get("/api/feed")).json()["items"]
    return {item["title"]: {"score": item["match"]["score"], **item["match"]["parts"]} for item in items}


async def test_the_feed_finds_jobs_that_mean_the_same_in_other_words(
    app: FastAPI, db: AsyncSession, sessionmaker: Sessions, add: Add, sign_in: SignIn
) -> None:
    await add("Backend Engineer", text="Python Backend Engineer billing systems", skills=["Python"])
    await add("Payments Developer", text="I like billing systems, Backend Engineer")
    await add("Restricted twin", text="I like billing systems, Backend Engineer", public_only=True, source="remotive")
    client = await sign_in()
    await client.patch("/api/profile", json=PROFILE)
    before = await feed(client)
    assert set(before) == {"Backend Engineer"} and before["Backend Engineer"]["meaning"] is None

    app.state.embedder = embedder_of(sessionmaker)
    await VectorService(db, app.state.embedder).embed_jobs()
    after = await feed(client)
    assert set(after) == {"Backend Engineer", "Payments Developer"}
    assert all(parts["meaning"] for parts in after.values())


async def test_the_detail_page_shows_the_same_score_as_the_feed(
    app: FastAPI, db: AsyncSession, sessionmaker: Sessions, add: Add, sign_in: SignIn
) -> None:
    job = await add("Backend Engineer", text="Python Backend Engineer", skills=["Python"])
    app.state.embedder = embedder_of(sessionmaker)
    await VectorService(db, app.state.embedder).embed_jobs()
    client = await sign_in()
    await client.patch("/api/profile", json=PROFILE)
    detail = (await client.get(f"/api/feed/{job.id}")).json()["match"]
    assert detail["score"] == (await feed(client))["Backend Engineer"]["score"]
    assert detail["parts"]["meaning"] is not None


async def test_a_profile_vector_is_made_once_per_change_and_holds_nothing_private(
    app: FastAPI, db: AsyncSession, sessionmaker: Sessions, sign_in: SignIn
) -> None:
    fake = FakeVectors(1024)
    app.state.embedder = embedder_of(sessionmaker, fake)
    client = await sign_in("nila.marrow@example.com")
    await client.get("/api/feed")
    assert fake.asked == [], "an empty profile has no meaning"
    await client.patch("/api/profile", json={**PROFILE, "headline": "Call me: +91 98765 43210, me@example.com"})
    for _ in range(2):
        await client.get("/api/feed")
    assert fake.asked == ["Backend Engineer\nPython\nCall me: [phone], [email]"]
    await client.patch("/api/profile", json={"skills": ["Python", "Go"]})
    await client.get("/api/feed")
    assert len(fake.asked) == 2
    assert await db.scalar(select(func.count()).select_from(ProfileEmbedding)) == 1


async def test_the_feed_works_while_no_vector_can_be_made(
    app: FastAPI, sessionmaker: Sessions, add: Add, sign_in: SignIn
) -> None:
    class Down(FakeVectors):
        async def embed(self, model: object, texts: list[str]) -> VectorReply:
            raise ProviderError("busy")

    await add("Backend Engineer", skills=["Python"])
    app.state.embedder = embedder_of(sessionmaker, Down(1024))
    client = await sign_in()
    await client.patch("/api/profile", json=PROFILE)
    assert (await feed(client))["Backend Engineer"]["meaning"] is None


async def test_a_slow_model_does_not_hold_up_the_feed(
    app: FastAPI, sessionmaker: Sessions, add: Add, sign_in: SignIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Slow(FakeVectors):
        async def embed(self, model: object, texts: list[str]) -> VectorReply:
            await asyncio.sleep(30)
            raise AssertionError

    monkeypatch.setattr(module, "PROFILE_SECONDS", 0.05)
    await add("Backend Engineer", skills=["Python"])
    app.state.embedder = embedder_of(sessionmaker, Slow(1024))
    client = await sign_in()
    await client.patch("/api/profile", json=PROFILE)
    async with asyncio.timeout(10):
        assert set(await feed(client)) == {"Backend Engineer"}


def test_the_similarity_range_is_spread_over_the_whole_scale() -> None:
    service = MatchingService(Settings(match_meaning_low=0.3, match_meaning_high=0.7))
    assert [service.meaning(value) for value in (None, 0.1, 0.3, 0.7, 0.9)] == [None, 0.0, 0.0, 1.0, 1.0]
    assert service.meaning(0.5) == pytest.approx(0.5)
