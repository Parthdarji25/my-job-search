"""Fictional listings for a local database that has no real ones."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.skills import find_skills
from app.models import Job
from app.services.ingestion import store_jobs
from app.sources.base import JobIn
from app.sources.clean import plain_text, safe_html, seniority
from app.sources.registry import INFO

MARK = "seed:"
TEAMS = {
    "Backend": (
        "You will build and run the services behind our product. The team owns its code from design to on-call.",
        ["Python and FastAPI", "PostgreSQL and Redis", "Docker, Kubernetes and AWS", "Clear writing and code review"],
    ),
    "AI": (
        "You will bring language models into daily use, with evaluations that show whether they help.",
        ["Python and LangGraph", "RAG with vector databases", "FastAPI and PostgreSQL", "Prompt engineering and LLMs"],
    ),
    "Data": (
        "You will keep the numbers of the company correct and easy to use.",
        ["SQL and dbt", "Airflow and Spark", "Python", "Data modeling"],
    ),
    "Web": (
        "You will build the screens our customers use all day.",
        ["TypeScript, React and Next.js", "Accessibility", "Playwright", "GraphQL"],
    ),
    "Other": (
        "You will help our customers and work with every team in the company.",
        ["Stakeholder management", "Excel", "Good written English"],
    ),
}
# title, company, place, remote, days since posting, team, yearly salary in lakh rupees or None, sources
ROWS: list[tuple[str, str, str | None, bool | None, int | None, str, tuple[int, int] | None, str]] = [
    ("Backend Engineer", "Juniper Kettle", "Bengaluru, India", False, 0, "Backend", (24, 36), "greenhouse arbeitnow"),
    ("AI Engineer", "Copper Finch Labs", "Remote, India", True, 1, "AI", (30, 48), "ashby"),
    ("Senior Backend Engineer", "Banyan Ledger", "Bengaluru, India", None, 1, "Backend", (42, 60), "lever"),
    ("Python Developer", "Marrow Lane Health", "Pune, India", False, 2, "Backend", None, "greenhouse"),
    ("Machine Learning Engineer", "Indigo Thimble", "Hyderabad, India", None, 2, "AI", (28, 40), "ashby"),
    ("Applied AI Engineer, Evaluation", "Tamarind Stack", "Bengaluru, India", False, 3, "AI", None, "greenhouse"),
    ("Data Engineer", "Saffron Lathe", "Mumbai, India", False, 3, "Data", (20, 32), "lever"),
    ("Frontend Engineer", "Brightwater Loom", "Remote, India", True, 4, "Web", (22, 34), "ashby"),
    ("Platform Engineer", "Quiet Turbine", "Berlin, Germany", True, 4, "Backend", None, "arbeitnow greenhouse"),
    ("Staff Engineer, Payments", "Banyan Ledger", "Gurugram, India", False, 5, "Backend", (70, 95), "lever"),
    (
        "Senior Backend Engineer, Payments Platform, Reconciliation and Settlement Services for Emerging Markets",
        "Velvet Anchor Logistics and Warehousing Solutions Private Limited",
        "Bengaluru, Hyderabad, Pune, Chennai and Remote within India",
        None,
        5,
        "Backend",
        (45, 65),
        "greenhouse",
    ),
    (
        "Engineering Manager, Data Platform",
        "Northbank Orchard",
        "London, United Kingdom",
        None,
        6,
        "Data",
        None,
        "ashby",
    ),
    ("Software Engineering Intern", "Juniper Kettle", "Bengaluru, India", False, 6, "Backend", None, "greenhouse"),
    ("Full Stack Developer", "Pebble and Rye", None, None, 7, "Web", None, "arbeitnow"),
    ("Django Developer", "Marrow Lane Health", "Worldwide", True, 7, "Backend", None, "remotive"),
    ("Customer Success Manager", "Saffron Lathe", "Mumbai, India", False, 8, "Other", None, "lever"),
    ("AI Engineer, Voice Agents", "Indigo Thimble", "Chennai, India", False, 9, "AI", (26, 38), "ashby"),
    ("Site Reliability Engineer", "Quiet Turbine", "Remote, Europe", True, 10, "Backend", None, "greenhouse"),
    ("Junior Python Developer", "Pebble and Rye", "Pune, India", False, 11, "Backend", (8, 12), "lever"),
    ("Data Analyst", "Northbank Orchard", "Delhi, India", False, 12, "Data", (10, 16), "greenhouse"),
    ("Technical Writer", "Tamarind Stack", "Worldwide", True, 13, "Other", None, "remotive"),
    ("Backend Engineer, Search", "Brightwater Loom", "Amsterdam, Netherlands", False, 15, "Backend", None, "ashby"),
    ("Product Designer", "Copper Finch Labs", "Bengaluru, India", None, 18, "Web", None, "greenhouse"),
    ("Backend Engineer, Internal Tools", "Juniper Kettle", "Remote, India", True, None, "Backend", None, "greenhouse"),
    ("مهندس برمجيات", "Saffron Lathe", "Dubai, United Arab Emirates", False, 21, "Backend", None, "lever"),
    ("Director of Engineering", "Banyan Ledger", "Mumbai, India", False, 24, "Backend", None, "lever"),
    ("Support Engineer", "Velvet Anchor Logistics", "Kolkata, India", False, 28, "Other", (6, 9), "greenhouse"),
]


def listing(number: int, row: tuple[Any, ...], source: str, now: datetime) -> JobIn:
    title, company, place, remote, days, team, pay, _ = row
    intro, needs = TEAMS[team]
    points = "".join(f"<li>{need}</li>" for need in needs)
    body = safe_html(
        f"<p>{company} is a fictional company. {intro}</p><h3>What you bring</h3><ul>{points}</ul>"
        "<h3>How we hire</h3><p>A short call, a technical talk about your own work, and a meeting with the team.</p>"
    )
    text = plain_text(body)
    return JobIn(
        external_id=f"{MARK}{number}",
        company=company,
        title=title,
        url=f"https://jobs.example.com/{source}/{number}",
        location=place,
        remote=remote,
        seniority=seniority(title),
        employment_type="Internship" if "Intern" in title.split() else "Full-time" if number % 4 else None,
        salary_min=Decimal(pay[0] * 100_000) if pay else None,
        salary_max=Decimal(pay[1] * 100_000) if pay else None,
        salary_currency="INR" if pay else None,
        salary_period="year" if pay else None,
        posted_at=None if days is None else now - timedelta(days=days, hours=3, minutes=number),
        html=body,
        text=text,
        skills=find_skills(text),
    )


async def seed_listings(db: AsyncSession) -> int:
    """Replace the fictional listings. Does nothing when the database holds real ones."""
    real = select(exists().where(Job.owner_user_id.is_(None), ~Job.external_id.startswith(MARK)))
    if await db.scalar(real):
        return 0
    await db.execute(delete(Job).where(Job.external_id.startswith(MARK)))
    now = datetime.now(UTC)
    by_source: dict[str, list[JobIn]] = {}
    for number, row in enumerate(ROWS):
        for source in row[-1].split():
            by_source.setdefault(source, []).append(listing(number, row, source, now))
    for source, jobs in by_source.items():
        await store_jobs(db, INFO[source], jobs, now, 10_000)
    await db.commit()
    return sum(len(jobs) for jobs in by_source.values())
