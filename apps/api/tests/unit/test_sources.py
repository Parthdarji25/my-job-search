import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, get_args

import httpx
import pytest
import respx

from app.core.config import Settings, get_settings
from app.core.skills import find_skills, own_spelling
from app.schemas.jobs import SourceName
from app.sources import http as source_http
from app.sources.adzuna import Adzuna
from app.sources.arbeitnow import Arbeitnow
from app.sources.ashby import Ashby
from app.sources.base import JobIn, Source
from app.sources.clean import job_type, moment, plain_text, safe_html, seniority
from app.sources.greenhouse import Greenhouse
from app.sources.http import SourceClient, SourceError
from app.sources.lever import Lever
from app.sources.registry import HOSTS, INFO, active_sources, companies
from app.sources.remotive import Remotive

FIXTURES = Path(__file__).parent.parent / "fixtures" / "sources"


class Recorded(SourceClient):
    """Answers every request with one recorded response."""

    def __init__(self, data: Any) -> None:
        super().__init__(httpx.AsyncClient(), HOSTS)
        self.data = data

    async def json(self, url: str, params: Any = None) -> Any:
        return self.data


async def read(source: type[Source], name: str, *args: Any, **kwargs: Any) -> list[JobIn]:
    data = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    adapter = source(Recorded(data), *args, **kwargs)
    return [adapter.normalize(raw) async for raw in adapter.fetch()]


async def test_greenhouse() -> None:
    backend, support, office = await read(Greenhouse, "greenhouse", "juniperkettle", company="Juniper Kettle")
    assert backend.external_id == "juniperkettle:4970739101"
    assert backend.url == "https://job-boards.greenhouse.io/juniperkettle/jobs/4970739101"
    assert (backend.location, backend.remote, backend.seniority) == ("Bengaluru, India", None, "senior")
    assert (backend.salary_min, backend.salary_max) == (Decimal(3_000_000), Decimal(4_500_000))
    assert (backend.salary_currency, backend.salary_period) == ("INR", "year")
    assert backend.posted_at == datetime(2026, 12, 14, 7, 49, 28, tzinfo=UTC)
    assert backend.skills == ["Python", "FastAPI", "PostgreSQL", "Kubernetes"]
    assert backend.html.startswith("<h3>About us</h3>")
    assert "We make kettles & teapots." in backend.text
    for bad in ("script", "alert", "onclick", "<img", "class="):
        assert bad not in backend.html
    # Two ranges belong to two places, so neither is shown as the salary.
    assert (support.remote, support.salary_min, support.salary_currency) == (True, None, None)
    assert (office.location, office.posted_at, office.remote) == (None, None, None)


async def test_lever() -> None:
    lead, analyst, recruiter = await read(Lever, "lever", "saffron", company="Saffron Lathe")
    assert lead.external_id == "saffron:d94595e4-4b11-4f9c-a08a-d1edb877698d"
    assert (lead.company, lead.location, lead.remote) == ("Saffron Lathe", "Pune, Mumbai", False)
    assert (lead.salary_min, lead.salary_max, lead.salary_period) == (Decimal(3_800_000), Decimal(5_200_000), "year")
    assert lead.skills == ["Terraform", "Kafka"]
    assert "javascript:" not in lead.html and "<h3>What you will do</h3>" in lead.html
    assert "The range depends on experience." in lead.text and "Good tea every day" in lead.text
    assert (analyst.remote, analyst.location, analyst.employment_type) == (True, None, "Contract")
    assert (recruiter.remote, recruiter.posted_at, recruiter.employment_type) == (None, None, None)


async def test_ashby_hides_unlisted_jobs() -> None:
    staff, weaver = await read(Ashby, "ashby", "brightwater", company="Brightwater Loom")
    assert (staff.remote, staff.location, staff.seniority) == (True, "Hyderabad, India, Berlin, Germany", "lead")
    assert (staff.salary_min, staff.salary_max) == (Decimal(150_000), Decimal(190_000))
    assert (staff.salary_currency, staff.salary_period) == ("USD", "year")
    assert (weaver.remote, weaver.employment_type, weaver.salary_min) == (None, "Contract", None)


async def test_arbeitnow() -> None:
    engineer, student, sales = await read(Arbeitnow, "arbeitnow")
    assert (engineer.external_id, engineer.company) == ("ml-engineer-berlin-66066", "Kupferfink Labs GmbH")
    assert (engineer.employment_type, engineer.remote, engineer.skills) == (
        "Full-time",
        False,
        ["Machine learning", "Python", "Docker"],
    )
    assert (student.seniority, student.location, student.employment_type) == ("intern", None, None)
    assert sales.posted_at == datetime.fromtimestamp(1798720812, UTC)


async def test_remotive_salary_text_is_never_turned_into_a_number() -> None:
    django, writer = await read(Remotive, "remotive")
    assert (django.remote, django.salary_min, django.location) == (True, None, "Worldwide")
    assert django.posted_at == datetime(2026, 12, 17, 8, 53, 56, tzinfo=UTC)
    assert (writer.location, writer.posted_at, writer.employment_type) == (None, None, "Contract")


