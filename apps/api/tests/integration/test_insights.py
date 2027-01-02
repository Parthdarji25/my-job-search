import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.models import Application, ApplicationEvent, ResumeVersion, User
from tests.conftest import SignIn
from tests.integration.conftest import Add, add_resume
from tests.integration.test_applications import add as track
from tests.integration.test_interviews import add_round, ask

URL = "/api/insights"
TODAY = datetime.now(UTC).date()


async def insights(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.get(URL)
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


async def move(client: httpx.AsyncClient, application: dict[str, Any], *stages: str) -> dict[str, Any]:
    for stage in stages:
        url = f"/api/applications/{application['id']}/stage"
        body = {"stage": stage, "version": application["version"], "applied_at": TODAY.isoformat()}
        response = await client.post(url, json=body)
        assert response.status_code == 200, response.text
        application = response.json()
    return application


def funnel(found: dict[str, Any]) -> list[int]:
    return [step["count"] for step in found["funnel"]]


async def test_insights_need_a_signed_in_person(client: httpx.AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401


async def test_a_new_account_gets_zeros_and_no_rows(sign_in: SignIn) -> None:
    found = await insights(await sign_in())
    assert found["tracked"] == 0 and funnel(found) == [0] * 6
    assert found["total"] == {"applied": 0, "answered": 0, "interviews": 0, "offers": 0}
    assert found["sources"] == found["resumes"] == found["most_asked"] == found["weakest"] == []
    assert all(row["median_days"] is None and row["waiting"] == 0 for row in found["times"])


async def test_the_funnel_counts_the_furthest_stage_of_every_application(sign_in: SignIn) -> None:
    client = await sign_in()
    await track(client)
    await track(client, stage="applied")
    await move(client, await track(client, stage="applied"), "screening", "rejected")
    await move(client, await track(client, stage="applied"), "interview", "offer", "accepted")
    await move(client, await track(client, stage="applied"), "withdrawn")
    moved = await move(client, await track(client, stage="applied"), "interview")
    undone = await client.post(f"/api/applications/{moved['id']}/stage/undo", json={"version": moved["version"]})
    assert undone.status_code == 200, undone.text
    deleted = await track(client, stage="offer")
    assert (await client.delete(f"/api/applications/{deleted['id']}")).status_code == 200

    found = await insights(client)
    assert found["tracked"] == 6 and funnel(found) == [6, 5, 2, 1, 1, 1]
    assert found["total"] == {"applied": 5, "answered": 2, "interviews": 1, "offers": 1}
    assert (found["unanswered"], found["withdrawn_early"]) == (2, 1)
    assert [row["waiting"] for row in found["times"]] == [1, 2, 0, 0, 0]


async def test_an_interview_round_is_an_answer_even_if_the_card_was_never_moved(sign_in: SignIn) -> None:
    client = await sign_in()
    for kind, result in [("hr", "pending"), ("technical", "failed"), ("coding", "cancelled")]:
        await add_round(client, (await track(client, stage="applied"))["id"], kind=kind, result=result)
    # Someone who only saved a job has not applied, whatever else they wrote down.
    await add_round(client, (await track(client))["id"], kind="technical")
    found = await insights(client)
    assert funnel(found) == [4, 3, 2, 1, 0, 0] and found["total"]["answered"] == 2


async def test_days_per_stage_use_the_dates_that_are_known(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in("days@example.com")
    user_id = (await db.scalars(select(User.id).where(User.email == "days@example.com"))).one()

    def ago(days: int) -> date:
        return TODAY - timedelta(days=days)

    async def record(stage: str, applied: date | None, *steps: tuple[str, str, int]) -> None:
        row = Application(
            user_id=user_id,
            title="Dev",
            company="Acorn",
            stage=stage,
            applied_at=applied,
            duplicate_key=uuid.uuid4().hex,
        )
        db.add(row)
        await db.flush()
        for kind, to_stage, days in steps:
            at = datetime.combine(ago(days), datetime.min.time(), UTC) + timedelta(hours=12)
            values = {"kind": kind, "to_stage": to_stage, "created_at": at}
            db.add(ApplicationEvent(user_id=user_id, application_id=row.id, **values))
        await db.commit()

    await record("screening", ago(30), ("created", "saved", 40), ("stage_changed", "screening", 20))
    await record("rejected", ago(30), ("created", "applied", 30), ("stage_changed", "rejected", 26))
    await record("applied", ago(8), ("created", "applied", 2))
    # Added here long after it happened, so nobody knows when the interview stage began.
    await record("interview", ago(90), ("imported", "interview", 1))
    times = {row["stage"]: row for row in (await insights(client))["times"]}
    assert times["saved"] | {"stage": ""} == {
        "stage": "", "measured": 1, "median_days": 10.0, "waiting": 0, "waiting_median_days": None,
    }  # fmt: skip
    assert (times["applied"]["measured"], times["applied"]["median_days"]) == (2, 7.0)
    assert (times["applied"]["waiting"], times["applied"]["waiting_median_days"]) == (1, 8.0)
    assert (times["screening"]["waiting"], times["screening"]["waiting_median_days"]) == (1, 20.0)
    assert (times["interview"]["waiting"], times["interview"]["waiting_median_days"]) == (1, None)


async def test_sources_ignore_spelling_and_many_small_ones_share_a_row(sign_in: SignIn) -> None:
    client = await sign_in()
    for source in ("LinkedIn", "LinkedIn", " linkedin", None):
        await track(client, stage="applied", source=source)
    await move(client, await track(client, stage="applied", source="LINKEDIN"), "interview")
    await track(client, source="A job I only saved")
    rows = (await insights(client))["sources"]
    assert [(row["name"], row["applied"], row["answered"], row["combined"]) for row in rows] == [
        ("LinkedIn", 4, 1, 0), (None, 1, 0, 0),
    ]  # fmt: skip
    for number in range(10):
        await track(client, stage="applied", source=f"Board {number}")
    rows = (await insights(client))["sources"]
    assert len(rows) == 10 and rows[0]["name"] == "LinkedIn"
    assert (rows[-2]["name"], rows[-2]["combined"], rows[-2]["applied"]) == (None, 3, 3)
    assert (rows[-1]["name"], rows[-1]["combined"], rows[-1]["applied"]) == (None, 0, 1)
    assert sum(row["applied"] for row in rows) == 15


async def test_results_by_resume_say_which_one_and_whether_it_was_tailored(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    main = await add_resume(client)
    row = await db.get_one(ResumeVersion, uuid.UUID(main["id"]))
    tailored = [
        ResumeVersion(
            user_id=row.user_id, name=f"Main resume for job {n}", origin="tailored", based_on_id=row.id, data=row.data
        )
        for n in range(2)
    ]
    db.add_all(tailored)
    await db.commit()
    await track(client, stage="applied", resume_version_id=main["id"])
    await track(client, stage="applied", resume_version_id=main["id"])
    await track(client, stage="applied")
    await move(client, await track(client, stage="applied", resume_version_id=str(tailored[0].id)), "screening")
    await track(client, stage="rejected", resume_version_id=str(tailored[1].id))
    rows = [
        (row["id"], row["name"], row["tailored"], row["applied"], row["answered"])
        for row in (await insights(client))["resumes"]
    ]
    assert sorted(rows[:2], key=lambda row: row[2]) == [
        (main["id"], "Main resume", False, 2, 0),
        (main["id"], "Main resume", True, 2, 2),
    ]
    assert rows[2:] == [(None, None, False, 1, 0)]


async def test_topics_count_questions_and_the_latest_practice_decides(sign_in: SignIn) -> None:
    client = await sign_in()
    made = await add_round(client, (await track(client, stage="interview"))["id"], kind="technical")
    rows = await ask(
        client, made["id"], "What is an index?", "What is a join?", "What is a view?", "What is Kafka?", "Why us?"
    )
    details = [
        {"topic": "SQL", "outcome": "poor"}, {"topic": "SQL", "outcome": "good"}, {"topic": "sql"},
        {"topic": "Kafka", "outcome": "okay"},
    ]  # fmt: skip
    for row, values in zip(rows, details, strict=False):
        assert (await client.patch(f"/api/questions/{row['id']}", json=values)).status_code == 200
    found = await insights(client)
    assert (found["questions"], found["without_topic"]) == (5, 1)
    sql = {"topic": "SQL", "asked": 3, "good": 1, "okay": 0, "poor": 1}
    kafka = {"topic": "Kafka", "asked": 1, "good": 0, "okay": 1, "poor": 0}
    assert found["most_asked"] == [sql, kafka] and found["weakest"] == [sql, kafka]

    practiced = await client.post(f"/api/questions/{rows[0]['id']}/practice", json={"outcome": "good"})
    assert practiced.status_code in (200, 201), practiced.text
    found = await insights(client)
    assert found["most_asked"][0] == {**sql, "good": 2, "poor": 0} and found["weakest"] == [kafka]


async def test_another_persons_records_never_count(sign_in: SignIn) -> None:
    other, me = await sign_in(), await sign_in()
    made = await track(other, stage="offer", source="Referral")
    await ask(other, (await add_round(other, made["id"], kind="technical"))["id"], "What is an index?")
    await add_resume(other)
    found = await insights(me)
    assert found["tracked"] == 0 and found["questions"] == 0 and found["sources"] == []


@pytest.fixture
def statements(connection: AsyncConnection) -> Iterator[list[str]]:
    """Every SQL statement that is sent during the test."""
    sent: list[str] = []

    def note(_c: Any, _cursor: Any, statement: str, *_: Any) -> None:
        sent.append(statement)

    event.listen(connection.sync_connection, "before_cursor_execute", note)
    yield sent
    event.remove(connection.sync_connection, "before_cursor_execute", note)


async def test_a_restricted_listing_adds_no_more_than_the_persons_own_record(
    sign_in: SignIn, add: Add, statements: list[str]
) -> None:
    """Terms of some sources forbid statistics about their listings, so the numbers never read any listing."""
    client = await sign_in()
    for public_only, source in ((True, "remotive"), (False, "greenhouse")):
        job = await add(title="Editor", company=f"Acorn {source}", source=source, public_only=public_only)
        saved = await client.post(f"/api/jobs/{job.id}/save", json={})
        assert saved.status_code == 200, saved.text
        await move(client, saved.json()["application"], "applied")
    statements.clear()
    found = await insights(client)
    assert found["total"]["applied"] == 2 and "remotive" not in str(found).lower()
    assert [row["name"] for row in found["sources"]] == ["Greenhouse", None]
    read = " ".join(statements).lower()
    assert "from applications" in read and "jobs" not in read
