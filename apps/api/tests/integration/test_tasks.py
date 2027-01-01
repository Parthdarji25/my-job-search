import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, User
from tests.conftest import SignIn


async def test_task_life_cycle(sign_in: SignIn) -> None:
    client = await sign_in()
    made = await client.post("/api/tasks", json={"title": "  Send thanks ", "due_at": "2027-02-01T09:00:00+05:30"})
    assert made.status_code == 201 and made.json()["title"] == "Send thanks"
    url = f"/api/tasks/{made.json()['id']}"
    first = (await client.patch(url, json={"done": True})).json()
    again = (await client.patch(url, json={"done": True})).json()
    assert first["done_at"] and first["done_at"] == again["done_at"]
    assert again["due_at"] == made.json()["due_at"], "fields that were not sent stay the same"
    assert (await client.get("/api/tasks", params={"done": False})).json()["items"] == []
    assert (await client.delete(url)).status_code == 204
    assert (await client.get(url)).status_code == 404


async def test_invalid_task_input(sign_in: SignIn) -> None:
    client = await sign_in()
    for body in ({"title": " "}, {"title": "x", "due_at": "2027-02-01T09:00:00"}, {"title": "x", "user_id": "1"}):
        assert (await client.post("/api/tasks", json=body)).status_code == 422
    assert (await client.get("/api/tasks", params={"cursor": "broken"})).status_code == 422


async def test_pages_cover_every_task_once(sign_in: SignIn) -> None:
    client = await sign_in()
    made = {(await client.post("/api/tasks", json={"title": str(n)})).json()["id"] for n in range(5)}
    seen: list[str] = []
    cursor = None
    while True:
        page = (await client.get("/api/tasks", params={"limit": 2, **({"cursor": cursor} if cursor else {})})).json()
        seen += [t["id"] for t in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert len(seen) == 5 and set(seen) == made


async def test_another_users_task_is_not_found(sign_in: SignIn, db: AsyncSession) -> None:
    owner, stranger = await sign_in("owner@example.com"), await sign_in()
    task = (await owner.post("/api/tasks", json={"title": "Private"})).json()
    url = f"/api/tasks/{task['id']}"
    assert (await stranger.get(url)).status_code == 404
    assert (await stranger.patch(url, json={"title": "Changed"})).status_code == 404
    assert (await stranger.delete(url)).status_code == 404
    assert (await stranger.get("/api/tasks")).json()["items"] == []
    assert (await owner.get(url)).json()["title"] == "Private"

    user = await db.scalar(select(User).where(User.email == "owner@example.com"))
    assert user is not None
    application = Application(user_id=user.id, title="T", company="C", duplicate_key="k")
    db.add(application)
    await db.commit()
    body = {"title": "x", "application_id": str(application.id)}
    assert (await stranger.post("/api/tasks", json=body)).status_code == 404
    assert (await owner.post("/api/tasks", json=body)).status_code == 201


async def test_tasks_need_a_session(client: object, sign_in: SignIn) -> None:
    signed_out = await sign_in()
    signed_out.cookies.clear()
    url = f"/api/tasks/{uuid.uuid4()}"
    for method, path in (("GET", "/api/tasks"), ("POST", "/api/tasks"), ("GET", url), ("PATCH", url), ("DELETE", url)):
        assert (await signed_out.request(method, path, json={"title": "x"})).status_code == 401
