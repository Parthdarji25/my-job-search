"""Nobody reaches another person's records. The routes come from the app itself, so a new one cannot be forgotten."""

import uuid
from collections.abc import Iterator
from typing import Any

import httpx
from fastapi import FastAPI

from tests.conftest import SignIn
from tests.integration.conftest import RunAgent, UseAI, add_resume
from tests.integration.test_interviews import add_round, ask
from tests.integration.test_proposals import suggested

# Everything else needs a session.
OPEN = {
    "/api/auth/options",
    "/api/auth/visitor",
    "/api/auth/test",
    "/api/auth/sign-out",
    "/api/auth/{provider}/start",
    "/api/auth/{provider}/callback",
    "/api/calendar/{token}.ics",
    "/api/errors",
    "/api/health/live",
    "/api/health/ready",
    "/api/jobs",
    "/api/jobs/{job_id}",
    "/api/jobs/sitemap",
    "/api/jobs/sources",
}
MARK = "Marigold"
RESUME = {"name": "x", "data": {"contact": {}, "sections": []}}
# A valid body for each kind of input, so that nothing but the owner can be the reason for an answer.
BODIES: dict[str, Any] = {
    "": None,
    "ApplicationUpdate": {"version": 1, "title": "x"},
    "ContactIn": {"name": "x"},
    "InterviewFields": {"result": "failed"},
    "NoteIn": {"body": "x"},
    "PracticeAnswer": {"outcome": "good"},
    "QuestionsAdd": {"questions": ["x"]},
    "QuestionUpdate": {"topic": "x"},
    "ResumeIn": RESUME,
    "SavedSearchIn": {"name": "x", "filters": {}},
    "SaveJob": {},
    "StageChange": {"version": 1, "stage": "rejected"},
    "TaskUpdate": {"title": "x"},
    "VersionOnly": {"version": 1},
}


def routes(app: FastAPI) -> Iterator[tuple[str, str, str]]:
    """Method, address and the name of the input of every route."""
    for path, methods in app.openapi()["paths"].items():
        for method, about in methods.items():
            schema: dict[str, Any] = next(iter(about.get("requestBody", {}).get("content", {}).values()), {})
            yield method, path, schema.get("schema", {}).get("$ref", "").split("/")[-1]


async def test_every_private_route_needs_a_session(app: FastAPI, client: httpx.AsyncClient) -> None:
    found = {path for _, path, _ in routes(app)}
    assert found >= OPEN, "a route that no longer exists is still listed as open"
    for method, path, _ in routes(app):
        if path not in OPEN:
            address = path.replace("{provider}", "google").replace("{", "").replace("}", "")
            assert (await client.request(method, address)).status_code == 401, f"{method} {path}"


async def test_every_route_with_an_id_hides_another_persons_record(
    app: FastAPI, sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    owner, mine, run, approval = await suggested(sign_in, use_ai, run_agent)
    application = f"/api/applications/{mine['id']}"
    meeting = await add_round(owner, mine["id"])
    ids = {
        "application_id": mine["id"],
        "contact_id": (await owner.post(f"{application}/contacts", json={"name": MARK})).json()["id"],
        "interview_id": meeting["id"],
        "job_id": (await owner.get("/api/export.json")).json()["jobs"][0]["id"],
        "note_id": (await owner.post(f"{application}/notes", json={"body": MARK})).json()["id"],
        "proposal_id": run["proposal"]["id"],
        "question_id": (await ask(owner, meeting["id"], MARK))[0]["id"],
        "resume_id": (await add_resume(owner))["id"],
        "run_id": run["id"],
        "search_id": (await owner.post("/api/saved-searches", json=BODIES["SavedSearchIn"])).json()["id"],
        "task_id": (await owner.post("/api/tasks", json={"title": MARK})).json()["id"],
    }
    # region: stranger
    stranger = await sign_in()
    before = (await owner.get("/api/export.json")).json()
    for method, path, shape in routes(app):
        if "_id}" not in path:
            continue
        body = approval if path.endswith("/approve") else BODIES[shape]
        answer = await stranger.request(method, path.format(**ids), json=body)
        assert answer.status_code == 404, f"{method} {path} shows or changes another person's record"
        assert answer.json()["error"]["code"] == "not_found", f"{method} {path}"
        if method == "get" and not path.endswith("/file"):
            # A job that a person typed in belongs to an application. Job pages show it to nobody.
            expected = 404 if "{job_id}" in path else 200
            assert (await owner.get(path.format(**ids))).status_code == expected, f"{path}: what the owner gets"
    assert (await owner.get("/api/export.json")).json() == before, "the other person changed nothing"
    # endregion: stranger

    # What is deleted can be restored, but only by its owner.
    for path in sorted({path for _, path, _ in routes(app) if path.endswith("/restore")}, reverse=True):
        address = path.format(**ids)
        assert (await owner.delete(address.removesuffix("/restore"))).status_code < 300, path
        assert (await stranger.post(address)).status_code == 404, path
        assert (await owner.post(address)).status_code < 300, path


async def test_no_list_or_summary_holds_another_persons_records(
    app: FastAPI, sign_in: SignIn, use_ai: UseAI, run_agent: RunAgent
) -> None:
    owner, mine, _, _ = await suggested(sign_in, use_ai, run_agent)
    application = f"/api/applications/{mine['id']}"
    named = {"version": mine["version"], "title": MARK, "company": MARK, "source": MARK, "location": MARK}
    assert (await owner.patch(application, json=named)).status_code == 200
    meeting = await add_round(owner, mine["id"], starts_at="2026-12-28T09:00:00Z")
    await ask(owner, meeting["id"], MARK)
    await owner.post("/api/tasks", json={"title": MARK, "due_at": "2026-12-28T09:00:00Z"})
    await owner.post("/api/resumes", json={**RESUME, "name": MARK})
    await owner.post("/api/saved-searches", json={"name": MARK, "filters": {"q": MARK}})
    stranger, seen = await sign_in(), 0
    for method, path, _ in routes(app):
        if method != "get" or "{" in path:
            continue
        assert MARK not in (await stranger.get(path)).text, path
        seen += MARK in (await owner.get(path)).text
    assert seen >= 9, "the owner finds the records in most of these places"


async def test_an_unknown_id_and_another_persons_id_look_the_same(sign_in: SignIn) -> None:
    owner, stranger = await sign_in(), await sign_in()
    task = (await owner.post("/api/tasks", json={"title": MARK})).json()["id"]
    answers = [await stranger.get(f"/api/tasks/{which}") for which in (task, uuid.uuid4())]
    assert [answer.status_code for answer in answers] == [404, 404]
    texts = [{**answer.json()["error"], "request_id": ""} for answer in answers]
    assert texts[0] == texts[1]
