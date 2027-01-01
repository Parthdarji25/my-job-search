from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Contact, Interview, Note, QuestionPractice
from tests.conftest import SignIn
from tests.integration.test_applications import add


async def add_round(client: httpx.AsyncClient, application: str, **values: Any) -> dict[str, Any]:
    response = await client.post(f"/api/applications/{application}/interviews", json=values)
    assert response.status_code == 201, response.text
    made: dict[str, Any] = response.json()
    return made


async def ask(client: httpx.AsyncClient, interview: str, *questions: str) -> list[dict[str, Any]]:
    response = await client.post(f"/api/interviews/{interview}/questions", json={"questions": list(questions)})
    assert response.status_code == 201, response.text
    made: list[dict[str, Any]] = response.json()
    return made


async def test_time_is_utc_and_keeps_its_timezone_across_daylight_saving(sign_in: SignIn) -> None:
    client = await sign_in()
    application = (await add(client))["id"]
    before = await add_round(client, application, starts_at="2027-03-13T09:00:00-05:00", timezone="America/New_York")
    after = await add_round(client, application, starts_at="2027-03-15T09:00:00-04:00", timezone="America/New_York")
    assert before["starts_at"] == "2027-03-13T14:00:00Z" and after["starts_at"] == "2027-03-15T13:00:00Z"
    assert after["timezone"] == "America/New_York"


@pytest.mark.parametrize(
    "values",
    [
        {"timezone": "Mars/Base"},
        {"timezone": "../etc/passwd"},
        {"starts_at": "2027-03-13T09:00:00"},
        {"starts_at": "2027-03-13T09:00:00Z", "ends_at": "2027-03-13T08:00:00Z"},
        {"starts_at": None, "ends_at": "2027-03-13T08:00:00Z"},
    ],
)
async def test_bad_round_details_are_refused(sign_in: SignIn, values: dict[str, Any]) -> None:
    client = await sign_in()
    url = f"/api/applications/{(await add(client))['id']}/interviews"
    assert (await client.post(url, json=values)).status_code == 422


async def test_editing_one_time_checks_the_other(sign_in: SignIn) -> None:
    client = await sign_in()
    made = await add_round(
        client, (await add(client))["id"], starts_at="2027-03-13T09:00:00Z", ends_at="2027-03-13T10:00:00Z"
    )
    url = f"/api/interviews/{made['id']}"
    assert (await client.patch(url, json={"ends_at": "2027-03-13T08:00:00Z"})).status_code == 422
    assert (await client.patch(url, json={"result": "passed"})).json()["starts_at"] == made["starts_at"]


async def test_questions_without_a_round_get_one_undated_round(sign_in: SignIn) -> None:
    client = await sign_in()
    url = f"/api/applications/{(await add(client))['id']}"
    for question in ("Why us?", "Why now?"):
        assert (await client.post(f"{url}/questions", json={"questions": [question]})).status_code == 201
    rounds = (await client.get(f"{url}/interviews")).json()["items"]
    assert len(rounds) == 1 and rounds[0]["starts_at"] is None
    assert [q["question"] for q in rounds[0]["questions"]] == ["Why us?", "Why now?"]


async def test_preview_saves_nothing(sign_in: SignIn) -> None:
    client = await sign_in()
    preview = await client.post("/api/questions/preview", json={"text": "1. One?\n\n2. Two?"})
    assert preview.json()["questions"] == ["One?", "Two?"]
    assert (await client.get("/api/questions")).json()["items"] == []


async def test_deleting_a_round_reports_and_restores_its_questions(sign_in: SignIn) -> None:
    client = await sign_in()
    made = await add_round(client, (await add(client))["id"])
    await ask(client, made["id"], "One?", "Two?")
    assert (await client.delete(f"/api/interviews/{made['id']}")).json() == {"questions_affected": 2}
    assert (await client.get("/api/questions")).json()["items"] == []
    assert (await client.post(f"/api/interviews/{made['id']}/restore")).status_code == 204
    assert len((await client.get("/api/questions")).json()["items"]) == 2


