import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Job
from tests.conftest import SignIn

URL = "/api/applications"


async def add(client: httpx.AsyncClient, **values: Any) -> dict[str, Any]:
    body = {"title": "Backend Engineer", "company": f"Northwind {uuid.uuid4().hex[:6]}", **values}
    response = await client.post(URL, json=body)
    assert response.status_code == 201, response.text
    made: dict[str, Any] = response.json()["application"]
    return made


def fields(response: httpx.Response) -> dict[str, str]:
    assert response.status_code == 422, response.text
    found: dict[str, str] = response.json()["error"]["fields"]
    return found


async def test_title_and_company_are_enough_for_a_past_application(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    made = await add(client, stage="applied", applied_at="2026-11-03")
    assert made["applied_at"] == "2026-11-03" and made["stage"] == "applied"
    job = await db.scalar(
        select(Job).join(Application, Application.job_id == Job.id).where(Application.id == made["id"])
    )
    assert job is not None and job.source == "manual" and job.owner_user_id is not None


async def test_applied_date_defaults_to_today(sign_in: SignIn) -> None:
    made = await add(await sign_in(), stage="interview")
    assert made["applied_at"] == datetime.now(UTC).date().isoformat()


async def test_future_applied_date_is_refused(sign_in: SignIn) -> None:
    client = await sign_in()
    future = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    response = await client.post(URL, json={"title": "T", "company": "C", "stage": "applied", "applied_at": future})
    assert "future" in fields(response)["applied_at"]


@pytest.mark.parametrize(
    "second",
    [
        {"title": "BACKEND engineer", "company": "Acorn Ltd."},
        {"title": "Other", "company": "Other", "url": "https://x.example/1?utm_source=a"},
    ],
)
async def test_duplicate_is_shown_and_can_be_added_anyway(sign_in: SignIn, second: dict[str, str]) -> None:
    client = await sign_in()
    first = await add(client, company="Acorn", url="https://x.example/1")
    refused = await client.post(URL, json=second)
    assert refused.status_code == 409
    error = refused.json()["error"]
    assert error["code"] == "duplicate" and error["fields"]["existing_id"] == first["id"]
    assert (await client.post(URL, json={**second, "allow_duplicate": True})).status_code == 201
    other = await sign_in()
    assert (await other.post(URL, json=second)).status_code == 201, "other users' jobs are never revealed"


async def test_a_retry_creates_one_record(sign_in: SignIn) -> None:
    client = await sign_in()
    body, headers = {"title": "T", "company": "C"}, {"Idempotency-Key": "retry-key-1"}
    first, second = [await client.post(URL, json=body, headers=headers) for _ in range(2)]
    assert first.json()["application"]["id"] == second.json()["application"]["id"]
    assert sum((await client.get(f"{URL}/counts")).json().values()) == 1
    changed = await client.post(URL, json={**body, "title": "Other"}, headers=headers)
    assert changed.status_code == 409
    other = await sign_in()
    theirs = await other.post(URL, json=body, headers=headers)
    assert theirs.json()["application"]["id"] != first.json()["application"]["id"]


async def test_links_and_salary_are_checked(sign_in: SignIn) -> None:
    client = await sign_in()
    base = {"title": "T", "company": "C"}
    assert "url" in fields(await client.post(URL, json={**base, "url": "javascript:alert(1)"}))
    both = fields(await client.post(URL, json={**base, "salary_min": 9, "salary_max": 5}))
    assert set(both) == {"salary_max", "salary_currency"}
    made = await add(client, salary_min=5, salary_currency="inr", salary_period="month")
    assert made["salary_currency"] == "INR"
    url = f"{URL}/{made['id']}"
    assert "salary_max" in fields(await client.patch(url, json={"version": 1, "salary_max": 1}))


async def test_leaving_saved_asks_for_the_date_then_undo_restores_it(sign_in: SignIn) -> None:
    client = await sign_in()
    url = f"{URL}/{(await add(client))['id']}"
    assert "applied_at" in fields(await client.post(f"{url}/stage", json={"version": 1, "stage": "applied"}))
    moved = await client.post(f"{url}/stage", json={"version": 1, "stage": "offer", "applied_at": "2026-12-01"})
    assert moved.json()["stage"] == "offer" and moved.json()["version"] == 2
    undone = await client.post(f"{url}/stage/undo", json={"version": 2})
    assert undone.json()["stage"] == "saved" and undone.json()["applied_at"] is None
    assert (await client.post(f"{url}/stage/undo", json={"version": 3})).status_code == 409
    kinds = [e["kind"] for e in (await client.get(f"{url}/events")).json()["items"]]
    assert kinds == ["stage_undone", "stage_changed", "created"]


async def test_moving_backwards_is_allowed_and_recorded(sign_in: SignIn) -> None:
    client = await sign_in()
    made = await add(client, stage="interview")
    url = f"{URL}/{made['id']}"
    assert (await client.post(f"{url}/stage", json={"version": 1, "stage": "applied"})).status_code == 200
    event = (await client.get(f"{url}/events")).json()["items"][0]
    assert (event["from_stage"], event["to_stage"]) == ("interview", "applied")


async def test_an_old_version_never_overwrites(sign_in: SignIn) -> None:
    client = await sign_in()
    url = f"{URL}/{(await add(client))['id']}"
    assert (await client.patch(url, json={"version": 1, "location": "Pune"})).json()["version"] == 2
    for request in (
        client.patch(url, json={"version": 1, "location": "Delhi"}),
        client.post(f"{url}/stage", json={"version": 1, "stage": "applied", "applied_at": "2026-12-01"}),
    ):
        response = await request
        assert response.status_code == 409 and response.json()["error"]["code"] == "version_conflict"
    current = (await client.get(url)).json()
    assert current["location"] == "Pune" and current["stage"] == "saved"


async def test_delete_can_be_undone(sign_in: SignIn) -> None:
    client = await sign_in()
    url = f"{URL}/{(await add(client))['id']}"
    questions = (await client.post(f"{url}/questions", json={"questions": ["One?", "Two?", "Three?"]})).json()
    await client.delete(f"/api/questions/{questions[0]['id']}")
    answer = await client.delete(url)
    assert answer.status_code == 200 and answer.json() == {"questions_affected": 2}
    assert (await client.get(url)).status_code == 404
    assert (await client.get(URL)).json()["items"] == []
    assert (await client.post(f"{url}/restore")).status_code == 200
    assert (await client.get(url)).status_code == 200


async def test_every_route_hides_another_users_application(sign_in: SignIn) -> None:
    owner, stranger = await sign_in(), await sign_in()
    made = await add(owner, stage="applied")
    url = f"{URL}/{made['id']}"
    calls: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", url, None),
        ("PATCH", url, {"version": 1, "title": "X"}),
        ("POST", f"{url}/stage", {"version": 1, "stage": "offer"}),
        ("POST", f"{url}/stage/undo", {"version": 1}),
        ("GET", f"{url}/events", None),
        ("DELETE", url, None),
    ]
    for method, path, body in calls:
        assert (await stranger.request(method, path, json=body)).status_code == 404, path
    assert (await stranger.get(URL)).json()["items"] == []
    await owner.delete(url)
    assert (await stranger.post(f"{url}/restore")).status_code == 404


