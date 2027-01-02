"""Gives the demo user a resume and finished AI work, for screens with realistic content.

The real agents run here with prepared answers, so what they store is what the app itself stores. No key is needed.
"""

import asyncio
import io
import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from docx import Document
from sqlalchemy import select, update

from app.core.config import Settings
from app.main import create_app
from app.models import Application, InterviewQuestion, Job
from app.schemas.agents import (
    ApprovedLine,
    ApproveTailored,
    EmailIn,
    InterviewIn,
    MatchIn,
    RunIn,
    RunOut,
    TailoredResume,
    TailorIn,
)
from app.schemas.resumes import ResumeIn
from app.services.agents import AgentService
from app.services.applications import ApplicationService
from app.services.resumes import ResumeService

# Lines get their IDs in this order: L1 is the summary, L2 the first employer, L15 the skills.
RESUME: list[tuple[str, str]] = [
    ("text", "Demo User"),
    ("text", "Bengaluru, India | demo@example.com | +91 98765 43210"),
    ("heading", "Summary"),
    ("text", "Backend developer with 4 years of Python, most of it on order and payment systems"),
    ("heading", "Work Experience"),
    ("text", "Backend Developer, Lantern Works, Mar 2024 - Present"),
    ("bullet", "Built an order service in Python and FastAPI that takes 4,000 orders a day"),
    ("bullet", "Moved the order tables to PostgreSQL without downtime"),
    ("bullet", "Wrote tests for the payment code, which found 12 bugs before release"),
    ("bullet", "Cut the time of the nightly report from 50 minutes to 8 minutes"),
    ("bullet", "Wrote the on-call guide that the team uses today"),
    ("text", "Junior Developer, Kettle Yard, Jun 2022 - Feb 2024"),
    ("bullet", "Built the import of supplier price lists from Excel files"),
    ("bullet", "Added a search to the product catalogue with PostgreSQL"),
    ("bullet", "Answered questions of the support team about invoices"),
    ("heading", "Projects"),
    ("text", "Recipe finder, 2025"),
    ("bullet", "A small app with LangGraph and RAG that answers questions about 900 recipes"),
    ("heading", "Education"),
    ("text", "B.E. Computer Engineering, Fictional Institute of Technology, 2018 - 2022"),
    ("heading", "Skills"),
    ("text", "Python, FastAPI, PostgreSQL, Redis, Docker, Git, LangGraph"),
]


def resume_file() -> bytes:
    document = Document()
    for kind, text in RESUME:
        if kind == "heading":
            document.add_heading(text, level=1)
        else:
            document.add_paragraph(text, style="List Bullet" if kind == "bullet" else None)
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def sentence(text: str, *sources: str) -> dict[str, Any]:
    return {"text": text, "sources": list(sources)}


def letter(job: Application) -> dict[str, Any]:
    paragraphs = [
        [
            sentence(f"I would like to work with you as {job.title}."),
            sentence("I have 4 years of experience with Python, most of it on order and payment systems.", "L1"),
        ],
        [
            sentence("At Lantern Works I built an order service in Python and FastAPI.", "L3"),
            sentence("It takes 4,000 orders a day.", "L3"),
            sentence("I also moved the order tables to PostgreSQL without downtime.", "L4"),
            sentence("I have run services on Kubernetes for 3 years.", "L3"),
            sentence("The on-call guide I wrote is the one the team uses today.", "L7"),
        ],
        [sentence("I would like to hear how your team decides what to build next.")],
    ]
    return {"paragraphs": [{"sentences": sentences} for sentences in paragraphs], "not_enough": None}


def story(**parts: tuple[str, str]) -> dict[str, Any]:
    return {name: sentence(text, line) for name, (text, line) in parts.items()}


