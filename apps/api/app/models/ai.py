import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, LargeBinary, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimesMixin, UserOwnedMixin, one_of

RUN_STATUSES = ("queued", "running", "waiting", "succeeded", "failed", "cancelled")
PROPOSAL_STATUSES = ("pending", "applied", "rejected", "expired")


class Resume(IdMixin, UserOwnedMixin, TimesMixin, Base):
    """The uploaded file. It lives in Postgres because the free host has no disk."""

    __tablename__ = "resumes"

    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)


class ResumeVersion(IdMixin, UserOwnedMixin, TimesMixin, Base):
    """Structured resume. Each line in `data` has a stable ID that AI claims must cite."""

    __tablename__ = "resume_versions"

    resume_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
    confirmed_at: Mapped[datetime | None]


class AgentRun(IdMixin, UserOwnedMixin, TimesMixin, Base):
    """What an agent did. Holds counts and status, never resume or email text."""

    __tablename__ = "agent_runs"
    __table_args__ = (one_of("status", RUN_STATUSES), Index("ix_agent_runs_status", "status"))

    agent: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"), index=True
    )
    prompt_version: Mapped[str | None] = mapped_column(String(40))
    model: Mapped[str | None] = mapped_column(String(100))
    used_backup: Mapped[bool] = mapped_column(default=False)
    steps: Mapped[int] = mapped_column(default=0)
    llm_calls: Mapped[int] = mapped_column(default=0)
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    latency_ms: Mapped[int] = mapped_column(default=0)
    error_code: Mapped[str | None] = mapped_column(String(50))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    heartbeat_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AgentProposal(IdMixin, UserOwnedMixin, TimesMixin, Base):
    __tablename__ = "agent_proposals"
    __table_args__ = (one_of("status", PROPOSAL_STATUSES),)

    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    application_version: Mapped[int | None]
    decided_at: Mapped[datetime | None]


class AIUsage(IdMixin, Base):
    """Quota counters per provider, model and window. Kept in Postgres so a restart does not reset them."""

    __tablename__ = "ai_usage"
    __table_args__ = (
        UniqueConstraint("provider", "model", "window_start", "period"),
        one_of("period", ("minute", "day")),
    )

    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(100))
    period: Mapped[str] = mapped_column(String(10))
    window_start: Mapped[datetime] = mapped_column(index=True)
    requests: Mapped[int] = mapped_column(default=0)
    tokens: Mapped[int] = mapped_column(default=0)
    neurons: Mapped[int] = mapped_column(default=0)


class AIProviderState(Base):
    __tablename__ = "ai_provider_state"

    provider: Mapped[str] = mapped_column(String(30), primary_key=True)
    failures_in_row: Mapped[int] = mapped_column(default=0)
    skip_until: Mapped[datetime | None]


class AIUserUsage(IdMixin, UserOwnedMixin, Base):
    __tablename__ = "ai_user_usage"
    __table_args__ = (UniqueConstraint("user_id", "day"),)

    day: Mapped[date]
    runs: Mapped[int] = mapped_column(default=0)


class AICache(Base):
    """Results by input hash. `user_id` is set for personal results, so they go when the account goes."""

    __tablename__ = "ai_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    task: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(100))
    value: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