async def test_signed_out_requests_are_refused(client: httpx.AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.post(URL, json={"title": "T", "company": "C"})).status_code == 401


@pytest.mark.parametrize(
    "sort",
    [
        "updated_at",
        "applied_at",
        "stage_changed_at",
        "company",
        "title",
        "stage",
        "source",
        "position",
        "applied_via",
        "location",
        "next_step",
        "rounds",
        "questions",
    ],
)
@pytest.mark.parametrize("descending", [True, False])
async def test_every_sort_pages_without_gaps(sign_in: SignIn, sort: str, descending: bool) -> None:
    client = await sign_in()
    made = {(await add(client, title=f"Role {n % 2}", stage=["saved", "applied"][n % 2]))["id"] for n in range(5)}
    params: dict[str, Any] = {"sort": sort, "descending": descending, "limit": 2}
    seen: list[str] = []
    while True:
        page = (await client.get(URL, params=params)).json()
        seen += [i["id"] for i in page["items"]]
        if not page["next_cursor"]:
            break
        params["cursor"] = page["next_cursor"]
    assert len(seen) == 5 and set(seen) == made


async def test_sorting_by_next_step_rounds_and_questions(sign_in: SignIn) -> None:
    client = await sign_in()
    none, one, two = [(await add(client, title=f"Role {n}", stage="applied"))["id"] for n in range(3)]
    await client.post(f"{URL}/{one}/questions", json={"questions": ["A?", "B?"]})
    made = (await client.post(f"{URL}/{two}/questions", json={"questions": ["C?", "D?"]})).json()
    await client.delete(f"/api/questions/{made[0]['id']}")
    await client.post(f"{URL}/{two}/interviews", json={"kind": "hr", "starts_at": "2099-01-01T10:00:00Z"})

    async def order(sort: str, *, descending: bool = True) -> list[str]:
        page = await client.get(URL, params={"sort": sort, "descending": descending})
        return [i["id"] for i in page.json()["items"]]

    assert await order("questions") == [one, two, none]
    assert await order("rounds") == [two, one, none]
    assert (await order("next_step", descending=False))[0] == two
    counts = {i["id"]: i["question_count"] for i in (await client.get(URL)).json()["items"]}
    assert counts == {none: 0, one: 2, two: 1}, "a deleted question is not counted"


