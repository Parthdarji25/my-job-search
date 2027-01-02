"""Reads facts out of job text with AI, and keeps only what the text really states."""

import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.guardrails.job_facts import StatedFacts, check_job_facts
from app.agents.guardrails.untrusted import block
from app.agents.prompts import load_prompt
from app.agents.schemas.job_facts import JobFacts
from app.ai.config import Task
from app.ai.router import AIProvider, Budget, Prompt
from app.ai.tokens import fit
from app.core.errors import AIAnswerError, AILimitError, AIUnavailableError
from app.core.redact import redact
from app.models import Job
from app.repositories.enrichment import EnrichmentRepository
from app.schemas.jobs import JobFields
from app.services.allowance import give_back, take_run
from app.services.job_links import parse_job_link
from app.services.resumes import ResumeService

PROMPT = "job_facts/v1"
TAGS = 40
LINK = re.compile(r"https?://[^\s<>\"']+")


@dataclass(frozen=True)
class ReadingRun:
    """What one run did. `stopped` says why listings are still waiting, when the run could not go on."""

    read: int
    filled: int
    waiting: int
    stopped: str = ""
    again_at: datetime | None = None


class ExtractionService:
    """Owns reading job text with AI: a text that a person pasted, and missing details of public listings."""

    def __init__(self, db: AsyncSession, ai: AIProvider) -> None:
        self.db, self.ai, self.repo = db, ai, EnrichmentRepository(db)

    async def enrich(self, most: int = 25) -> ReadingRun:
        """Read public listings whose details our rules could not find, newest first.

        Rules: each text is read once; restricted sources and private jobs are never read; only empty fields are
        filled, and only with what the text states; what is left waits for the next run.
        """
        read = filled = 0
        stopped, again_at = "", None
        for job, company, text in await self.repo.waiting_jobs(most):
            await self.db.commit()
            # Contact details of a recruiter are public too, but no model needs them.
            words = redact("\n".join([job.title, company, job.location or "", text]))
            try:
                facts = await self._read(Task.EXTRACT_PUBLIC, words, job.location or "")
            except AIUnavailableError as error:
                stopped, again_at = error.message, error.again_at
                break
            except AIAnswerError:
                facts = None
            found = missing_values(job, facts) if facts else {}
            await self.repo.save(job.id, job.content_hash, found)
            await self.db.commit()
            read, filled = read + 1, filled + bool(found)
        return ReadingRun(read, filled, await self.repo.waiting(), stopped, again_at)

    async def read_pasted(self, user_id: uuid.UUID, text: str) -> JobFields:
        """Fill the Add form from a job text that a person pasted. Nothing is saved.

        Rules: a pasted text counts as personal, so it goes only to providers that do not train on it, without contact
        details; only what the text states is filled in; it takes one run of the day, unless no model answered.
        Raises AIUnavailableError, AIAnswerError and AILimitError, after which the form still works by hand, and
        AIAllowanceError.
        """
        if not self.ai.ready(Task.EXTRACT_PASTED):
            raise AIUnavailableError("AI is not set up on this server. You can still type the details.")
        (safe,) = await ResumeService(self.db).safe_texts(user_id, [text])
        taken_at = await take_run(self.db, user_id, self.ai.config.runs_per_user_per_day)
        await self.db.commit()
        try:
            facts = await self._read(Task.EXTRACT_PASTED, safe, "", user_id)
        except (AIUnavailableError, AILimitError):
            await give_back(self.db, user_id, taken_at)
            await self.db.commit()
            raise
        pay = facts.pay
        return JobFields(
            # Another link may lead anywhere, such as to a privacy page, so only links to known job boards count.
            url=next((link for link in LINK.findall(text) if parse_job_link(link)), None),
            title=facts.title,
            company=facts.company,
            location=facts.location,
            work_mode=facts.work_mode,
            employment_type=facts.employment_type,
            salary_min=pay.low if pay else None,
            salary_max=pay.high if pay else None,
            salary_currency=pay.currency if pay else None,
            salary_period=pay.period if pay else None,
            description=text,
        )

    async def _read(self, task: Task, text: str, location: str, user_id: uuid.UUID | None = None) -> StatedFacts:
        prompt = load_prompt(PROMPT)
        text = fit(text, self.ai.room(task, prompt.system, JobFacts) - TAGS)
        privacy = self.ai.config.tasks[task].privacy
        question = Prompt(task, prompt.version, prompt.system, block("job", text), privacy)
        answer = await self.ai.ask(question, JobFacts, user_id=user_id, budget=Budget(calls=3, seconds=60))
        return check_job_facts(answer.value, text, location)


def missing_values(job: Job, facts: StatedFacts) -> dict[str, Any]:
    """The facts for fields that are still empty. The level stays out: nobody checks it, and it is easily misread."""
    found: dict[str, Any] = {}
    if not job.skills and facts.skills:
        found["skills"] = facts.skills
        found["search_text"] = f"{job.search_text}\n{' '.join(facts.skills)}"
    if job.salary_min is None and job.salary_max is None and facts.pay:
        found |= {"salary_min": facts.pay.low, "salary_max": facts.pay.high}
        found |= {"salary_currency": facts.pay.currency, "salary_period": facts.pay.period}
    if job.employment_type is None and facts.employment_type:
        found["employment_type"] = facts.employment_type
    if job.remote is None and facts.work_mode:
        found["remote"] = facts.work_mode == "remote"
    return found
