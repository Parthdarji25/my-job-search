import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InvalidInputError, NotFoundError
from app.core.paging import decode_cursor, encode_cursor
from app.core.questions import split_questions
from app.models import Interview, InterviewQuestion
from app.repositories.applications import ApplicationRepository
from app.repositories.interviews import UNDATED, BankRow, InterviewRepository
from app.schemas.interviews import (
    BankFilters,
    BankQuestion,
    InterviewFields,
    InterviewOut,
    Outcome,
    PracticeNext,
    QuestionOut,
    QuestionUpdate,
)

FIRST_GOOD, LONGEST = timedelta(days=7), timedelta(days=90)


def next_due(outcome: str, now: datetime, previous_gap: timedelta | None) -> datetime:
    """Weak answers return sooner. Each good answer in a row doubles the wait, up to 90 days."""
    if outcome == "poor":
        return now + timedelta(days=1)
    if outcome == "okay":
        return now + timedelta(days=3)
    return now + (min(previous_gap * 2, LONGEST) if previous_gap else FIRST_GOOD)


def to_bank(row: BankRow) -> BankQuestion:
    question, interview, application = row
    return BankQuestion(
        **QuestionOut.model_validate(question).model_dump(),
        application_id=application.id,
        company=application.company,
        title=application.title,
        kind=interview.kind,
    )


