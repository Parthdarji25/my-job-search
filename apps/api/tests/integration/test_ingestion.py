from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models import Application, Company, IngestionRun, Job, JobDescription, User
from app.services.ingestion import IngestionService, SourceResult
from app.sources import registry

GREENHOUSE = "https://boards-api.greenhouse.io/v1/boards/{}/jobs"
REMOTIVE = "https://remotive.com/api/remote-jobs"
LEVER = "https://api.lever.co/v0/postings/acme"
Run = Callable[..., Any]


def listing(number: int, title: str = "Engineer", **values: Any) -> dict[str, Any]:
    return {
        "id": number,
        "title": title,
        "absolute_url": f"https://job-boards.greenhouse.io/acme/jobs/{number}",
        "company_name": "Acme",
        "location": {"name": "Pune"},
        "first_published": "2026-12-14T03:49:28-04:00",
        "content": "&lt;p&gt;Write Python&lt;/p&gt;",
        **values,
    }


def remote_job(number: int) -> dict[str, Any]:
    return {
        "id": number,
        "title": "Django Developer",
        "company_name": "Marrow Lane",
        "url": f"https://remotive.com/remote-jobs/dev/{number}",
        "description": "<p>Django</p>",
    }


@pytest.fixture(autouse=True)
def two_boards(monkeypatch: pytest.MonkeyPatch) -> None:
    boards = {
        "greenhouse": [{"token": "acme", "name": "Acme"}, {"token": "a_me", "name": "Other"}],
        "lever": [{"token": "acme", "name": "Acme"}],
        "ashby": [],
    }
    monkeypatch.setattr(registry, "companies", lambda: boards)


@pytest.fixture
async def run(sessionmaker: async_sessionmaker[AsyncSession], settings: Settings) -> AsyncIterator[Run]:
    """Run ingestion for some sources, without waiting between tries."""
    async with httpx.AsyncClient() as http:

        async def start(*names: str, again: bool = True, **changes: Any) -> list[SourceResult]:
            service = IngestionService(sessionmaker, settings.model_copy(update=changes), http)

            async def no_wait(_: float) -> None: ...

            service.client.sleep = no_wait
            return await service.run(list(names) or None, ignore_interval=again)

        yield start


def boards(first: list[dict[str, Any]] | httpx.Response, second: list[dict[str, Any]] | httpx.Response) -> None:
    for token, answer in (("acme", first), ("a_me", second)):
        reply = answer if isinstance(answer, httpx.Response) else httpx.Response(200, json={"jobs": answer})
        respx.get(GREENHOUSE.format(token)).mock(return_value=reply)


async def open_ids(db: AsyncSession) -> set[str]:
    return set(await db.scalars(select(Job.external_id).where(Job.closed_at.is_(None))))


@respx.mock
async def test_a_second_run_creates_no_duplicates(run: Run, db: AsyncSession) -> None:
    boards([listing(1), listing(2)], [listing(1)])
    respx.get(REMOTIVE).mock(return_value=httpx.Response(200, json={"jobs": [remote_job(5)]}))
    first = {r.source: r for r in await run("greenhouse", "remotive")}
    assert (first["greenhouse"].created, first["greenhouse"].status) == (3, "success")
    second = {r.source: r for r in await run("greenhouse", "remotive")}
    assert (second["greenhouse"].fetched, second["greenhouse"].created, second["greenhouse"].updated) == (3, 0, 0)
    assert second["remotive"].created == 0
    assert await open_ids(db) == {"acme:1", "acme:2", "a_me:1", "5"}
    assert await db.scalar(select(func.count()).select_from(JobDescription)) == 4
    assert set(await db.scalars(select(Job.external_id).where(Job.public_only))) == {"5"}
    runs = (await db.scalars(select(IngestionRun).where(IngestionRun.source == "greenhouse"))).all()
    assert sorted((r.status, r.fetched, r.created) for r in runs) == [("success", 3, 0), ("success", 3, 3)]
    assert all(r.finished_at for r in runs)


@respx.mock
async def test_changed_listings_are_updated_in_place(run: Run, db: AsyncSession) -> None:
    boards([listing(1)], [listing(1)])
    await run("greenhouse")
    before = await db.scalar(select(Job.id).where(Job.external_id == "acme:1"))
    boards([listing(1, "Senior Engineer", content="&lt;p&gt;Rust&lt;/p&gt;")], [listing(1)])
    [result] = await run("greenhouse")
    assert (result.created, result.updated) == (0, 1)
    job = await db.scalar(select(Job).where(Job.external_id == "acme:1"))
    assert job is not None
    assert (job.id, job.title, job.seniority, job.skills) == (before, "Senior Engineer", "senior", ["Rust"])
    text = await db.scalar(select(JobDescription.text).where(JobDescription.job_id == job.id))
    assert text == "Rust"


