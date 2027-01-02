import csv
import io
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Base, Company, User
from app.services import applications, import_export
from app.services.reminders import ReminderService
from tests.conftest import SignIn
from tests.integration.test_applications import add
from tests.integration.test_interviews import add_round, ask


def moment(**delta: float) -> str:
    return (datetime.now(UTC) + timedelta(**delta)).isoformat()


async def fill(client: httpx.AsyncClient) -> str:
    """Create a record in every table a user can fill so far."""
    application = (await add(client, stage="applied", next_follow_up_at=moment(hours=-30)))["id"]
    await client.post("/api/tasks", json={"title": "Call", "due_at": moment(hours=-5), "application_id": application})
    await client.post(f"/api/applications/{application}/notes", json={"body": "Note"})
    await client.post(f"/api/applications/{application}/contacts", json={"name": "Ravi"})
    made = await add_round(client, application, starts_at=moment(hours=30), kind="technical")
    question = (await ask(client, made["id"], "Why?"))[0]
    await client.post(f"/api/questions/{question['id']}/practice", json={"outcome": "good"})
    return application


async def test_home_lists_what_needs_attention_once(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    await fill(client)
    ended = (await add(client, stage="interview"))["id"]
    await add_round(client, ended, starts_at=moment(hours=-3), ends_at=moment(hours=-2))
    old = datetime.now(UTC) - timedelta(days=20)
    await db.execute(update(Application).where(Application.id == ended).values(stage_changed_at=old))
    await db.commit()
    first, second = (await client.get("/api/home")).json(), (await client.get("/api/home")).json()
    assert first == second, "loading twice must not repeat or lose a reminder"
    assert [(i["kind"], i["overdue"]) for i in first["due"]] == [("follow_up", True), ("task", True)]
    assert [i["title"] for i in first["interviews"]] == ["Technical interview: Backend Engineer"]
    assert [i["application_id"] for i in first["add_questions"]] == [ended]
    assert [i["id"] for i in first["stale"]] == [ended]
    assert first["checklist"] == {"target_role": False, "first_application": True, "resume": False}


async def test_due_reminders_are_counted_without_names(sign_in: SignIn, db: AsyncSession) -> None:
    assert await ReminderService(db).count_due() == (0, 0)
    first, second = await sign_in(), await sign_in()
    await fill(first)
    await fill(second)
    assert await ReminderService(db).count_due() == (4, 2)


async def test_a_new_account_starts_empty(sign_in: SignIn) -> None:
    home = (await (await sign_in()).get("/api/home")).json()
    assert home["due"] == home["interviews"] == home["stale"] == home["add_questions"] == []
    assert not any(home["counts"].values()) and home["setup_done"] is False


async def test_profile_changes_only_what_was_sent(sign_in: SignIn) -> None:
    client = await sign_in()
    await client.patch("/api/profile", json={"skills": ["Python", " python ", "SQL"], "timezone": "Asia/Kolkata"})
    profile = (await client.patch("/api/profile", json={"setup_done": True})).json()
    assert profile["skills"] == ["Python", "SQL"] and profile["timezone"] == "Asia/Kolkata"
    assert profile["setup_done_at"]
    assert (await client.patch("/api/profile", json={"timezone": "Nowhere"})).status_code == 422


async def test_calendar_link_is_private_and_revocable(sign_in: SignIn, client: httpx.AsyncClient) -> None:
    owner = await sign_in()
    await fill(owner)
    url = (await owner.post("/api/calendar")).json()["url"]
    feed = await client.get(url)
    assert feed.status_code == 200 and feed.headers["content-type"].startswith("text/calendar")
    assert feed.text.count("BEGIN:VEVENT") == 3
    newer = (await owner.post("/api/calendar")).json()["url"]
    assert (await client.get(url)).status_code == 404, "a new link replaces the old one"
    assert (await owner.delete("/api/calendar")).status_code == 204
    assert (await client.get(newer)).status_code == 404
    assert (await owner.get("/api/calendar")).json() == {"enabled": False}


async def test_import_previews_then_adds_only_valid_new_rows(sign_in: SignIn) -> None:
    client = await sign_in()
    await add(client, title="Dev", company="Acorn")
    text = (
        "Position,Company Name,Status,Date Applied,Link,Notes\n"
        "Dev,Acorn Ltd,Applied,01/12/2026,,\n"
        "Tester,Birch,Phone Screen,2 Dec 2026,https://x.example/1?utm_source=a,Nice team\n"
        "Tester,Birch,Applied,2 Dec 2026,,\n"
        ",Cedar,Applied,,,\n"
        "Lead,Cedar,Dancing,,,\n"
        "Lead,Cedar,Applied,31/31/2026,,\n"
        "Lead,Cedar,Applied,,javascript:alert(1),\n"
        "Chef,Dune,,,,\n"
    )
    preview = (await client.post("/api/import/preview", json={"text": text})).json()
    assert preview["total_rows"] == 8 and preview["valid_rows"] == 4 and preview["duplicates"] == 2
    assert [e["row"] for e in preview["errors"]] == [5, 6, 7, 8]
    assert sum((await client.get("/api/applications/counts")).json().values()) == 1, "a preview saves nothing"
    done = (await client.post("/api/import", json={"text": text})).json()
    assert done["imported"] == 2 and done["skipped_duplicates"] == 2
    again = (await client.post("/api/import", json={"text": text})).json()
    assert again["imported"] == 0
    items = {i["title"]: i for i in (await client.get("/api/applications")).json()["items"]}
    assert items["Tester"]["applied_at"] == "2026-12-02" and items["Tester"]["url"] == "https://x.example/1"
    assert items["Chef"]["stage"] == "saved"
    notes = (await client.get(f"/api/applications/{items['Tester']['id']}/notes")).json()["items"]
    assert [n["body"] for n in notes] == ["Nice team"]


async def test_import_with_unknown_headers_uses_the_chosen_columns(sign_in: SignIn) -> None:
    client = await sign_in()
    body: dict[str, Any] = {"text": "foo,bar\nAcorn,Dev\n"}
    assert (await client.post("/api/import/preview", json=body)).json()["valid_rows"] == 0
    body["mapping"] = {"title": 1, "company": 0}
    assert (await client.post("/api/import", json=body)).json()["imported"] == 1
    body["mapping"] = {"title": 9}
    assert (await client.post("/api/import/preview", json=body)).status_code == 422


async def test_import_limits(sign_in: SignIn) -> None:
    client = await sign_in()
    rows = "".join(f"Role {n},Acorn\n" for n in range(5001))
    refused = await client.post("/api/import/preview", json={"text": f"title,company\n{rows}"})
    assert refused.status_code == 422 and "5001 rows" in refused.json()["error"]["message"]
    full = f"title,company\n{rows[: rows.rindex('Role 5000')]}"
    assert (await client.post("/api/import", json={"text": full})).json()["imported"] == 5000


async def test_an_account_has_a_storage_limit(sign_in: SignIn, monkeypatch: pytest.MonkeyPatch) -> None:
    client, other = await sign_in(), await sign_in()
    for module in (applications, import_export):
        monkeypatch.setattr(module, "MAX_APPLICATIONS", 2)
    first = await add(client, title="One")
    await client.delete(f"/api/applications/{first['id']}")
    two = {"text": "title,company\nTwo,Acorn\nThree,Acorn"}
    refused = await client.post("/api/import", json=two)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "limit_reached"
    await add(client, title="Two")
    full = await client.post("/api/applications", json={"title": "Three", "company": "Acorn"})
    assert full.status_code == 409 and full.json()["error"]["code"] == "limit_reached"
    assert (await other.post("/api/import", json=two)).json()["imported"] == 2


async def test_csv_export_is_safe_and_private(sign_in: SignIn) -> None:
    client, other = await sign_in(), await sign_in()
    await add(client, title="=cmd|' /C calc'!A0")
    await add(other, title="Private")
    rows = list(csv.DictReader(io.StringIO((await client.get("/api/export.csv")).text.removeprefix("\ufeff"))))
    assert [r["title"] for r in rows] == ["'=cmd|' /C calc'!A0"]


def owned_tables() -> dict[str, str]:
    """Each table that points to a user, with the column that does."""
    return {
        t.name: next(c.name for c in t.columns if any(f.target_fullname == "users.id" for f in c.foreign_keys))
        for t in Base.metadata.sorted_tables
        if any(f.target_fullname == "users.id" for c in t.columns for f in c.foreign_keys)
    }


async def test_json_export_covers_every_owned_table_without_secrets(sign_in: SignIn) -> None:
    client, other = await sign_in("me@example.com"), await sign_in("other@example.com")
    await fill(client)
    await fill(other)
    await client.post("/api/calendar")
    response = await client.get("/api/export.json")
    data = response.json()
    assert set(data) == set(owned_tables()) | {"users"}
    assert [u["email"] for u in data["users"]] == ["me@example.com"]
    assert len(data["interview_questions"]) == 1 and len(data["jobs"]) == 1
    assert "token_hash" not in response.text and "other@example.com" not in response.text


async def test_the_json_export_has_the_same_order_every_time(sign_in: SignIn) -> None:
    client = await sign_in()
    for title in ("One", "Two", "Three"):
        await add(client, title=title)
    before = [row["id"] for row in (await client.get("/api/export.json")).json()["applications"]]
    for changed in before[:2]:  # Postgres moves a changed row to another place in its file.
        move = {"version": 1, "stage": "screening", "applied_at": "2026-12-01"}
        assert (await client.post(f"/api/applications/{changed}/stage", json=move)).status_code == 200
    assert [row["id"] for row in (await client.get("/api/export.json")).json()["applications"]] == before


async def test_deleting_the_account_removes_everything_it_owns(sign_in: SignIn, db: AsyncSession) -> None:
    client, other = await sign_in("me@example.com"), await sign_in()
    await fill(client)
    await fill(other)
    feed = (await client.post("/api/calendar")).json()["url"]
    user_id = await db.scalar(select(User.id).where(User.email == "me@example.com"))
    assert (await client.request("DELETE", "/api/account", json={"confirm_email": "x@example.com"})).status_code == 422
    assert (await client.request("DELETE", "/api/account", json={"confirm_email": "ME@example.com"})).status_code == 204
    for name, column in owned_tables().items():
        table = Base.metadata.tables[name]
        left = await db.scalar(select(func.count()).select_from(table).where(table.c[column] == user_id))
        assert left == 0, name
    assert (await client.get("/api/home")).status_code == 401
    assert (await other.get(feed)).status_code == 404
    assert len((await other.get("/api/applications")).json()["items"]) == 1


async def test_a_deleted_account_can_be_found_after_a_restored_backup(
    sign_in: SignIn, db: AsyncSession, capsys: pytest.CaptureFixture[str]
) -> None:
    client = await sign_in("me@example.com")
    user_id = await db.scalar(select(User.id).where(User.email == "me@example.com"))
    await client.request("DELETE", "/api/account", json={"confirm_email": "me@example.com"})
    [line] = [line for line in capsys.readouterr().out.splitlines() if "account deleted" in line]
    assert str(user_id) in line and "me@example.com" not in line


async def test_deleting_the_account_removes_company_names_only_it_used(sign_in: SignIn, db: AsyncSession) -> None:
    client, other = await sign_in("me@example.com"), await sign_in()
    await add(client, company="Shared Ltd")
    await add(client, company="My secret client")
    await add(other, company="Shared Ltd")
    await client.request("DELETE", "/api/account", json={"confirm_email": "me@example.com"})
    assert list(await db.scalars(select(Company.name))) == ["Shared Ltd"]


async def test_account_routes_need_a_session(client: httpx.AsyncClient) -> None:
    for method, path in (
        ("GET", "/api/home"),
        ("GET", "/api/profile"),
        ("PATCH", "/api/profile"),
        ("GET", "/api/calendar"),
        ("POST", "/api/calendar"),
        ("DELETE", "/api/calendar"),
        ("GET", "/api/export.csv"),
        ("GET", "/api/export.json"),
    ):
        assert (await client.request(method, path, json={})).status_code == 401, path
    body = {"text": "title,company\nA,B"}
    assert (await client.post("/api/import", json=body)).status_code == 401
    assert (await client.request("DELETE", "/api/account", json={"confirm_email": "a@example.com"})).status_code == 401