EDITS = {
    "edits": [
        {
            "line_id": "L3",
            "new_text": "Built an order API in Python and FastAPI that takes 4,000 orders a day",
            "sources": ["L3"],
            "why": "The job asks for APIs in Python and FastAPI.",
        },
        {
            "line_id": "L5",
            "new_text": "Made tests part of the payment code, which found 12 bugs before release",
            "sources": ["L5"],
            "why": "Tests are part of how this team writes code.",
        },
        {
            "line_id": "L4",
            "new_text": "Moved the order data models to PostgreSQL without downtime",
            "sources": ["L4"],
            "why": "The job includes data models in PostgreSQL.",
        },
        {
            "line_id": "L6",
            "new_text": "Cut the time of the nightly report from 50 minutes to 8 minutes with Kubernetes",
            "sources": ["L6"],
            "why": "Kubernetes is a plus for this job.",
        },
    ],
    "not_enough": None,
}
MATCH = {
    "summary": "Your main skills are the ones this job names first. What holds the score back is running services.",
    "strengths": [
        {"skill": "Python", "text": "You list Python, which the job needs for its services."},
        {"skill": "FastAPI", "text": "You list FastAPI, which the job uses for its APIs."},
        {"skill": "PostgreSQL", "text": "You list PostgreSQL, which the job uses to store its data."},
    ],
    "gaps": [
        {"skill": "Kubernetes", "text": "The job asks for Kubernetes, and your profile does not name it."},
        {"skill": "AWS", "text": "The job asks for AWS, and your profile does not name it."},
    ],
    "advice": "If you have used Docker at work, add it to your profile, because this job asks for it.",
    "not_enough": None,
}
PACK = {
    "questions": [
        {
            "question": "What happens when two users update the same row?",
            "asked_id": "Q1",
            "why": "You marked your last answer as poor, and this job works with data models.",
            "outline": None,
        },
        {
            "question": "Tell me about a change to a database that had to happen without downtime.",
            "asked_id": None,
            "why": "The job models data in PostgreSQL, and your resume has an example.",
            "outline": story(
                situation=("The order service at Lantern Works takes 4,000 orders a day.", "L3"),
                task=("The order tables had to move to PostgreSQL.", "L4"),
                action=("I moved the order tables to PostgreSQL.", "L4"),
                result=("It worked without downtime.", "L4"),
            ),
        },
        {
            "question": "How do you decide what to test first?",
            "asked_id": None,
            "why": "Tests are part of how this team writes code.",
            "outline": story(
                situation=("I worked on the payment code at Lantern Works.", "L5"),
                task=("The code had to be right before release.", "L5"),
                action=("I wrote tests for the payment code.", "L5"),
                result=("They found 12 bugs before release.", "L5"),
            ),
        },
        {
            "question": "What would you do in your first week of on-call?",
            "asked_id": None,
            "why": "The job includes on-call about one week in six.",
            "outline": None,
        },
        {
            "question": "When would you put Redis in front of PostgreSQL, and when not?",
            "asked_id": None,
            "why": "The job uses Redis for caching.",
            "outline": None,
        },
        {
            "question": "How do you explain a technical choice to someone who was not in the room?",
            "asked_id": None,
            "why": "The job asks for clear writing.",
            "outline": None,
        },
    ],
    "not_enough": None,
}
ANSWER = {
    "sentences": [
        sentence("I would start with the question of who is limited, such as one person or one API key."),
        sentence("Then I would count requests for each of them in a short window."),
        sentence("In my last project I worked on an order service that takes 4,000 orders a day.", "answer", "L3"),
        sentence("There, a limit would protect the order tables in PostgreSQL.", "L4"),
        sentence("I built the same limiter for 2 million users at Google.", "L3"),
    ],
    "not_enough": None,
}


def invitation(job: Application, day: datetime) -> tuple[str, dict[str, Any]]:
    """An email, and how a model reads it."""
    eve = day - timedelta(days=1)
    proof = "We liked your work on order systems and would like to invite you to a technical interview."
    text = (
        f"Hi Demo,\n\nThank you for applying as {job.title} at {job.company}. {proof}\n\n"
        f"It will be a video call on {day:%A}, {day.day} {day:%B %Y} at 15:00 IST and takes 60 minutes. "
        f"Please send me two questions about our team by {eve.day} {eve:%B %Y}.\n\nBest regards,\nAsha Rao"
    )
    reading = {
        "kind": "interview",
        "proof": proof,
        "company": job.company,
        "job_title": job.title,
        "day": day.date().isoformat(),
        "time": "15:00",
        "minutes": 60,
        "round": "technical",
        "mode": "video",
        "task": "Send two questions about the team",
        "task_day": eve.date().isoformat(),
    }
    return text, reading


async def seed_ai(
    settings: Settings,
    user_id: uuid.UUID,
    tailored: uuid.UUID,
    *,
    waiting: uuid.UUID,
    invited: uuid.UUID,
    applied: list[uuid.UUID],
) -> None:
    """Run every agent once: a tailored resume in use, and suggestions that wait for a decision."""
    with TemporaryDirectory() as folder:
        app = create_app(settings.model_copy(update={"ai_fake_answers": folder}))
        async with app.router.lifespan_context(app):
            await _Demo(app.state, user_id, Path(folder)).run(tailored, waiting, invited, applied)


