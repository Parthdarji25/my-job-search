import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx
from fastapi import FastAPI
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.text import digest, normalize, normalize_company
from app.models import Application, Company, Job, JobDescription, SavedSearch

SignIn = Callable[..., Awaitable[httpx.AsyncClient]]
NOW = datetime.now(UTC)


@pytest.fixture
def add(db: AsyncSession) -> Callable[..., Awaitable[Job]]:
    """Store one listing, as ingestion would."""

    async def store(title: str = "Backend Engineer", company: str = "Acme", text: str = "", **values: Any) -> Job:
        key = normalize_company(company)
        owner = await db.scalar(select(Company).where(Company.normalized_name == key))
        if owner is None:
            owner = Company(name=company, normalized_name=key)
            db.add(owner)
            await db.flush()
        base = {
            "source": "greenhouse",
            "external_id": uuid.uuid4().hex,
            "url": f"https://jobs.example.com/{uuid.uuid4().hex}",
            "posted_at": NOW - timedelta(days=1),
            "content_hash": "x",
            "dedupe_key": digest(key, normalize(title), normalize(values.get("location") or "")),
            "search_text": f"{company} {values.get('location') or ''} {text}",
        }
        job = Job(title=title, company_id=owner.id, **{**base, **values})
        db.add(job)
        await db.flush()
        db.add(JobDescription(job_id=job.id, html=f"<p>{text}</p>", text=text))
        await db.commit()
        return job

    return store


Add = Callable[..., Awaitable[Job]]


@pytest.fixture
async def outside(app: FastAPI) -> AsyncIterator[respx.MockRouter]:
    """The app's connection to job sources, with every answer written by the test."""
    async with httpx.AsyncClient() as http, respx.mock as router:
        app.state.http = http
        yield router


async def titles(client: httpx.AsyncClient, path: str = "/api/jobs", **params: Any) -> list[str]:
    response = await client.get(path, params=params)
    assert response.status_code == 200, response.text
    return [item["title"] for item in response.json()["items"]]


async def test_search_needs_no_login_and_filters(client: httpx.AsyncClient, add: Add) -> None:
    await add("Python Developer", location="Bengaluru, India", seniority="senior", remote=False)
    await add("Data Analyst", location="Remote, Germany", remote=True, text="Some Python", source="lever")
    await add("Recruiter", location=None, posted_at=NOW - timedelta(days=20))
    await add("Closed Role", closed_at=NOW)
    pay = {"salary_currency": "INR", "salary_period": "year"}
    await add("Paid Role", salary_min=2_000_000, salary_max=3_000_000, posted_at=NOW - timedelta(days=5), **pay)
    await add("Hourly Role", salary_max=9_000_000, salary_currency="INR", salary_period="hour", posted_at=None)

    everything = await titles(client)
    assert everything[0] == "Hourly Role", "a job without a posting date counts from the day it was found"
    assert set(everything) == {"Python Developer", "Data Analyst", "Recruiter", "Paid Role", "Hourly Role"}
    # The title counts more than the description.
    assert await titles(client, q="python") == ["Python Developer", "Data Analyst"]
    assert await titles(client, location="bangalore") == ["Python Developer"]
    assert await titles(client, location="India") == ["Python Developer"]
    assert await titles(client, remote=True) == ["Data Analyst"]
    assert await titles(client, seniority="senior") == ["Python Developer"]
    assert await titles(client, source="lever") == ["Data Analyst"]
    assert "Recruiter" not in await titles(client, posted_days=7)
    assert await titles(client, salary_min=2_500_000, salary_currency="INR") == ["Paid Role"]
    assert await titles(client, salary_min=2_500_000, salary_currency="USD") == []


async def test_search_refuses_bad_filters(client: httpx.AsyncClient) -> None:
    for params in (
        {"salary_min": 5},
        {"source": "linkedin"},
        {"limit": 1000},
        {"cursor": "broken"},
        {"unknown": "x"},
        {"seniority": "king"},
    ):
        response = await client.get("/api/jobs", params=params)
        assert response.status_code == 422, params
        assert response.json()["error"]["message"]
    for odd in ("'; drop table jobs; --", '"unclosed', "a & | !", "(", "\\", "%"):
        assert await titles(client, q=odd, location=odd) == []


