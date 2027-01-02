"""Fill a local database with realistic, fictional data: python -m app.jobs.seed [--extra 1000]

Sign in on the test form with demo@example.com. Running it again replaces that user's data.
It also adds fictional listings, unless real ones are stored.
"""

import argparse
import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, insert, literal, select, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.loop import new_event_loop
from app.jobs.seed_ai import seed_ai
from app.jobs.seed_listings import seed_listings
from app.models import Application, ApplicationEvent, Contact, Note, SavedSearch, User
from app.schemas.account import ProfileUpdate
from app.schemas.applications import ApplicationCreate, Stage, StageChange
from app.schemas.details import ContactIn, NoteIn
from app.schemas.interviews import InterviewFields, QuestionUpdate
from app.schemas.jobs import JobFilters
from app.schemas.tasks import TaskCreate
from app.services.applications import ApplicationService
from app.services.auth import AuthService
from app.services.details import DetailService
from app.services.interviews import InterviewService
from app.services.oauth import Identity
from app.services.profile import ProfileService
from app.services.reminders import ReminderService

EMAIL = "demo@example.com"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "db"}

TITLES = [
    "Backend Engineer",
    "Python Developer",
    "AI Engineer",
    "Senior Backend Engineer, Payments Platform and Reconciliation Services",
    "Machine Learning Engineer",
    "Full Stack Developer",
    "Platform Engineer",
    "Data Engineer",
    "Software Engineer II",
    "Applied AI Engineer",
]
COMPANIES = [
    "Juniper Kettle",
    "Saffron Lathe",
    "Brightwater Loom",
    "Copper Finch Labs",
    "Tamarind Stack",
    "Northbank Orchard",
    "Velvet Anchor Logistics and Warehousing Solutions Private Limited",
    "Pebble and Rye",
    "Indigo Thimble",
    "Marrow Lane Health",
    "Quiet Turbine",
    "Banyan Ledger",
]
PLACES = ["Bengaluru", "Remote, India", None, "Pune", "Hyderabad", "Berlin", "Mumbai", None]
# Referrals get more answers than job boards, so the sources differ as they do in a real search.
SOURCES = ["LinkedIn", "Naukri", "LinkedIn", "Company site", None, "LinkedIn", "Referral"]
ANSWERED_SOURCES = ["Referral", "LinkedIn", "Company site", "Referral", None]
# 60 applications. Most are early in the funnel, as in a real search.
STAGE_COUNTS: dict[Stage, int] = {
    "saved": 14,
    "applied": 18,
    "screening": 6,
    "interview": 6,
    "offer": 2,
    "accepted": 1,
    "rejected": 10,
    "withdrawn": 3,
}
PATH: list[Stage] = ["applied", "screening", "interview", "offer"]
STEPS: dict[Stage, list[Stage]] = {
    "saved": [],
    "applied": PATH[:1],
    "screening": PATH[:2],
    "interview": PATH[:3],
    "offer": PATH,
    "accepted": [*PATH, "accepted"],
    "rejected": [*PATH[:2], "rejected"],
    "withdrawn": [*PATH[:1], "withdrawn"],
}
DESCRIPTION = """You will build and run the Python services behind our product, and own one area from design to on-call.

What you will do
- Design and build APIs in Python and FastAPI
- Look after data models in PostgreSQL and keep queries fast
- Use Redis for caching and background work
- Take part in on-call, about one week in six

What you bring
- 3 years or more of backend work in Python
- Tests are part of how you write code
- You have run services in Docker. Kubernetes is a plus
- You explain your choices clearly in writing

How we hire
A short call, a technical talk about your own work, and a meeting with the team."""
QUESTIONS = [
    ("How does a database index speed up a query, and when does it not help?", "Databases", "okay"),
    ("Explain the difference between a process and a thread.", "Operating systems", "good"),
    ("Design a rate limiter for a public API.", "System design", "poor"),
    ("How would you make a payment endpoint safe to retry?", "APIs", "okay"),
    ("What happens when two users update the same row?", "Databases", "poor"),
    ("Tell me about a time you disagreed with your team.", "Teamwork", "good"),
    ("What does the GIL mean for a Python service?", "Python", "okay"),
    ("Why do you want to leave your job?", None, "good"),
]


def refuse_unsafe(settings: Settings) -> None:
    """Seeding deletes and recreates a user, so it only runs against a local development database."""
    host = make_url(settings.database_url.get_secret_value()).host
    if settings.env != "development" or host not in LOCAL_HOSTS:
        raise SystemExit("The seed only runs with ENV=development and a local database.")