async def test_note_and_contact_are_saved_with_the_job(sign_in: SignIn) -> None:
    client = await sign_in()
    made = await add(client, note="Met at a meetup", contact={"name": "Asha", "email": "asha@example.com"})
    assert (await client.get(f"{URL}/{made['id']}/notes")).json()["items"][0]["body"] == "Met at a meetup"
    assert (await client.get(f"{URL}/{made['id']}/contacts")).json()["items"][0]["name"] == "Asha"
    refused = await client.post(URL, json={"title": "T", "company": "C", "contact": {"name": "A", "email": "nope"}})
    assert refused.status_code == 422 and (await client.get(f"{URL}/counts")).json()["saved"] == 1


async def test_applying_before_the_posting_date_is_allowed_with_a_notice(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    made = await add(client)
    job = select(Application.job_id).where(Application.id == made["id"]).scalar_subquery()
    await db.execute(update(Job).where(Job.id == job).values(posted_at=datetime(2026, 11, 10, 9, tzinfo=UTC)))
    await db.commit()

    async def apply(day: str, version: int) -> dict[str, Any]:
        body = {"version": version, "stage": "applied", "applied_at": day}
        response = await client.post(f"{URL}/{made['id']}/stage", json=body)
        assert response.status_code == 200, response.text
        return dict(response.json())

    early = await apply("2026-11-03", 1)
    assert early["applied_at"] == "2026-11-03" and "10 November 2026" in early["notices"][0]
    assert (await apply("2026-11-12", early["version"]))["notices"] == []


async def test_filters(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    saved = await add(client, title="100% Remote", source="LinkedIn")
    quiet = await add(client, stage="applied", applied_at="2026-10-01")
    await add(client, stage="rejected", applied_at="2026-10-05")
    old = datetime.now(UTC) - timedelta(days=15)
    await db.execute(update(Application).where(Application.id == quiet["id"]).values(stage_changed_at=old))
    await db.commit()

    async def ids(**params: Any) -> list[str]:
        response = await client.get(URL, params=params)
        assert response.status_code == 200, response.text
        return [i["id"] for i in response.json()["items"]]

    assert await ids(no_reply_days=14) == [quiet["id"]]
    assert await ids(q="100%") == [saved["id"]]
    assert await ids(q="%") == [saved["id"]], "a typed % is text, not a wildcard"
    assert await ids(source="linkedin") == [saved["id"]]
    assert len(await ids(applied_only=True)) == 2
    assert await ids(applied_from="2026-09-30", applied_to="2026-10-02") == [quiet["id"]]
    assert await ids(stage="saved") == [saved["id"]]
    assert (await client.get(URL, params={"cursor": "bad"})).status_code == 422
    assert (await client.get(URL, params={"applied_from": "2026-10-02", "applied_to": "2026-10-01"})).status_code == 422


async def test_next_step_is_the_nearest_one(sign_in: SignIn) -> None:
    client = await sign_in()
    made = await add(client, next_follow_up_at="2027-03-01T09:00:00Z")
    task = {"title": "Send portfolio", "due_at": "2027-02-01T09:00:00Z", "application_id": made["id"]}
    await client.post("/api/tasks", json=task)
    item = (await client.get(URL)).json()["items"][0]
    assert item["next_step"] == "Send portfolio"


async def test_a_closed_listing_keeps_the_application(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    made = await add(client)
    job_id = select(Application.job_id).where(Application.id == made["id"]).scalar_subquery()
    await db.execute(update(Job).where(Job.id == job_id).values(closed_at=func.now()))
    await db.commit()
    assert (await client.get(URL)).json()["items"][0]["listing_closed"] is True


async def test_unusual_text_is_kept_exactly(sign_in: SignIn) -> None:
    title = "مهندس 🚀 <script>alert(1)</script> " + "x" * 400
    assert (await add(await sign_in(), title=title))["title"] == title