async def test_pages_follow_each_other_without_gaps(client: httpx.AsyncClient, add: Add) -> None:
    same_time = NOW - timedelta(hours=3)
    for n in range(7):
        await add(f"Engineer {n}", posted_at=same_time)
    await add("Cook", text="works with an engineer")
    for params in ({}, {"q": "engineer"}):
        seen: list[str] = []
        cursor = None
        while True:
            page = (
                await client.get("/api/jobs", params={**params, "limit": 3, **({"cursor": cursor} if cursor else {})})
            ).json()
            assert page["total"] == (8 if cursor is None else None)
            seen += [item["title"] for item in page["items"]]
            if not (cursor := page["next_cursor"]):
                break
        assert len(seen) == len(set(seen)) == 8
    assert seen[-1] == "Cook"


async def test_one_job_from_several_sources_is_one_result(client: httpx.AsyncClient, add: Add) -> None:
    first = await add("ML Engineer", "Kupferfink GmbH", location="Berlin")
    await add("ML Engineer", "Kupferfink", location="berlin", source="arbeitnow", posted_at=NOW)
    await add("ML Engineer", "Kupferfink", location="Berlin", source="remotive", public_only=True, posted_at=NOW)
    await add("ML Engineer", "Kupferfink", location="Munich", posted_at=NOW - timedelta(days=9))
    page = (await client.get("/api/jobs")).json()
    assert page["total"] == 2
    top = page["items"][0]
    assert [source["label"] for source in top["sources"]] == ["Arbeitnow", "Greenhouse", "Remotive"]
    assert top["sources"][2]["attribution"] is True
    detail = (await client.get(f"/api/jobs/{first.id}")).json()
    assert len(detail["sources"]) == 3
    # The group stays visible when a filter fits only one of its listings.
    assert len(await titles(client, source="greenhouse")) == 2


async def test_manual_jobs_are_never_public(client: httpx.AsyncClient, sign_in: SignIn, db: AsyncSession) -> None:
    owner, other = await sign_in(), await sign_in()
    await owner.post("/api/applications", json={"title": "Secret Role", "company": "Hidden"})
    job = await db.scalar(select(Job).where(Job.source == "manual"))
    assert job is not None
    for person in (client, other, owner):
        assert await titles(person, q="secret") == []
        assert (await person.get(f"/api/jobs/{job.id}")).status_code == 404
    assert await titles(other, "/api/feed") == []
    assert (await other.get(f"/api/feed/{job.id}")).status_code == 404
    assert (await other.post(f"/api/jobs/{job.id}/save", json={})).status_code == 404
    assert (await client.get("/api/jobs/sitemap")).json() == []


async def test_restricted_sources_stay_out_of_everything_signed_in(
    client: httpx.AsyncClient, sign_in: SignIn, add: Add, db: AsyncSession
) -> None:
    job = await add("Django Developer", "Marrow", "Python", source="remotive", public_only=True, skills=["Python"])
    person = await sign_in()
    await person.patch("/api/profile", json={"skills": ["Python"], "target_roles": ["Django Developer"]})
    search = (await person.post("/api/saved-searches", json={"name": "All", "filters": {"q": "django"}})).json()
    await db.execute(update(SavedSearch).values(last_seen_at=NOW - timedelta(days=2)))
    await db.commit()

    assert await titles(client, q="django") == ["Django Developer"]
    assert (await client.get(f"/api/jobs/{job.id}")).json()["structured_data"] is False
    assert await titles(person, "/api/feed") == []
    assert await titles(person, "/api/feed", source="remotive") == []
    assert (await person.get(f"/api/feed/{job.id}")).status_code == 404
    found = (await person.get("/api/saved-searches")).json()
    assert [(s["id"], s["new_jobs"]) for s in found] == [(search["id"], 0)]
    assert (await client.get("/api/jobs/sitemap")).json() == []