def dated_steps(number: int, steps: list[Stage], applied: datetime, now: datetime) -> list[tuple[Stage, datetime]]:
    """When each step happened. Every second job was saved a few days before the person applied."""
    if not steps:
        return [("saved", applied)]
    first: list[tuple[Stage, datetime]] = [("applied", applied)]
    if number % 2:
        first.insert(0, ("saved", applied - timedelta(days=1 + number % 6)))
    later, last = steps[1:], (now - applied) * 0.65
    uneven = 0.7 + (number % 4) / 5
    return first + [(step, applied + last * (n / len(later)) ** uneven) for n, step in enumerate(later, start=1)]


async def add_application(db: AsyncSession, user_id: uuid.UUID, number: int, stage: Stage) -> uuid.UUID:
    service = ApplicationService(db)
    steps = STEPS[stage]
    if stage == "rejected" and number % 3:
        steps = ["applied", "rejected"]
    age = 4 + (number * 7) % 50
    now = datetime.now(UTC)
    place = PLACES[number % len(PLACES)]
    data = ApplicationCreate(
        title=TITLES[number % len(TITLES)],
        company=COMPANIES[number % len(COMPANIES)],
        stage=steps[0] if steps else "saved",
        applied_at=(now - timedelta(days=age)).date() if steps else None,
        applied_via="Company site" if steps and number % 3 else None,
        location=place,
        work_mode="remote" if place and place.startswith("Remote") else None,
        source=(sources := ANSWERED_SOURCES if len(steps) > 2 else SOURCES)[number % len(sources)],
        url=f"https://jobs.example.com/{number}" if number % 4 else None,
        salary_min=1_800_000 + number * 10_000 if number % 3 == 0 else None,
        salary_max=2_600_000 + number * 10_000 if number % 3 == 0 else None,
        salary_currency="INR" if number % 3 == 0 else None,
        salary_period="year" if number % 3 == 0 else None,
        description=DESCRIPTION if number % 2 else None,
        allow_duplicate=True,
    )
    application = await service.create(user_id, data)
    version = application.version
    for step in steps[1:]:
        version = (
            await service.change_stage(user_id, application.id, StageChange(version=version, stage=step))
        ).version
    # All of this was recorded just now. It gets dates between the day of applying and a few days ago, so waiting
    # times look real. History cannot be changed, so it is written again.
    dated = dated_steps(number, steps, now - timedelta(days=age), now)
    await db.execute(delete(ApplicationEvent).where(ApplicationEvent.application_id == application.id))
    previous: Stage | None = None
    for step, at in dated:
        values = {"kind": "stage_changed" if previous else "created", "from_stage": previous, "to_stage": step}
        db.add(ApplicationEvent(user_id=user_id, application_id=application.id, created_at=at, **values))
        previous = step
    last = dated[-1][1]
    await db.execute(
        update(Application)
        .where(Application.id == application.id)
        .values(stage_changed_at=last, updated_at=last, created_at=dated[0][1])
    )
    await db.commit()
    return application.id


async def add_interviews(db: AsyncSession, user_id: uuid.UUID, application_id: uuid.UUID, number: int) -> None:
    service = InterviewService(db)
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    past = now - timedelta(days=3 + number)
    await service.add_round(
        user_id,
        application_id,
        InterviewFields(
            kind="hr", mode="phone", starts_at=past - timedelta(days=4), timezone="Asia/Kolkata", result="passed"
        ),
    )
    first = await service.add_round(
        user_id,
        application_id,
        InterviewFields(
            kind="technical",
            mode="video",
            starts_at=past,
            ends_at=past + timedelta(hours=1),
            timezone="Asia/Kolkata",
            interviewer="R. Menon" if number % 2 else None,
            result="passed",
        ),
    )
    if number % 3:
        chosen = QUESTIONS[number % 3 : 5 + number % 4]
        added = await service.add_questions(user_id, first.id, [question for question, _, _ in chosen])
        for index, (row, (question, topic, outcome)) in enumerate(zip(added, chosen, strict=True)):
            # The same question goes better after some interviews.
            outcome = outcome if number < 3 else ("good", "okay", "poor", "good")[(number + index) % 4]
            await service.update_question(
                user_id,
                row.id,
                QuestionUpdate.model_validate(
                    {
                        "question": question,
                        "topic": topic,
                        "outcome": outcome,
                        "practice_again": outcome == "poor",
                        "my_answer": "I explained the idea with an example from my last project.",
                    }
                ),
            )
    start = now + timedelta(days=1 + number, hours=3)
    await service.add_round(
        user_id,
        application_id,
        InterviewFields(
            kind="system_design",
            mode="video",
            starts_at=start,
            ends_at=start + timedelta(hours=1),
            timezone="Asia/Kolkata",
        ),
    )