async def test_adzuna_keeps_its_own_link_and_drops_estimated_salaries() -> None:
    data = json.loads((FIXTURES / "adzuna.json").read_text(encoding="utf-8"))
    adapter = Adzuna(Recorded(data), "in", app_id="id", app_key="key")
    raw = [job async for job in adapter.fetch()]
    developer, tester = adapter.normalize(raw[0]), adapter.normalize(raw[1])
    assert (developer.title, developer.company) == ("Python Developer", "Pebble and Rye Pvt Ltd")
    assert developer.url == "https://www.adzuna.in/land/ad/4511?se=abc&utm_medium=api&utm_source=xyz"
    assert (developer.salary_min, developer.salary_currency, developer.html) == (Decimal(1_200_000), "INR", "")
    assert (tester.seniority, tester.salary_min, tester.salary_currency) == ("junior", None, None)
    with pytest.raises(KeyError):
        adapter.normalize(raw[2])


async def test_a_feed_that_stops_early_says_how_far_back_it_goes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.sources.arbeitnow.MAX_PAGES", 2)
    data = json.loads((FIXTURES / "arbeitnow.json").read_text(encoding="utf-8"))
    more = Arbeitnow(Recorded({**data, "links": {"next": "https://www.arbeitnow.com/api/job-board-api?page=2"}}))
    assert len([raw async for raw in more.fetch()]) == 6
    assert more.covers_from == datetime.fromtimestamp(1798720812, UTC)
    whole = Arbeitnow(Recorded(data))
    assert len([raw async for raw in whole.fetch()]) == 3
    assert whole.covers_from is None


def job(**values: Any) -> JobIn:
    return JobIn(**{"external_id": "1", "company": "Acme", "title": "Engineer", "url": "https://x.example", **values})


def test_salary_without_a_currency_or_the_wrong_way_round_is_not_stated() -> None:
    for values in (
        {"salary_min": 10, "salary_max": 20},
        {"salary_min": 30, "salary_max": 20, "salary_currency": "INR", "salary_period": "year"},
    ):
        assert (job(**values).salary_min, job(**values).salary_currency, job(**values).salary_period) == (None,) * 3


def test_the_same_job_from_two_sources_has_one_key() -> None:
    one = job(company="Kupferfink Labs GmbH", title="ML Engineer ", location="Berlin")
    two = job(external_id="2", company="kupferfink labs", title="ml engineer", location="BERLIN", html="<p>x</p>")
    assert one.dedupe_key == two.dedupe_key and one.content_hash != two.content_hash
    bangalore, bengaluru = job(location="Bangalore, India"), job(location="Bengaluru, India")
    assert bangalore.dedupe_key == bengaluru.dedupe_key
    assert one.dedupe_key != job(company="Kupferfink Labs", title="ML Engineer", location="Munich").dedupe_key


def test_skills_are_words_and_not_parts_of_words() -> None:
    assert find_skills("Java, JavaScript and C++ on .NET; also R, Go and REST") == [
        "Java",
        "JavaScript",
        "C++",
        "ASP.NET",
        "R",
        "Go",
        "REST APIs",
    ]
    assert (
        find_skills("Payment rails. Excel at R&D, go beyond, and the rest. Go-to-market. Go above. At the helm.") == []
    )
    assert find_skills("React Native, SQL Server") == ["React Native", "SQL Server"]
    assert [own_spelling(s) for s in (" go ", "k8s", "Postgres", "Pottery")] == [
        "Go",
        "Kubernetes",
        "PostgreSQL",
        "Pottery",
    ]


def test_seniority_comes_only_from_the_title() -> None:
    levels = {
        "Sr. Python Developer": "senior",
        "Staff Engineer": "lead",
        "Engineering Manager, Payments": "manager",
        "Software Engineering Intern": "intern",
        "VP of Engineering": "director",
        "Software Engineer II": None,
        "Internal Tools Engineer": None,
        "Product Manager": None,
    }
    assert {title: seniority(title) for title in levels} == levels


def test_job_types_get_one_name() -> None:
    names = {
        "FullTime": "Full-time",
        "full_time": "Full-time",
        "EE Full-Time": "Full-time",
        "Permanent Employment": "Full-time",
        "Full-time contract": "Contract",
        "Working Student": "Internship",
        "PartTime": "Part-time",
        "CDI": "CDI",
        " ": None,
    }
    assert {value: job_type(value) for value in names} == names


def test_html_is_reduced_to_simple_formatting() -> None:
    dirty = '<h1>Hi</h1><div>One<br>two</div><p>&nbsp;</p><iframe src="https://x"></iframe>'
    dirty += '<a href="data:x">x</a><p style="x">ok</p>'
    assert safe_html(dirty) == '<h3>Hi</h3><p>One<br>two</p><a rel="noopener noreferrer nofollow">x</a><p>ok</p>'
    assert plain_text("<p>Fish &amp; chips</p><ul><li>a</li><li>b</li></ul>") == "Fish & chips\na\nb"
    assert len(safe_html("<p>" + "word " * 50_000 + "</p>")) < 61_000


