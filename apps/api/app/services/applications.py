import json
import re
import uuid
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.core.paging import cut_page, decode_cursor, decode_sort_cursor, encode_sort_cursor
from app.core.text import digest, normalize, normalize_company
from app.models import Application, ApplicationEvent, Contact, Note
from app.repositories.agents import ProposalRepository
from app.repositories.applications import ApplicationRepository
from app.repositories.details import DetailRepository
from app.repositories.idempotency import IdempotencyRepository
from app.repositories.interviews import InterviewRepository
from app.repositories.jobs import JobRepository
from app.repositories.resumes import ResumeRepository
from app.schemas.agents import ApplicationRef
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationFilters,
    ApplicationSummary,
    ApplicationUpdate,
    StageChange,
)
from app.sources.registry import INFO

SCOPE = "application"
CLOSED_STAGES = {"accepted", "rejected", "withdrawn"}
MAX_APPLICATIONS = 10_000
JOB_FIELDS = (
    "url",
    "location",
    "employment_type",
    "salary_min",
    "salary_max",
    "salary_currency",
    "salary_period",
)


class DuplicateApplicationError(ConflictError):
    code = "duplicate"

    def __init__(self, existing: Application) -> None:
        super().__init__(
            "You already track this job.",
            fields={
                "existing_id": str(existing.id),
                "existing_title": existing.title,
                "existing_company": existing.company,
                "existing_stage": existing.stage,
            },
        )


class VersionConflictError(ConflictError):
    code = "version_conflict"

    def __init__(self) -> None:
        super().__init__("This application was changed in another tab or device. Compare both versions before saving.")


class TooManyApplicationsError(ConflictError):
    code = "limit_reached"

    def __init__(self) -> None:
        super().__init__(f"An account can hold {MAX_APPLICATIONS:,} applications. Deleted ones count for 30 days.")


def check_salary(low: Any, high: Any, currency: str | None) -> None:
    fields = {}
    if low is not None and high is not None and low > high:
        fields["salary_max"] = "The maximum must be at least the minimum."
    if (low is not None or high is not None) and not currency:
        fields["salary_currency"] = "Choose the currency of this salary."
    if fields:
        raise InvalidInputError("Some fields need attention.", fields=fields)


def fit_of_mention(own_company: str, own_title: str, text: str, company: str | None, title: str | None) -> float:
    """How well a tracked job fits what a text names. Without a company, most words of its title must be named."""
    own, named = normalize_company(own_company), normalize_company(company or "")
    if named:
        same = 2.0 if own == named else float(f" {own} " in f" {named} " or f" {named} " in f" {own} ")
    else:
        # A company called Ramp is meant by "Ramp", not by "to ramp up".
        found = re.search(rf"(?<!\w){re.escape(own_company.strip())}(?!\w)", text, re.I)
        same = float(bool(found and not found.group()[0].islower()))
    wanted = set(normalize(own_title).split())
    share = len(wanted & set(normalize(title or text).split())) / max(1, len(wanted))
    if not same:
        return share if title and not named and share > 0.6 else 0.0
    return same + share