async def seed(db: AsyncSession, settings: Settings, extra: int) -> tuple[uuid.UUID, dict[Stage, list[uuid.UUID]]]:
    await db.execute(delete(User).where(User.email == EMAIL))
    await db.commit()
    user, _ = await AuthService(db, settings).sign_in(Identity("test", EMAIL, EMAIL, "Demo User"))
    await ProfileService(db).update(
        user.id,
        ProfileUpdate(
            timezone="Asia/Kolkata",
            target_roles=["Backend Engineer", "AI Engineer"],
            target_locations=["Bengaluru", "Remote"],
            skills=["Python", "FastAPI", "PostgreSQL"],
            setup_done=True,
        ),
    )
    ids: dict[Stage, list[uuid.UUID]] = {}
    number = 0
    for stage, count in STAGE_COUNTS.items():
        for _ in range(count):
            ids.setdefault(stage, []).append(await add_application(db, user.id, number, stage))
            number += 1
    for index, application_id in enumerate(ids["interview"] + ids["offer"]):
        await add_interviews(db, user.id, application_id, index)
    reminders = ReminderService(db)
    now = datetime.now(UTC)
    for index, application_id in enumerate(ids["applied"][:4]):
        due = now + timedelta(days=index - 1, hours=2)
        await reminders.create_task(
            user.id, TaskCreate(title="Ask for an update", due_at=due, application_id=application_id)
        )
    await DetailService(db, Note).add(
        user.id, ids["interview"][0], NoteIn(body="The team uses FastAPI and Postgres. Ask about on-call.")
    )
    await DetailService(db, Contact).add(
        user.id, ids["interview"][0], ContactIn(name="Asha Rao", role="Recruiter", email="asha@example.com")
    )
    filters = JobFilters(q="python", location="India").model_dump(mode="json")
    db.add(SavedSearch(user_id=user.id, name="Python in India", filters=filters, last_seen_at=now - timedelta(days=2)))
    await db.commit()
    if extra:
        await add_many(db, user.id, extra)
    return user.id, ids


async def add_many(db: AsyncSession, user_id: uuid.UUID, count: int) -> None:
    """Add plain rows in bulk, to try the board with a very large list."""
    numbers = select(func.generate_series(1, count).label("n")).subquery()
    await db.execute(
        insert(Application).from_select(
            ["id", "user_id", "title", "company", "stage", "position", "applied_at", "duplicate_key"],
            select(
                func.gen_random_uuid(),
                literal(user_id),
                func.concat("Engineer ", numbers.c.n),
                func.concat("Example Company ", numbers.c.n),
                literal("applied"),
                numbers.c.n,
                func.current_date(),
                func.concat("seed-", numbers.c.n),
            ),
        )
    )
    await db.execute(
        insert(ApplicationEvent).from_select(
            ["id", "user_id", "application_id", "kind", "to_stage"],
            select(
                func.gen_random_uuid(), literal(user_id), Application.id, literal("created"), literal("applied")
            ).where(Application.user_id == user_id, Application.duplicate_key.like("seed-%")),
        )
    )
    await db.commit()


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--extra", type=int, default=0, help="also add this many plain applications")
    extra = parser.parse_args().extra
    settings = get_settings()
    refuse_unsafe(settings)
    engine = make_engine(settings.database_url.get_secret_value(), 2)
    async with make_sessionmaker(engine)() as db:
        user_id, ids = await seed(db, settings, extra)
        listings = await seed_listings(db)
    await engine.dispose()
    # Three applications with a description: one before an interview, one to apply to, and one that heard back.
    applied = [found for stage, group in ids.items() if stage != "saved" for found in group]
    await seed_ai(
        settings, user_id, ids["interview"][1], waiting=ids["saved"][1], invited=ids["applied"][5], applied=applied
    )
    print(f"Seeded {sum(STAGE_COUNTS.values()) + extra} applications for {EMAIL} and {listings} listings.")


if __name__ == "__main__":
    asyncio.run(main(), loop_factory=new_event_loop)