async def test_saving_a_restricted_job_keeps_only_title_company_and_link(sign_in: SignIn, add: Add) -> None:
    facts = {"location": "Worldwide", "remote": True, "employment_type": "Full-time", "salary_max": 5}
    job = await add(
        "Writer", "Marrow", "Long text", source="remotive", public_only=True, salary_currency="USD", **facts
    )
    person = await sign_in()
    saved = (await person.post(f"/api/jobs/{job.id}/save", json={})).json()
    assert saved["already_tracked"] is False
    kept = {name for name, value in saved["application"].items() if value not in (None, [], 0)}
    assert kept == {
        "id",
        "title",
        "company",
        "url",
        "stage",
        "version",
        "position",
        "stage_changed_at",
        "created_at",
        "updated_at",
    }
    again = (await person.post(f"/api/jobs/{job.id}/save", json={})).json()
    assert again["already_tracked"] and again["application"]["id"] == saved["application"]["id"]


async def test_saving_a_listing_takes_one_request(sign_in: SignIn, add: Add, db: AsyncSession) -> None:
    job = await add(
        "Backend Engineer", "Acme", "Write Python", location="Pune", remote=True, employment_type="Full-time"
    )
    person, other = await sign_in(), await sign_in()
    await person.patch("/api/profile", json={"target_roles": ["Backend Engineer"]})
    saved = (await person.post(f"/api/jobs/{job.id}/save", json={})).json()
    application = saved["application"]
    shown = {name: application[name] for name in ("stage", "source", "work_mode", "location", "description", "url")}
    assert shown == {
        "stage": "saved",
        "source": "Greenhouse",
        "work_mode": "remote",
        "location": "Pune",
        "description": "Write Python",
        "url": job.url,
    }
    again = (await person.post(f"/api/jobs/{job.id}/save", json={})).json()
    assert again["already_tracked"] and again["application"]["id"] == application["id"]
    [item] = (await person.get("/api/feed")).json()["items"]
    assert item["application_id"] == application["id"]
    assert (await person.get(f"/api/feed/{job.id}")).json()["application_id"] == application["id"]
    assert (await other.get(f"/api/feed/{job.id}")).json()["application_id"] is None
    # After deleting it, the job can be saved again.
    await person.delete(f"/api/applications/{application['id']}")
    assert (await person.post(f"/api/jobs/{job.id}/save", json={})).json()["already_tracked"] is False
    assert await db.scalar(select(func.count()).select_from(Application)) == 2


async def test_saving_a_similar_job_asks_first(sign_in: SignIn, add: Add) -> None:
    person = await sign_in()
    await person.post("/api/applications", json={"title": "backend engineer", "company": "Acme Inc"})
    job = await add("Backend Engineer", "Acme", location="Pune")
    refused = await person.post(f"/api/jobs/{job.id}/save", json={})
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "duplicate")
    allowed = await person.post(f"/api/jobs/{job.id}/save", json={"allow_duplicate": True})
    assert allowed.json()["already_tracked"] is False


async def test_a_closed_listing_keeps_its_application(sign_in: SignIn, add: Add, db: AsyncSession) -> None:
    job = await add("Backend Engineer")
    person = await sign_in()
    application = (await person.post(f"/api/jobs/{job.id}/save", json={})).json()["application"]
    await db.execute(update(Job).where(Job.id == job.id).values(closed_at=NOW))
    await db.commit()
    [item] = (await person.get("/api/applications")).json()["items"]
    assert (item["id"], item["listing_closed"]) == (application["id"], True)
    assert (await person.get(f"/api/applications/{application['id']}")).json()["listing_closed"] is True
    detail = (await person.get(f"/api/jobs/{job.id}")).json()
    assert detail["closed_at"] and detail["sources"][0]["closed"] is True
    assert await titles(person) == []