class _Demo:
    def __init__(self, state: Any, user_id: uuid.UUID, folder: Path) -> None:
        self.state, self.user_id, self.folder = state, user_id, folder

    async def ask(self, body: RunIn, **answers: dict[str, Any]) -> RunOut:
        """Start an agent with these answers and wait until it has finished or waits for a decision."""
        for shape, answer in answers.items():
            (self.folder / f"{shape}.json").write_text(json.dumps([{"answer": answer}]), encoding="utf-8")
        async with self.state.sessionmaker() as db:
            run = await AgentService(db, self.state.ai, self.state.runner).start(self.user_id, body)
        return await self.ended(run.id, {"queued", "running"})

    async def ended(self, run_id: uuid.UUID, open_states: set[str]) -> RunOut:
        for _ in range(600):
            async with self.state.sessionmaker() as db:
                run = await AgentService(db, self.state.ai, self.state.runner).get(self.user_id, run_id)
            if run.status not in open_states:
                break
            await asyncio.sleep(0.05)
        if run.status not in {"waiting", "succeeded"}:
            raise SystemExit(f"The demo run of the {run.agent} agent ended as {run.status}.")
        return run

    async def run(self, tailored: uuid.UUID, waiting: uuid.UUID, invited: uuid.UUID, applied: list[uuid.UUID]) -> None:
        async with self.state.sessionmaker() as db:
            read = await ResumeService(db).upload(self.user_id, "Demo User CV.docx", resume_file())
            resume = await ResumeService(db).update(self.user_id, read.id, ResumeIn(name="Backend CV", data=read.data))
            short = await ResumeService(db).create(self.user_id, ResumeIn(name="Short CV, one page", data=read.data))
            # Every second application went out with the first one, every fifth with the second one.
            for used, step in ((resume.id, 2), (short.id, 5)):
                sent = update(Application).where(Application.id.in_(applied[::step]))
                await db.execute(sent.values(resume_version_id=used, updated_at=Application.updated_at))
            await db.commit()
            applications = ApplicationService(db)
            jobs = {found: await applications.get(self.user_id, found) for found in (tailored, waiting, invited)}
            listing = await db.scalar(select(Job.id).where(Job.external_id == "seed:2"))
            question = await db.scalar(
                select(InterviewQuestion.id)
                .where(InterviewQuestion.user_id == self.user_id, InterviewQuestion.question.like("Design a rate%"))
                .order_by(InterviewQuestion.created_at)
            )
        if listing:
            await self.ask(MatchIn(agent="match", job_id=listing), MatchNotes=MATCH)
        for number, found in enumerate((tailored, waiting)):
            run = await self.ask(
                TailorIn(agent="tailor", application_id=found, resume_id=resume.id),
                ResumeEdits=EDITS,
                CoverLetter=letter(jobs[found]),
            )
            if number == 0:
                await self.approve(run, f"CV for {jobs[found].company}")
        await self.ask(InterviewIn(agent="interview", action="pack", application_id=tailored), InterviewPack=PACK)
        if question:
            await self.ask(InterviewIn(agent="interview", action="answer", question_id=question), SpokenAnswer=ANSWER)
        text, reading = invitation(jobs[invited], datetime.now(UTC) + timedelta(days=6))
        await self.ask(EmailIn(agent="email", text=text), EmailReading=reading)

    async def approve(self, run: RunOut, name: str) -> None:
        """Say yes to what the demo resume proves, and keep the letter."""
        proposal = run.proposal
        if proposal is None or not isinstance(proposal.suggestion, TailoredResume) or proposal.application is None:
            raise SystemExit("The demo run of the tailor agent suggested nothing.")
        changes = [change for change in proposal.suggestion.changes if not change.to_confirm]
        body = ApproveTailored(
            kind="tailored_resume",
            version=proposal.application.version,
            name=name,
            changes=[ApprovedLine(line_id=change.line_id, text=change.after) for change in changes],
            letter=proposal.suggestion.letter,
        )
        async with self.state.sessionmaker() as db:
            await AgentService(db, self.state.ai, self.state.runner).approve(self.user_id, proposal.id, body)
        await self.ended(run.id, {"waiting", "running"})