@respx.mock
async def test_a_job_closes_after_two_runs_without_it_and_can_come_back(run: Run, db: AsyncSession) -> None:
    boards([listing(1), listing(2)], [listing(1)])
    await run("greenhouse")
    boards([listing(1)], [listing(1)])
    assert (await run("greenhouse"))[0].closed == 0
    assert "acme:2" in await open_ids(db)
    assert (await run("greenhouse"))[0].closed == 1
    assert await open_ids(db) == {"acme:1", "a_me:1"}
    boards([listing(1), listing(2)], [listing(1)])
    assert (await run("greenhouse"))[0].updated == 1
    assert "acme:2" in await open_ids(db)


@respx.mock
async def test_an_unchanged_listing_that_comes_back_keeps_what_ai_found(run: Run, db: AsyncSession) -> None:
    boards([listing(1), listing(2)], [listing(1)])
    await run("greenhouse")
    second = Job.external_id == "acme:2"
    found = {"skills": ["Python", "Blue Yonder"], "employment_type": "Full-time", "enriched_hash": Job.content_hash}
    await db.execute(update(Job).where(second).values(**found, closed_at=datetime.now(UTC)))
    await db.commit()
    assert (await run("greenhouse"))[0].updated == 1
    job = await db.scalar(select(Job).where(second))
    assert job is not None and job.closed_at is None
    assert (job.skills, job.employment_type) == (["Python", "Blue Yonder"], "Full-time")
    boards([listing(1), listing(2, content="&lt;p&gt;Write Rust&lt;/p&gt;")], [listing(1)])
    assert (await run("greenhouse"))[0].updated == 1
    await db.refresh(job)
    assert (job.skills, job.employment_type) == (["Rust"], None), "a changed listing starts again"
    assert job.enriched_hash != job.content_hash, "so AI may read it again"


@respx.mock
async def test_listings_get_their_text_back_after_a_restored_backup(run: Run, db: AsyncSession) -> None:
    boards([listing(1), listing(2)], [listing(1)])
    await run("greenhouse")
    await db.execute(update(Job).where(Job.external_id == "acme:1").values(skills=["Python", "Blue Yonder"]))
    # Backups leave this table out.
    await db.execute(delete(JobDescription))
    await db.commit()
    [result] = await run("greenhouse")
    assert (result.created, result.updated) == (0, 3)
    assert list(await db.scalars(select(JobDescription.text))) == ["Write Python"] * 3
    assert await db.scalar(select(Job.skills).where(Job.external_id == "acme:1")) == ["Python", "Blue Yonder"]
    assert (await run("greenhouse"))[0].updated == 0


@respx.mock
@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(200, json={"jobs": []}),
        httpx.Response(200, json={"results": []}),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"jobs": [{"id": 1}, {"id": 2}, {"id": 9}]}),
        httpx.Response(200, text="<html>"),
        httpx.Response(429),
        httpx.Response(500),
        httpx.Response(404),
    ],
)
async def test_empty_changed_or_failing_answers_close_nothing(
    run: Run, db: AsyncSession, answer: httpx.Response
) -> None:
    boards([listing(1), listing(2)], [listing(1)])
    await run("greenhouse")
    boards(answer, [listing(1), listing(3)])
    for _ in range(3):
        [result] = await run("greenhouse")
        assert result.status == "partial" and result.errors[0].startswith("acme: ")
    # The other board of the same source went on as usual.
    assert await open_ids(db) == {"acme:1", "acme:2", "a_me:1", "a_me:3"}


@respx.mock
async def test_mostly_invalid_answers_close_nothing(run: Run, db: AsyncSession) -> None:
    boards([listing(n) for n in range(1, 6)], [listing(1)])
    await run("greenhouse")
    boards([listing(1), {"id": 7}, {"id": 8}], [listing(1)])
    for _ in range(3):
        [result] = await run("greenhouse")
    assert result.invalid == 2
    assert len(await open_ids(db)) == 6