class ApplicationService:
    """Owns tracked applications: creating, editing, stages, duplicates, history and undo."""

    def __init__(self, db: AsyncSession) -> None:
        self.db, self.repo, self.keys = db, ApplicationRepository(db), IdempotencyRepository(db)

    # region: today
    async def _today(self, user_id: uuid.UUID) -> date:
        return datetime.now(ZoneInfo(await self.repo.timezone(user_id))).date()

    # endregion: today

    async def _check_applied_date(self, user_id: uuid.UUID, applied_at: date | None) -> None:
        if applied_at and applied_at > await self._today(user_id):
            raise InvalidInputError(
                "Some fields need attention.", fields={"applied_at": "The applied date cannot be in the future."}
            )

    async def _check_resume(self, user_id: uuid.UUID, version_id: uuid.UUID | None) -> None:
        if version_id and await ResumeRepository(self.db).get(user_id, version_id) is None:
            raise NotFoundError("That resume was not found.")

    async def create(
        self, user_id: uuid.UUID, data: ApplicationCreate, *, idempotency_key: str | None = None
    ) -> Application:
        """Track a job the user typed in, saved or already applied to.

        Rules: a repeated idempotency key returns the first record; an applied stage gets today's date when none was
        given; the job is stored as a private manual job; a note and a contact are saved in the same
        transaction. Raises InvalidInputError for a future date or an incomplete
        salary, NotFoundError for someone else's resume, DuplicateApplicationError unless allow_duplicate is set,
        TooManyApplicationsError at the storage limit, and ConflictError when a key is reused for different content.
        """
        check_salary(data.salary_min, data.salary_max, data.salary_currency)
        await self._check_applied_date(user_id, data.applied_at)
        await self._check_resume(user_id, data.resume_version_id)
        if idempotency_key:
            content = digest(json.dumps(data.model_dump(mode="json"), sort_keys=True))
            earlier = await self.keys.claim(user_id, SCOPE, idempotency_key, content)
            if earlier is not None:
                if earlier.request_hash != content or earlier.resource_id is None:
                    raise ConflictError("This save was already used for different details. Please save again.")
                return await self.get(user_id, earlier.resource_id)
        company_key = normalize_company(data.company)
        duplicate_key = digest(company_key, normalize(data.title))
        if not data.allow_duplicate:
            existing = await self.repo.duplicate(user_id, duplicate_key, data.url)
            if existing is not None:
                duplicate = DuplicateApplicationError(existing)
                await self.db.rollback()
                raise duplicate
        if await self.repo.total(user_id) >= MAX_APPLICATIONS:
            raise TooManyApplicationsError
        values = data.model_dump(exclude={"allow_duplicate", "note", "contact"})
        if data.stage != "saved" and data.applied_at is None:
            values["applied_at"] = await self._today(user_id)
        job = {name: values[name] for name in JOB_FIELDS}
        values["job_id"] = await self.repo.add_manual_job(
            user_id,
            company_key,
            {
                **job,
                "company": data.company,
                "title": data.title,
                "remote": {"remote": True, "onsite": False}.get(data.work_mode or ""),
                "dedupe_key": digest(company_key, normalize(data.title), normalize(data.location or "")),
                "content_hash": digest(data.title, data.description or ""),
            },
        )
        # region: together
        values["position"] = await self.repo.top_position(user_id, data.stage)
        application = await self.repo.create(user_id, {**values, "duplicate_key": duplicate_key})
        await self.repo.add_event(user_id, application.id, "created", to_stage=data.stage)
        if data.note:
            await DetailRepository(self.db, Note).create(user_id, application.id, {"body": data.note})
        if data.contact:
            await DetailRepository(self.db, Contact).create(user_id, application.id, data.contact.model_dump())
        if idempotency_key:
            await self.keys.finish(user_id, SCOPE, idempotency_key, application.id)
        await self.db.commit()
        return application
        # endregion: together

    async def save_listing(
        self, user_id: uuid.UUID, job_id: uuid.UUID, *, allow_duplicate: bool = False
    ) -> tuple[Application, bool]:
        """Track a public listing in one click. Returns the application, and whether it was already tracked.

        Rules: saving the same job twice keeps one record; a source that forbids signed-in use gives only title,
        company and link. Raises NotFoundError for a missing or manual job, DuplicateApplicationError when another
        job with the same title and company is tracked, and TooManyApplicationsError at the storage limit.
        """
        jobs = JobRepository(self.db)
        found = await jobs.get(job_id, signed_in=False)
        if found is None:
            raise NotFoundError("That job was not found. It may have been removed by the company.")
        job, company, _ = found
        # Two quick clicks wait for each other here, so the second one finds the first record.
        await self.repo.lock(f"save:{user_id}:{job.dedupe_key}")
        tracked = await jobs.tracked(user_id, [job.dedupe_key])
        if job.dedupe_key in tracked:
            return await self.get(user_id, tracked[job.dedupe_key]), True
        duplicate_key = digest(normalize_company(company), normalize(job.title))
        existing = await self.repo.duplicate(user_id, duplicate_key, job.url)
        if existing is not None and existing.url == job.url:
            return existing, True
        if existing is not None and not allow_duplicate:
            raise DuplicateApplicationError(existing)
        if await self.repo.total(user_id) >= MAX_APPLICATIONS:
            raise TooManyApplicationsError
        values: dict[str, Any] = {"title": job.title, "company": company, "url": job.url, "stage": "saved"}
        if not job.public_only:
            values |= {name: getattr(job, name) for name in JOB_FIELDS}
            values |= {
                "job_id": job.id,
                "work_mode": "remote" if job.remote else None,
                "source": INFO[job.source].label,
                "description": await jobs.text(job.id) or None,
            }
        values |= {"position": await self.repo.top_position(user_id, "saved"), "duplicate_key": duplicate_key}
        application = await self.repo.create(user_id, values)
        await self.repo.add_event(user_id, application.id, "created", to_stage="saved")
        await self.db.commit()
        return application, False

    async def notices(self, user_id: uuid.UUID, application: Application) -> list[str]:
        """List what the user should know about a saved application, such as a date before the job was posted."""
        posted = await self.repo.posted_at(application.job_id)
        if posted is None or application.applied_at is None:
            return []
        day = posted.astimezone(ZoneInfo(await self.repo.timezone(user_id))).date()
        if application.applied_at >= day:
            return []
        return [f"Your applied date is before the job was posted ({day:%d %B %Y}). Check it if that looks wrong."]

    async def listing_closed(self, application: Application) -> bool:
        """Whether the source no longer lists the job this application was saved from."""
        return await self.repo.listing_closed(application.job_id)

    async def get(self, user_id: uuid.UUID, application_id: uuid.UUID) -> Application:
        """Return one application. Raises NotFoundError when it is missing, deleted or someone else's."""
        application = await self.repo.get(user_id, application_id)
        if application is None:
            raise NotFoundError("That application was not found.")
        return application

    async def _save(
        self, user_id: uuid.UUID, application_id: uuid.UUID, version: int, values: dict[str, Any]
    ) -> Application:
        saved = await self.repo.update(user_id, application_id, version, values)
        if saved is None:
            raise VersionConflictError
        return saved

    async def update(
        self, user_id: uuid.UUID, application_id: uuid.UUID, data: ApplicationUpdate, *, actor: str = "user"
    ) -> Application:
        """Change only the fields that were sent. History names the actor: the user, or the assistant after approval.

        Raises NotFoundError, VersionConflictError when someone saved in between, and InvalidInputError for a future
        date, an incomplete salary, or removing the applied date after applying.
        """
        current = await self.get(user_id, application_id)
        values = data.model_dump(exclude_unset=True, exclude={"version"})

        def after(name: str) -> Any:
            return values.get(name, getattr(current, name))

        if values.keys() & {"salary_min", "salary_max", "salary_currency"}:
            check_salary(after("salary_min"), after("salary_max"), after("salary_currency"))
        if "applied_at" in values:
            await self._check_applied_date(user_id, values["applied_at"])
            if values["applied_at"] is None and current.stage != "saved":
                raise InvalidInputError(
                    "Some fields need attention.", fields={"applied_at": "Enter the date you applied."}
                )
        await self._check_resume(user_id, values.get("resume_version_id"))
        if values.keys() & {"title", "company"}:
            values["duplicate_key"] = digest(normalize_company(after("company")), normalize(after("title")))
        saved = await self._save(user_id, application_id, data.version, values)
        fields = sorted(values.keys() - {"duplicate_key"})
        await self.repo.add_event(user_id, application_id, "edited", actor=actor, data={"fields": fields})
        await self.db.commit()
        return saved

    async def change_stage(
        self, user_id: uuid.UUID, application_id: uuid.UUID, data: StageChange, *, actor: str = "user"
    ) -> Application:
        """Move to any stage, forwards or backwards, and record it with the actor, as in `update`.

        Raises NotFoundError, VersionConflictError, and InvalidInputError on `applied_at` when leaving Saved without a
        date, so the screen can ask for it.
        """
        current = await self.get(user_id, application_id)
        before, applied_before = current.stage, current.applied_at
        applied_at = data.applied_at or current.applied_at
        await self._check_applied_date(user_id, data.applied_at)
        if data.stage != "saved" and applied_at is None:
            raise InvalidInputError("When did you apply?", fields={"applied_at": "Enter the date you applied."})
        position = data.position
        if position is None:
            position = await self.repo.top_position(user_id, data.stage)
        values: dict[str, Any] = {"stage": data.stage, "applied_at": applied_at, "position": position}
        if before != data.stage:
            values["stage_changed_at"] = datetime.now(UTC)
        saved = await self._save(user_id, application_id, data.version, values)
        if before != data.stage:
            await self.repo.add_event(
                user_id,
                application_id,
                "stage_changed",
                from_stage=before,
                to_stage=data.stage,
                actor=actor,
                data={"applied_at_before": applied_before.isoformat() if applied_before else None},
            )
        await self.db.commit()
        return saved

    async def undo_stage(self, user_id: uuid.UUID, application_id: uuid.UUID, version: int) -> Application:
        """Take back the latest stage change. History keeps both entries.

        Raises NotFoundError, VersionConflictError, and ConflictError when there is nothing to undo.
        """
        await self.get(user_id, application_id)
        latest = await self.repo.events(user_id, application_id, 1, kinds=("stage_changed", "stage_undone"))
        if not latest or latest[0].kind != "stage_changed" or latest[0].from_stage is None:
            raise ConflictError("There is no stage change to undo.")
        event = latest[0]
        applied = event.data.get("applied_at_before")
        values = {
            "stage": event.from_stage,
            "applied_at": date.fromisoformat(applied) if applied else None,
            "position": await self.repo.top_position(user_id, event.from_stage or "saved"),
            "stage_changed_at": datetime.now(UTC),
        }
        saved = await self._save(user_id, application_id, version, values)
        await self.repo.add_event(
            user_id, application_id, "stage_undone", from_stage=event.to_stage, to_stage=event.from_stage
        )
        await self.db.commit()
        return saved

    async def delete(self, user_id: uuid.UUID, application_id: uuid.UUID) -> int:
        """Hide an application so it can be restored. Suggestions that wait for it end.

        Returns how many interview questions it holds. Raises NotFoundError.
        """
        application = await self.get(user_id, application_id)
        await self._save(user_id, application_id, application.version, {"deleted_at": datetime.now(UTC)})
        await ProposalRepository(self.db).expire(application_id=application_id)
        await self.repo.add_event(user_id, application_id, "deleted")
        affected = await InterviewRepository(self.db).question_count(user_id, application_id)
        await self.db.commit()
        return affected

    async def restore(self, user_id: uuid.UUID, application_id: uuid.UUID) -> Application:
        """Bring back a deleted application. Raises NotFoundError when it is not a deleted one of the user's."""
        application = await self.repo.get(user_id, application_id, deleted=True)
        if application is None:
            raise NotFoundError("That application was not found.")
        saved = await self._save(user_id, application_id, application.version, {"deleted_at": None})
        await self.repo.add_event(user_id, application_id, "restored")
        await self.db.commit()
        return saved

    async def history(
        self, user_id: uuid.UUID, application_id: uuid.UUID, cursor: str | None, limit: int
    ) -> tuple[list[ApplicationEvent], str | None]:
        """List what happened, newest first, with the cursor of the next page.

        Raises NotFoundError, and InvalidInputError for a damaged cursor.
        """
        await self.get(user_id, application_id)
        return cut_page(await self.repo.events(user_id, application_id, limit + 1, decode_cursor(cursor)), limit)

    async def mentioned_in(
        self, user_id: uuid.UUID, text: str, *, company: str | None = None, title: str | None = None
    ) -> list[ApplicationRef]:
        """Find the applications that a text, such as an email, is about. Best fit first, and only equally good ones.

        `company` and `title` are what someone read in the text. Without a company, the text itself is searched for
        the names of companies that the user tracks.
        """
        scored = [
            (score, ApplicationRef.model_validate(row))
            for row in await self.repo.references(user_id)
            if (score := fit_of_mention(row.company, row.title, text, company, title))
        ]
        scored = [(score - (0.5 if found.stage in CLOSED_STAGES else 0), found) for score, found in scored]
        best = max((score for score, _ in scored), default=0.0)
        scored.sort(key=lambda entry: entry[0], reverse=True)
        return [found for score, found in scored if score > best - 0.3][:5]

    async def stage_counts(self, user_id: uuid.UUID) -> dict[str, int]:
        """Count the user's applications in every stage."""
        return await self.repo.counts(user_id)

    async def list_page(
        self, user_id: uuid.UUID, filters: ApplicationFilters
    ) -> tuple[list[ApplicationSummary], str | None]:
        """One page for the board, the table and the applied list. Raises InvalidInputError for a damaged cursor."""
        rows = await self.repo.page(
            user_id,
            filters=filters.model_dump(),
            now=datetime.now(UTC),
            after=decode_sort_cursor(filters.cursor, filters.sort),
            sort=filters.sort,
            descending=filters.descending,
            limit=filters.limit + 1,
        )
        more, rows = len(rows) > filters.limit, rows[: filters.limit]
        items = []
        for application, _, rounds, questions, step, step_at, closed in rows:
            item = ApplicationSummary.model_validate(application)
            item.interview_count, item.question_count = rounds, questions
            item.next_step, item.next_step_at, item.listing_closed = step, step_at, bool(closed)
            items.append(item)
        return items, encode_sort_cursor(filters.sort, rows[-1][1], rows[-1][0].id) if more else None