async def test_no_results_names_the_filter_to_remove(client: httpx.AsyncClient, sign_in: SignIn, add: Add) -> None:
    await add("Python Developer", location="Pune")
    await add("Python Tester", location="Pune")
    await add("Cook", location="Oslo", remote=True)
    page = (await client.get("/api/jobs", params={"q": "python", "location": "Oslo"})).json()
    assert page["suggestions"] == [{"filter": "location", "jobs": 2}, {"filter": "q", "jobs": 1}]
    assert (await client.get("/api/jobs", params={"q": "astronaut", "location": "Oslo"})).json()["suggestions"] == [
        {"filter": "q", "jobs": 1}
    ]
    person = await sign_in()
    feed = (await person.get("/api/feed", params={"q": "python", "location": "Oslo"})).json()
    assert feed["suggestions"][0]["filter"] == "location"


async def test_feed_orders_by_score_and_explains_it(sign_in: SignIn, add: Add) -> None:
    await add("Backend Engineer", "Best", skills=["Python", "PostgreSQL", "Docker", "Kafka"], location="Bengaluru")
    await add("Backend Engineer", "Good", skills=["Python", "Java", "Kafka", "Redis"], location="Oslo")
    await add("Accountant", "None", skills=["Excel"], location="Bengaluru")
    person = await sign_in()
    empty = (await person.get("/api/feed")).json()
    assert empty["profile_ready"] is False and len(empty["items"]) == 3
    assert [item["match"] for item in empty["items"]] == [None, None, None]
    assert (await person.get(f"/api/feed/{empty['items'][0]['id']}")).json()["match"] is None
    await person.patch(
        "/api/profile",
        json={
            "skills": ["python", "postgres", "docker"],
            "target_roles": ["Backend Developer"],
            "remote_ok": False,
            "target_locations": ["Bangalore"],
        },
    )
    feed = (await person.get("/api/feed")).json()
    assert [item["company"] for item in feed["items"]] == ["Best", "Good"]
    best = feed["items"][0]["match"]
    assert (best["matched_skills"], best["missing_skills"]) == (["Python", "PostgreSQL", "Docker"], ["Kafka"])
    assert best["parts"] == {"meaning": None, "skills": 75, "fit": 100}
    assert best["score"] == round((35 * 0.75 + 15 * 1) / 50 * 100) > feed["items"][1]["match"]["score"]
    pages = [(await person.get("/api/feed", params={"limit": 1})).json()]
    pages.append((await person.get("/api/feed", params={"limit": 1, "cursor": pages[0]["next_cursor"]})).json())
    assert [page["items"][0]["company"] for page in pages] == ["Best", "Good"]
    assert pages[1]["next_cursor"] is None


async def test_saved_searches_count_new_jobs_until_opened(sign_in: SignIn, add: Add, db: AsyncSession) -> None:
    person = await sign_in()
    made = await person.post("/api/saved-searches", json={"name": "Python in India", "filters": {"q": "python"}})
    assert made.status_code == 201
    search = made.json()
    await db.execute(update(SavedSearch).values(last_seen_at=NOW - timedelta(hours=5)))
    await db.commit()
    await add("Python Developer", "One", created_at=NOW - timedelta(hours=1))
    await add("Python Developer", "One", source="lever", created_at=NOW - timedelta(hours=1))
    await add("Python Developer", "Old", created_at=NOW - timedelta(hours=9))
    await add("Cook", "Two", created_at=NOW - timedelta(hours=1))
    assert (await person.get("/api/saved-searches")).json()[0]["new_jobs"] == 1
    await person.post(f"/api/saved-searches/{search['id']}/seen")
    assert (await person.get("/api/saved-searches")).json()[0]["new_jobs"] == 0
    changed = await person.put(
        f"/api/saved-searches/{search['id']}", json={"name": "Remote", "filters": {"remote": True, "location": " "}}
    )
    assert changed.json()["filters"]["remote"] is True and changed.json()["filters"]["location"] is None
    assert (await person.delete(f"/api/saved-searches/{search['id']}")).status_code == 204
    assert (await person.get("/api/saved-searches")).json() == []