async def test_deleting_the_application_hides_its_questions(sign_in: SignIn) -> None:
    client = await sign_in()
    application = (await add(client))["id"]
    await ask(client, (await add_round(client, application))["id"], "One?")
    await client.delete(f"/api/applications/{application}")
    assert (await client.get("/api/questions")).json()["items"] == []
    await client.post(f"/api/applications/{application}/restore")
    assert len((await client.get("/api/questions")).json()["items"]) == 1


async def test_bank_filters_and_pages(sign_in: SignIn) -> None:
    client = await sign_in()
    acorn = (await add(client, company="Acorn"))["id"]
    birch = (await add(client, company="Birch"))["id"]
    first = await ask(client, (await add_round(client, acorn, kind="coding"))["id"], "Reverse a list", "Use 50% less?")
    await ask(client, (await add_round(client, birch, kind="hr"))["id"], "Why leave?")
    await client.patch(f"/api/questions/{first[0]['id']}", json={"topic": "Lists", "outcome": "poor"})

    async def found(**params: Any) -> list[str]:
        return [q["question"] for q in (await client.get("/api/questions", params=params)).json()["items"]]

    assert await found(company="acorn", kind="coding", topic="lists", outcome="poor") == ["Reverse a list"]
    assert await found(q="50%") == ["Use 50% less?"]
    assert await found(kind="hr") == ["Why leave?"]
    assert (await client.get("/api/questions/topics")).json() == ["Lists"]
    page = (await client.get("/api/questions", params={"limit": 2})).json()
    rest = await found(limit=2, cursor=page["next_cursor"])
    assert len(page["items"]) == 2 and len(rest) == 1


async def test_similar_questions_are_suggested_not_merged(sign_in: SignIn) -> None:
    client, other = await sign_in(), await sign_in()
    for person in (client, other):
        made = await add_round(person, (await add(person))["id"])
        rows = await ask(person, made["id"], "Explain database indexes", "Explain a database index", "Why us?")
        similar = (await person.get(f"/api/questions/{rows[0]['id']}/similar")).json()
        assert [s["id"] for s in similar] == [rows[1]["id"]]
        assert len((await person.get("/api/questions")).json()["items"]) == 3