class InterviewService:
    """Owns interview rounds, the questions asked, the question bank and practice."""

    def __init__(self, db: AsyncSession) -> None:
        self.db, self.repo, self.applications = db, InterviewRepository(db), ApplicationRepository(db)

    async def _own_application(self, user_id: uuid.UUID, application_id: uuid.UUID) -> None:
        if await self.applications.get(user_id, application_id) is None:
            raise NotFoundError("That application was not found.")

    async def _round(self, user_id: uuid.UUID, interview_id: uuid.UUID) -> Interview:
        row = await self.repo.get(user_id, interview_id)
        if row is None:
            raise NotFoundError("That interview round was not found.")
        return row

    async def _question(self, user_id: uuid.UUID, question_id: uuid.UUID) -> BankRow:
        row = await self.repo.question(user_id, question_id)
        if row is None:
            raise NotFoundError("That question was not found.")
        return row

    async def add_round(self, user_id: uuid.UUID, application_id: uuid.UUID, data: InterviewFields) -> InterviewOut:
        """Add a round. Times are stored in UTC beside the timezone they were entered in. Raises NotFoundError."""
        await self._own_application(user_id, application_id)
        row = await self.repo.create(user_id, application_id, data.model_dump())
        await self.db.commit()
        return InterviewOut.model_validate({**_columns(row), "questions": []})

    async def rounds(
        self, user_id: uuid.UUID, application_id: uuid.UUID, cursor: str | None, limit: int
    ) -> tuple[list[InterviewOut], str | None]:
        """List an application's rounds with their questions, and the cursor of the next page.

        Raises NotFoundError, and InvalidInputError for a damaged cursor.
        """
        await self._own_application(user_id, application_id)
        found = await self.repo.page(user_id, application_id, decode_cursor(cursor), limit + 1)
        rows = found[:limit]
        last = rows[-1] if len(found) > limit else None
        by_round: dict[uuid.UUID, list[InterviewQuestion]] = {r.id: [] for r in rows}
        for question in await self.repo.questions(user_id, list(by_round)):
            by_round[question.interview_id].append(question)
        items = [InterviewOut.model_validate({**_columns(r), "questions": by_round[r.id]}) for r in rows]
        return items, encode_cursor(last.starts_at or last.created_at + UNDATED, last.id) if last else None

    async def update_round(self, user_id: uuid.UUID, interview_id: uuid.UUID, data: InterviewFields) -> InterviewOut:
        """Change only the fields that were sent.

        Raises NotFoundError, and InvalidInputError when the end would not follow the start.
        """
        current = await self._round(user_id, interview_id)
        values = data.model_dump(exclude_unset=True)
        start, end = values.get("starts_at", current.starts_at), values.get("ends_at", current.ends_at)
        if end and (start is None or start >= end):
            raise InvalidInputError(
                "Some fields need attention.", fields={"ends_at": "The end time must be after the start time."}
            )
        row = await self.repo.update(user_id, interview_id, values)
        if row is None:
            raise NotFoundError("That interview round was not found.")
        questions = await self.repo.questions(user_id, [row.id])
        await self.db.commit()
        return InterviewOut.model_validate({**_columns(row), "questions": questions})

    async def delete_round(self, user_id: uuid.UUID, interview_id: uuid.UUID) -> int:
        """Hide a round with its questions so both can be restored. Returns how many questions it holds.

        Raises NotFoundError.
        """
        await self._round(user_id, interview_id)
        affected = len(await self.repo.questions(user_id, [interview_id]))
        await self.repo.update(user_id, interview_id, {"deleted_at": datetime.now(UTC)})
        await self.db.commit()
        return affected

    async def restore_round(self, user_id: uuid.UUID, interview_id: uuid.UUID) -> None:
        """Bring back a deleted round and its questions. Raises NotFoundError."""
        if await self.repo.get(user_id, interview_id, deleted=True) is None:
            raise NotFoundError("That interview round was not found.")
        await self.repo.update(user_id, interview_id, {"deleted_at": None})
        await self.db.commit()

    def preview_questions(self, text: str) -> list[str]:
        """Clean pasted text into separate questions without saving anything."""
        return split_questions(text)

    async def add_questions(
        self, user_id: uuid.UUID, interview_id: uuid.UUID, questions: list[str]
    ) -> list[InterviewQuestion]:
        """Record questions under a round. Raises NotFoundError."""
        await self._round(user_id, interview_id)
        rows = await self.repo.add_questions(user_id, interview_id, questions)
        await self.db.commit()
        return rows

    async def add_questions_without_round(
        self, user_id: uuid.UUID, application_id: uuid.UUID, questions: list[str]
    ) -> list[InterviewQuestion]:
        """Record questions when no round is chosen, in the application's round without a date, made if needed.

        Raises NotFoundError.
        """
        await self._own_application(user_id, application_id)
        row = await self.repo.undated_round(user_id, application_id)
        row = row or await self.repo.create(user_id, application_id, {"timezone": "UTC"})
        rows = await self.repo.add_questions(user_id, row.id, questions)
        await self.db.commit()
        return rows

    async def update_question(
        self, user_id: uuid.UUID, question_id: uuid.UUID, data: QuestionUpdate
    ) -> InterviewQuestion:
        """Change only the fields that were sent. Raises NotFoundError."""
        await self._question(user_id, question_id)
        row = await self.repo.update_question(user_id, question_id, data.model_dump(exclude_unset=True))
        if row is None:
            raise NotFoundError("That question was not found.")
        await self.db.commit()
        return row

    async def delete_question(self, user_id: uuid.UUID, question_id: uuid.UUID) -> None:
        """Hide a question so it can be restored. Raises NotFoundError."""
        await self._question(user_id, question_id)
        await self.repo.update_question(user_id, question_id, {"deleted_at": datetime.now(UTC)})
        await self.db.commit()

    async def restore_question(self, user_id: uuid.UUID, question_id: uuid.UUID) -> None:
        """Bring back a deleted question. Raises NotFoundError."""
        if await self.repo.deleted_question(user_id, question_id) is None:
            raise NotFoundError("That question was not found.")
        await self.repo.update_question(user_id, question_id, {"deleted_at": None})
        await self.db.commit()

    async def bank(self, user_id: uuid.UUID, filters: BankFilters) -> tuple[list[BankQuestion], str | None]:
        """Search all recorded questions, newest first. Raises InvalidInputError for a damaged cursor."""
        rows = await self.repo.bank(
            user_id, filters.model_dump(), decode_cursor(filters.cursor), limit=filters.limit + 1
        )
        more, rows = len(rows) > filters.limit, rows[: filters.limit]
        return [to_bank(r) for r in rows], encode_cursor(rows[-1][0].created_at, rows[-1][0].id) if more else None

    async def asked_before(self, user_id: uuid.UUID, application_id: uuid.UUID, limit: int = 20) -> list[BankQuestion]:
        """Questions recorded for this application, then others from the same company. Raises NotFoundError."""
        application = await self.applications.get(user_id, application_id)
        if application is None:
            raise NotFoundError("That application was not found.")
        return [to_bank(r) for r in await self.repo.asked_before(user_id, application, limit)]

    async def question(self, user_id: uuid.UUID, question_id: uuid.UUID) -> BankQuestion:
        """Return one recorded question with its application. Raises NotFoundError."""
        return to_bank(await self._question(user_id, question_id))

    async def topics(self, user_id: uuid.UUID) -> list[str]:
        """List the topics the user has used, for filters."""
        return await self.repo.topics(user_id)

    async def similar(self, user_id: uuid.UUID, question_id: uuid.UUID) -> list[BankQuestion]:
        """Suggest questions that may be the same one. Nothing is merged. Raises NotFoundError."""
        question = (await self._question(user_id, question_id))[0]
        return [to_bank(r) for r in await self.repo.similar(user_id, question)]

    async def practice_next(self, user_id: uuid.UUID) -> PracticeNext:
        """Return the next question to practice: weak ones first, then the longest waiting."""
        row, due, later = await self.repo.practice_queue(user_id, datetime.now(UTC))
        return PracticeNext(question=to_bank(row) if row else None, due_count=due, next_due_at=later)

    async def practice(self, user_id: uuid.UUID, question_id: uuid.UUID, outcome: Outcome) -> datetime:
        """Record how an answer went and return when the question comes back. Raises NotFoundError."""
        await self._question(user_id, question_id)
        now = datetime.now(UTC)
        last = await self.repo.last_practice(user_id, question_id)
        gap = last.due_at - last.practiced_at if last and last.outcome == "good" else None
        due = next_due(outcome, now, gap)
        await self.repo.add_practice(user_id, question_id, outcome, now, due)
        if outcome == "good":
            await self.repo.update_question(user_id, question_id, {"practice_again": False})
        await self.db.commit()
        return due


def _columns(row: Interview) -> dict[str, Any]:
    return {name: getattr(row, name) for name in InterviewOut.model_fields if name != "questions"}