@respx.mock
async def test_one_failing_source_does_not_stop_the_others(
    run: Run, db: AsyncSession, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    respx.get(LEVER).mock(return_value=httpx.Response(503))
    respx.get(REMOTIVE).mock(return_value=httpx.Response(200, json={"jobs": [remote_job(5)]}))

    def broken(*_: Any, **__: Any) -> None:
        raise RuntimeError("bug")

    monkeypatch.setattr(registry.Greenhouse, "__init__", broken)
    results = {r.source: r for r in await run("greenhouse", "lever", "remotive")}
    assert {name: r.status for name, r in results.items()} == {
        "greenhouse": "failed",
        "lever": "failed",
        "remotive": "success",
    }
    assert results["lever"].errors == ["acme: answered 503"]
    [crash] = [line for line in capsys.readouterr().out.splitlines() if "source failed" in line]
    assert "RuntimeError" in crash and "greenhouse" in crash
    stored = {run.source: run.status for run in await db.scalars(select(IngestionRun))}
    assert stored == {"greenhouse": "failed", "lever": "failed", "remotive": "success"}


@respx.mock
async def test_a_source_is_not_asked_again_too_soon(run: Run) -> None:
    route = respx.get(REMOTIVE).mock(return_value=httpx.Response(200, json={"jobs": [remote_job(5)]}))
    await run("remotive")
    [second] = await run("remotive", again=False)
    assert (second.status, route.call_count) == ("skipped", 1)


async def test_two_runs_of_one_source_do_not_overlap(run: Run, db: AsyncSession) -> None:
    now = datetime.now(UTC)
    db.add(IngestionRun(source="lever", started_at=now - timedelta(minutes=5)))
    db.add(IngestionRun(source="remotive", started_at=now - timedelta(hours=3)))
    await db.commit()
    with respx.mock:
        respx.get(REMOTIVE).mock(return_value=httpx.Response(200, json={"jobs": [remote_job(5)]}))
        results = {r.source: r.status for r in await run("lever", "remotive")}
    assert results == {"lever": "skipped", "remotive": "success"}
    cut_off = await db.scalar(select(IngestionRun.status).where(IngestionRun.started_at < now - timedelta(hours=2)))
    assert cut_off == "failed"


@respx.mock
async def test_the_cap_keeps_the_newest_jobs(run: Run, db: AsyncSession) -> None:
    dated = [listing(n, first_published=f"2026-12-{n:02d}T00:00:00Z") for n in range(1, 11)]
    boards(dated, httpx.Response(500))
    [result] = await run("greenhouse", max_active_jobs=4)
    assert result.skipped_over_cap == 6
    assert await open_ids(db) == {"acme:7", "acme:8", "acme:9", "acme:10"}


@respx.mock
async def test_jobs_no_run_has_seen_for_a_month_are_closed(run: Run, db: AsyncSession) -> None:
    boards([listing(1)], [listing(1)])
    await run("greenhouse")
    await db.execute(
        update(Job)
        .where(Job.external_id == "acme:1")
        .values(external_id="left:1", last_seen_at=datetime.now(UTC) - timedelta(days=31))
    )
    await db.commit()
    boards(httpx.Response(500), httpx.Response(500))
    await run("greenhouse")
    assert "left:1" in await open_ids(db), "a source that is down closes nothing"
    boards([listing(1)], [listing(1)])
    [result] = await run("greenhouse")
    assert result.closed == 1 and "left:1" not in await open_ids(db)


async def add_job(db: AsyncSession, external_id: str, **values: Any) -> Job:
    company = await db.scalar(select(Company).where(Company.normalized_name == "acme"))
    if company is None:
        company = Company(name="Acme", normalized_name="acme")
        db.add(company)
        await db.flush()
    base = {"source": "greenhouse", "title": "Engineer", "dedupe_key": "x", "content_hash": "x"}
    job = Job(external_id=external_id, company_id=company.id, **{**base, **values})
    db.add(job)
    await db.flush()
    return job


async def test_cleanup_keeps_what_people_track(
    sessionmaker: async_sessionmaker[AsyncSession], settings: Settings, db: AsyncSession, sign_in: Callable[..., Any]
) -> None:
    await sign_in()
    user_id = await db.scalar(select(User.id))
    now = datetime.now(UTC)
    old, recent = now - timedelta(days=31), now - timedelta(days=5)
    await add_job(db, "open")
    await add_job(db, "recent", closed_at=recent)
    await add_job(db, "old", closed_at=old)
    saved = await add_job(db, "saved", closed_at=old)
    mine = await add_job(db, "mine", source="manual", owner_user_id=user_id)
    for job, deleted_at in ((saved, None), (mine, old)):
        values = {"title": "Engineer", "company": "Acme", "duplicate_key": "x", "position": 0.0}
        db.add(Application(user_id=user_id, job_id=job.id, deleted_at=deleted_at, **values))
    db.add(Company(name="Nobody", normalized_name="nobody", created_at=old))
    db.add(IngestionRun(source="lever", status="success", started_at=now - timedelta(days=91)))
    await db.commit()
    async with httpx.AsyncClient() as http:
        deleted = await IngestionService(sessionmaker, settings, http).clean_up()
    assert deleted == {"closed_jobs": 1, "removed_applications": 1, "unused_companies": 1, "old_runs": 1}
    assert set(await db.scalars(select(Job.external_id))) == {"open", "recent", "saved"}
    assert await db.scalar(select(func.count()).select_from(Application)) == 1


async def test_an_unknown_source_is_refused(run: Run) -> None:
    with pytest.raises(ValueError, match="adzuna"):
        await run("adzuna")