async def test_saved_searches_belong_to_one_person(sign_in: SignIn) -> None:
    owner, other = await sign_in(), await sign_in()
    body = {"name": "Mine", "filters": {}}
    search = (await owner.post("/api/saved-searches", json=body)).json()
    path = f"/api/saved-searches/{search['id']}"
    assert (await other.get("/api/saved-searches")).json() == []
    assert (await other.put(path, json=body)).status_code == 404
    assert (await other.post(f"{path}/seen")).status_code == 404
    assert (await other.delete(path)).status_code == 404
    for _ in range(19):
        assert (await owner.post("/api/saved-searches", json=body)).status_code == 201
    full = await owner.post("/api/saved-searches", json=body)
    assert (full.status_code, full.json()["error"]["code"]) == (409, "conflict")
    bad = await owner.post("/api/saved-searches", json={"name": "x", "filters": {"user_id": "1"}})
    assert bad.status_code == 422


async def test_signed_in_routes_need_a_session(client: httpx.AsyncClient, add: Add) -> None:
    job = await add()
    search = f"/api/saved-searches/{uuid.uuid4()}"
    body = {"name": "x", "filters": {}}
    calls = [
        client.get("/api/feed"),
        client.get(f"/api/feed/{job.id}"),
        client.post(f"/api/jobs/{job.id}/save", json={}),
        client.post("/api/job-links", json={"url": "https://jobs.lever.co/a/1"}),
        client.get("/api/saved-searches"),
        client.post("/api/saved-searches", json=body),
        client.put(search, json=body),
        client.post(f"{search}/seen"),
        client.delete(search),
    ]
    assert [(await call).status_code for call in calls] == [401] * len(calls)


async def test_credits_name_every_source(client: httpx.AsyncClient) -> None:
    credits = {c["name"]: c for c in (await client.get("/api/jobs/sources")).json()}
    assert set(credits) == {"greenhouse", "lever", "ashby", "arbeitnow", "adzuna", "remotive"}
    assert credits["adzuna"]["active"] is False and credits["remotive"]["attribution"] is True


async def test_sitemap_lists_open_jobs(client: httpx.AsyncClient, add: Add) -> None:
    job = await add()
    await add("Gone", closed_at=NOW)
    assert [entry["id"] for entry in (await client.get("/api/jobs/sitemap")).json()] == [str(job.id)]


async def test_a_job_link_fills_the_form(sign_in: SignIn, outside: respx.MockRouter) -> None:
    person = await sign_in()
    listing = {
        "id": 7,
        "title": "Platform Engineer",
        "company_name": "Juniper Kettle",
        "absolute_url": "https://boards.greenhouse.io/kettle/jobs/7",
        "location": {"name": "Remote, India"},
        "content": "&lt;p&gt;Run Kafka&lt;/p&gt;",
    }
    route = outside.get("https://boards-api.greenhouse.io/v1/boards/kettle/jobs/7")
    route.mock(return_value=httpx.Response(200, json=listing))
    link = {"url": "https://boards.greenhouse.io/kettle/jobs/7?utm_source=mail"}
    read = (await person.post("/api/job-links", json=link)).json()
    assert read["supported"] is True and read["url"] == "https://boards.greenhouse.io/kettle/jobs/7"
    assert (read["title"], read["company"], read["work_mode"]) == ("Platform Engineer", "Juniper Kettle", "remote")
    assert (read["source"], read["description"]) == ("Greenhouse", "Run Kafka")
    assert (await person.get("/api/applications")).json()["items"] == [], "reading a link saves nothing"
    route.mock(return_value=httpx.Response(404))
    assert (await person.post("/api/job-links", json=link)).status_code == 404
    # One quick try for a waiting person, and an error that does not look like our own server being down.
    asked = route.call_count
    for answer in (httpx.Response(503), httpx.Response(200, json={"id": 7})):
        route.mock(return_value=answer)
        failed = await person.post("/api/job-links", json=link)
        assert (failed.status_code, failed.json()["error"]["code"]) == (502, "no_answer")
    assert route.call_count == asked + 2


async def test_other_links_are_never_fetched(sign_in: SignIn, outside: respx.MockRouter) -> None:
    person = await sign_in()
    for url in ("https://www.linkedin.com/jobs/view/1", "http://127.0.0.1:8100/api/live", "https://jobs.lever.co/"):
        read = (await person.post("/api/job-links", json={"url": url})).json()
        assert (read["supported"], read["url"], read["title"]) == (False, url, None)
    assert outside.calls.call_count == 0
