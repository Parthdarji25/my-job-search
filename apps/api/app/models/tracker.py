import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimesMixin, UserOwnedMixin, one_of
from app.models.jobs import SALARY_PERIODS

STAGES = ("saved", "applied", "screening", "interview", "offer", "accepted", "rejected", "withdrawn")
ROUND_TYPES = ("hr", "technical", "coding", "system_design", "managerial", "other")
ROUND_MODES = ("video", "phone", "onsite", "take_home")
ROUND_RESULTS = ("pending", "passed", "failed", "cancelled")
DIFFICULTIES = ("easy", "medium", "hard")
OUTCOMES = ("good", "okay", "poor")


def application_fk(*, nullable: bool = False) -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True, nullable=nullable)


class Application(IdMixin, UserOwnedMixin, TimesMixin, Base):
    """One job the user is tracking. It keeps its own copy of the basics, so it outlives the listing."""

    __tablename__ = "applications"
    # region: rules
    __table_args__ = (
        one_of("stage", STAGES),
        one_of("salary_period", SALARY_PERIODS),
        CheckConstraint("stage = 'saved' OR applied_at IS NOT NULL", name="applied_has_date"),
        CheckConstraint("salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max", name="salary_range"),
        Index("ix_applications_board", "user_id", "stage", "position", postgresql_where=text("deleted_at IS NULL")),
        Index("ix_applications_duplicate", "user_id", "duplicate_key"),
    )

    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), index=True)
    # endregion: rules
    resume_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(500))
    company: Mapped[str] = mapped_column(String(300))
    url: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(500))
    work_mode: Mapped[str | None] = mapped_column(String(20))
    employment_type: Mapped[str | None] = mapped_column(String(40))
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    salary_period: Mapped[str | None] = mapped_column(String(10))
    source: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    cover_letter: Mapped[str | None] = mapped_column(Text)
    stage: Mapped[str] = mapped_column(String(20), default="saved")
    position: Mapped[float] = mapped_column(default=0.0)
    applied_at: Mapped[date | None]
    applied_via: Mapped[str | None] = mapped_column(String(100))
    next_follow_up_at: Mapped[datetime | None]
    stage_changed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    duplicate_key: Mapped[str] = mapped_column(String(64))
    version: Mapped[int] = mapped_column(default=1)
    deleted_at: Mapped[datetime | None]


class ApplicationEvent(IdMixin, UserOwnedMixin, Base):
    """Immutable history. A database trigger refuses updates."""

    __tablename__ = "application_events"

    application_id: Mapped[uuid.UUID] = application_fk()
    kind: Mapped[str] = mapped_column(String(40))
    from_stage: Mapped[str | None] = mapped_column(String(20))
    to_stage: Mapped[str | None] = mapped_column(String(20))
    actor: Mapped[str] = mapped_column(String(20), default="user")
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())


class Contact(IdMixin, UserOwnedMixin, TimesMixin, Base):
    __tablename__ = "contacts"

    application_id: Mapped[uuid.UUID] = application_fk()
    name: Mapped[str] = mapped_column(String(200))
    role: Mapped[str | None] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(50))


class Interview(IdMixin, UserOwnedMixin, TimesMixin, Base):
    """One interview round. Times are UTC; the original timezone is kept beside them."""

    __tablename__ = "interviews"
    __table_args__ = (
        one_of("kind", ROUND_TYPES),
        one_of("mode", ROUND_MODES),
        one_of("result", ROUND_RESULTS),
        CheckConstraint("ends_at IS NULL OR starts_at < ends_at", name="ends_after_start"),
    )

    application_id: Mapped[uuid.UUID] = application_fk()
    kind: Mapped[str] = mapped_column(String(20), default="other")
    mode: Mapped[str | None] = mapped_column(String(20))
    starts_at: Mapped[datetime | None]
    ends_at: Mapped[datetime | None]
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    interviewer: Mapped[str | None] = mapped_column(String(200))
    result: Mapped[str] = mapped_column(String(20), default="pending")
    deleted_at: Mapped[datetime | None]


class InterviewQuestion(IdMixin, UserOwnedMixin, TimesMixin, Base):
    __tablename__ = "interview_questions"
    __table_args__ = (
        one_of("difficulty", DIFFICULTIES),
        one_of("outcome", OUTCOMES),
        Index(
            "ix_interview_questions_similar",
            "question",
            postgresql_using="gin",
            postgresql_ops={"question": "gin_trgm_ops"},
        ),
    )

    interview_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    topic: Mapped[str | None] = mapped_column(String(100))
    difficulty: Mapped[str | None] = mapped_column(String(10))
    my_answer: Mapped[str | None] = mapped_column(Text)
    outcome: Mapped[str | None] = mapped_column(String(10))
    better_answer: Mapped[str | None] = mapped_column(Text)
    practice_again: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)
    deleted_at: Mapped[datetime | None]


class QuestionPractice(IdMixin, UserOwnedMixin, Base):
    __tablename__ = "question_practice"
    __table_args__ = (one_of("outcome", OUTCOMES),)

    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interview_questions.id", ondelete="CASCADE"), index=True)
    outcome: Mapped[str] = mapped_column(String(10))
    practiced_at: Mapped[datetime] = mapped_column(server_default=func.now())
    due_at: Mapped[datetime]


class Task(IdMixin, UserOwnedMixin, TimesMixin, Base):
    __tablename__ = "tasks"

    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(300))
    due_at: Mapped[datetime | None] = mapped_column(index=True)
    done_at: Mapped[datetime | None]


class Note(IdMixin, UserOwnedMixin, TimesMixin, Base):
    __tablename__ = "notes"

    application_id: Mapped[uuid.UUID] = application_fk()
    body: Mapped[str] = mapped_column(Text)
