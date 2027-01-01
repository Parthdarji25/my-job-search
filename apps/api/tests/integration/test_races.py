"""Races need real, separate transactions, so these tests commit and clean up after themselves."""

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import make_engine, make_sessionmaker
from app.models import Application, Company, Job, Profile, User
from app.schemas.applications import ApplicationCreate, StageChange
from app.services.applications import ApplicationService, VersionConflictError


@pytest.fixture
async def real(database_url: str) -> AsyncIterator[tuple[async_sessionmaker[AsyncSession], uuid.UUID]]:
    engine = make_engine(database_url, 5)
    maker = make_sessionmaker(engine)
    async with maker() as db:
        user = User(email=f"{uuid.uuid4().hex}@example.com", name="")
        db.add(user)
        await db.flush()
        db.add(Profile(user_id=user.id))
        await db.commit()
    yield maker, user.id
    async with maker() as db:
        await db.execute(delete(User).where(User.id == user.id))
        await db.commit()
    await engine.dispose()


async def test_simultaneous_saves_with_one_key_make_one_record(
    real: tuple[async_sessionmaker[AsyncSession], uuid.UUID],
) -> None:
    maker, user_id = real

    async def save() -> uuid.UUID:
        async with maker() as db:
            data = ApplicationCreate(title="Dev", company="Acorn")
            return (await ApplicationService(db).create(user_id, data, idempotency_key="same-key-1")).id

    assert len(set(await asyncio.gather(*(save() for _ in range(5))))) == 1
    async with maker() as db:
        assert await db.scalar(select(func.count()).where(Application.user_id == user_id)) == 1


async def test_simultaneous_saves_of_one_listing_make_one_record(
    real: tuple[async_sessionmaker[AsyncSession], uuid.UUID],
) -> None:
    maker, user_id = real
    async with maker() as db:
        company = Company(name="Acorn", normalized_name=uuid.uuid4().hex)
        db.add(company)
        await db.flush()
        listing = {"source": "lever", "external_id": uuid.uuid4().hex, "dedupe_key": uuid.uuid4().hex}
        job = Job(title="Dev", url="https://x.example/1", content_hash="x", company_id=company.id, **listing)
        db.add(job)
        await db.commit()

    async def save() -> tuple[uuid.UUID, bool]:
        async with maker() as db:
            application, already = await ApplicationService(db).save_listing(user_id, job.id)
            return application.id, already

    saves = await asyncio.gather(*(save() for _ in range(5)))
    assert len({application_id for application_id, _ in saves}) == 1
    assert sorted(already for _, already in saves) == [False, True, True, True, True]
    async with maker() as db:
        await db.execute(delete(Job).where(Job.id == job.id))
        await db.execute(delete(Company).where(Company.id == company.id))
        await db.commit()


async def test_simultaneous_moves_let_exactly_one_win(
    real: tuple[async_sessionmaker[AsyncSession], uuid.UUID],
) -> None:
    maker, user_id = real
    async with maker() as db:
        data = ApplicationCreate(title="Dev", company="Acorn", stage="applied")
        application = await ApplicationService(db).create(user_id, data)

    async def move(stage: str) -> str:
        async with maker() as db:
            change = StageChange.model_validate({"version": 1, "stage": stage})
            return (await ApplicationService(db).change_stage(user_id, application.id, change)).stage

    results = await asyncio.gather(*(move(s) for s in ("offer", "rejected", "interview")), return_exceptions=True)
    assert sum(isinstance(r, str) for r in results) == 1
    assert sum(isinstance(r, VersionConflictError) for r in results) == 2