async def test_practice_brings_weak_questions_back_first(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    made = await add_round(client, (await add(client))["id"])
    strong, weak = await ask(client, made["id"], "Strong?", "Weak?")
    await client.patch(f"/api/questions/{weak['id']}", json={"outcome": "poor"})
    first = (await client.get("/api/questions/practice")).json()
    assert first["question"]["id"] == weak["id"] and first["due_count"] == 2
    await client.post(f"/api/questions/{weak['id']}/practice", json={"outcome": "poor"})
    assert (await client.get("/api/questions/practice")).json()["question"]["id"] == strong["id"]
    await client.post(f"/api/questions/{strong['id']}/practice", json={"outcome": "good"})
    empty = (await client.get("/api/questions/practice")).json()
    assert empty["question"] is None and empty["due_count"] == 0 and empty["next_due_at"]
    await db.execute(update(QuestionPractice).values(due_at=QuestionPractice.practiced_at))
    await db.commit()
    assert (await client.get("/api/questions/practice")).json()["question"]["id"] == weak["id"]


async def test_deleted_question_can_be_restored(sign_in: SignIn) -> None:
    client = await sign_in()
    made = await add_round(client, (await add(client))["id"])
    url = f"/api/questions/{(await ask(client, made['id'], 'One?'))[0]['id']}"
    assert (await client.delete(url)).status_code == 204
    assert (await client.delete(url)).status_code == 404
    assert (await client.post(f"{url}/restore")).status_code == 204
    assert len((await client.get("/api/questions")).json()["items"]) == 1


async def test_notes_and_contacts(sign_in: SignIn) -> None:
    client = await sign_in()
    application = f"/api/applications/{(await add(client))['id']}"
    html = "<img src=x onerror=alert(1)>"
    note = (await client.post(f"{application}/notes", json={"body": html})).json()
    assert note["body"] == html, "kept as plain text; the web app never renders it as HTML"
    assert (await client.put(f"/api/notes/{note['id']}", json={"body": "New"})).json()["body"] == "New"
    contact = (await client.post(f"{application}/contacts", json={"name": "Ravi", "email": "r@example.com"})).json()
    assert (await client.post(f"{application}/contacts", json={"name": "R", "email": "bad"})).status_code == 422
    assert (await client.get(f"{application}/contacts")).json()["items"][0]["id"] == contact["id"]
    assert (await client.delete(f"/api/contacts/{contact['id']}")).status_code == 204
    assert (await client.delete(f"/api/notes/{note['id']}")).status_code == 204
    assert (await client.get(f"{application}/notes")).json()["items"] == []


async def test_every_route_hides_another_users_records(sign_in: SignIn) -> None:
    owner, stranger = await sign_in(), await sign_in()
    application = f"/api/applications/{(await add(owner))['id']}"
    interview = await add_round(owner, application.rsplit("/", 1)[1])
    question = (await ask(owner, interview["id"], "Private?"))[0]
    note = (await owner.post(f"{application}/notes", json={"body": "Private"})).json()
    contact = (await owner.post(f"{application}/contacts", json={"name": "Private"})).json()
    round_url, question_url = f"/api/interviews/{interview['id']}", f"/api/questions/{question['id']}"
    calls: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", f"{application}/interviews", None),
        ("POST", f"{application}/interviews", {}),
        ("POST", f"{application}/questions", {"questions": ["x"]}),
        ("PATCH", round_url, {"result": "failed"}),
        ("DELETE", round_url, None),
        ("POST", f"{round_url}/questions", {"questions": ["x"]}),
        ("PATCH", question_url, {"topic": "x"}),
        ("DELETE", question_url, None),
        ("GET", f"{question_url}/similar", None),
        ("POST", f"{question_url}/practice", {"outcome": "good"}),
        ("GET", f"{application}/notes", None),
        ("POST", f"{application}/notes", {"body": "x"}),
        ("PUT", f"/api/notes/{note['id']}", {"body": "x"}),
        ("DELETE", f"/api/notes/{note['id']}", None),
        ("GET", f"{application}/contacts", None),
        ("POST", f"{application}/contacts", {"name": "x"}),
        ("PUT", f"/api/contacts/{contact['id']}", {"name": "x"}),
        ("DELETE", f"/api/contacts/{contact['id']}", None),
    ]
    for method, path, body in calls:
        assert (await stranger.request(method, path, json=body)).status_code == 404, f"{method} {path}"
    await owner.delete(question_url)
    await owner.delete(round_url)
    assert (await stranger.post(f"{question_url}/restore")).status_code == 404
    assert (await stranger.post(f"{round_url}/restore")).status_code == 404
    assert (await stranger.get("/api/questions")).json()["items"] == []
    assert (await stranger.get("/api/questions/practice")).json()["question"] is None


async def test_every_list_of_an_application_comes_in_pages(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    made = await add(client, stage="applied")
    url = f"/api/applications/{made['id']}"
    for number, starts_at in enumerate((None, "2027-03-02T09:00:00Z", None, "2027-03-01T09:00:00Z", None)):
        await client.post(f"{url}/notes", json={"body": str(number)})
        await client.post(f"{url}/contacts", json={"name": str(number)})
        await client.post(f"{url}/interviews", json={"interviewer": str(number), "starts_at": starts_at})
        stage = {"stage": "applied" if number % 2 else "offer", "version": made["version"]}
        made = (await client.post(f"{url}/stage", json=stage)).json()
    # A test is one transaction, where every row gets the same time.
    for number in range(5):
        made_at = datetime(2027, 1, number + 1, tzinfo=UTC)
        for model, label in ((Note, Note.body), (Contact, Contact.name), (Interview, Interview.interviewer)):
            await db.execute(update(model).where(label == str(number)).values(created_at=made_at))
    await db.commit()
    expected = {"notes": "43210", "contacts": "43210", "interviews": "31024", "events": None}
    for name, order in expected.items():
        seen, cursor = [], ""
        while cursor is not None:
            page = (await client.get(f"{url}/{name}", params={"limit": 2, "cursor": cursor})).json()
            assert len(page["items"]) <= 2
            seen += page["items"]
            cursor = page["next_cursor"]
        assert len({row["id"] for row in seen}) == len(seen) >= 5, name
        if order:
            assert "".join(r.get("body") or r.get("name") or r.get("interviewer") for r in seen) == order
        assert (await client.get(f"{url}/{name}", params={"cursor": "broken"})).status_code == 422