def test_html_that_was_escaped_twice_is_shown_as_formatting_and_stays_safe() -> None:
    twice = (
        '&lt;div class="x"&gt;&lt;p&gt;Hello&amp;nbsp;you&lt;/p&gt;&lt;script&gt;alert(1)&lt;/script&gt;&lt;/div&gt;'
    )
    assert plain_text(safe_html(twice)) == "Hello you"
    assert "script" not in safe_html(twice) and "&lt;" not in safe_html(twice)
    assert safe_html("<p>We write &lt;div&gt; all day</p>") == "<p>We write &lt;div&gt; all day</p>"


def test_times_without_a_timezone_are_utc_and_bad_ones_are_empty() -> None:
    assert moment("2026-12-17T08:53:56") == datetime(2026, 12, 17, 8, 53, 56, tzinfo=UTC)
    assert moment(1793225157811) == datetime.fromtimestamp(1793225157.811, UTC)
    assert [moment(value) for value in ("soon", "", None, 0, {})] == [None] * 5


def make_client(waits: list[float]) -> SourceClient:
    async def sleep(seconds: float) -> None:
        waits.append(seconds)

    return SourceClient(httpx.AsyncClient(), frozenset({"api.lever.co"}), pause={"api.lever.co": 1.0}, sleep=sleep)


URL = "https://api.lever.co/v0/postings/acme"


@respx.mock
async def test_retries_wait_as_long_as_the_source_asks() -> None:
    waits: list[float] = []
    respx.get(URL).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "7"}),
            httpx.Response(503),
            httpx.Response(200, json=[1]),
        ]
    )
    client = make_client(waits)
    client.pause = {}
    assert await client.json(URL) == [1]
    assert waits[0] == 7.0 and 2.0 <= waits[1] <= 3.0


@respx.mock
async def test_requests_do_not_name_the_project_or_its_owner() -> None:
    route = respx.get(URL).mock(return_value=httpx.Response(200, json=[]))
    await make_client([]).json(URL)
    sent = route.calls.last.request
    assert sent.headers["User-Agent"] == "job-board-reader/1.0"
    assert get_settings().app_name.lower() not in str(sent.headers).lower()


@respx.mock
async def test_gives_up_after_three_tries_but_at_once_on_a_wrong_board() -> None:
    client = make_client([])
    down = respx.get(URL).mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(SourceError, match=r"no answer \(ConnectTimeout\)"):
        await client.json(URL)
    assert down.call_count == 3
    gone = respx.get(f"{URL}-gone").mock(return_value=httpx.Response(404))
    with pytest.raises(SourceError, match="answered 404"):
        await client.json(f"{URL}-gone")
    assert gone.call_count == 1


@respx.mock
async def test_requests_to_one_host_keep_their_distance() -> None:
    waits: list[float] = []
    respx.get(URL).mock(return_value=httpx.Response(200, json=[]))
    client = make_client(waits)
    await client.json(URL)
    await client.json(URL)
    assert len(waits) == 1 and 0.5 < waits[0] <= 1.0


@respx.mock
@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/v0",
        "http://api.lever.co/v0",
        "https://api.lever.co.evil.example/",
        "https://api.lever.co@evil.example/",
        "https://169.254.169.254/latest/meta-data",
    ],
)
async def test_only_allowed_hosts_are_reached(url: str) -> None:
    with pytest.raises(SourceError, match="allowed hosts"):
        await make_client([]).json(url)
    assert respx.calls.call_count == 0


@respx.mock
async def test_redirects_large_answers_and_broken_json_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    client = make_client([])
    respx.get(URL).mock(return_value=httpx.Response(302, headers={"Location": "https://evil.example/"}))
    with pytest.raises(SourceError, match="answered 302"):
        await client.json(URL)
    respx.get(URL).mock(return_value=httpx.Response(200, text="<html>maintenance</html>"))
    with pytest.raises(SourceError, match="not JSON"):
        await client.json(URL)
    monkeypatch.setattr(source_http, "MAX_BYTES", 10)
    with pytest.raises(SourceError, match="too large"):
        await client.json(URL)


def test_boards_are_many_unique_and_partly_in_india() -> None:
    boards = [(source, board) for source, found in companies().items() for board in found]
    tokens = [(source, str(board["token"]).lower()) for source, board in boards]
    assert len(boards) >= 40 and len(set(tokens)) == len(tokens)
    assert sum(bool(board.get("india")) for _, board in boards) >= 15
    assert all(board["name"] for _, board in boards)


def test_source_rules_match_their_terms() -> None:
    assert set(get_args(SourceName)) == set(INFO)
    assert {name for name, info in INFO.items() if info.public_only} == {"adzuna", "remotive"}
    assert {name for name, info in INFO.items() if info.attribution} == {"adzuna", "remotive", "arbeitnow"}
    assert "adzuna" not in active_sources(Settings())
    assert "adzuna" in active_sources(Settings(adzuna_app_id="id", adzuna_app_key="key"))  # type: ignore[arg-type]
