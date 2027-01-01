import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, Computed, ForeignKey, Index, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimesMixin, UserOwnedMixin, one_of

EMBEDDING_DIMENSIONS = 1024
SALARY_PERIODS = ("year", "month", "day", "hour")


class Company(IdMixin, TimesMixin, Base):
    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(300))
    normalized_name: Mapped[str] = mapped_column(String(300), unique=True)


class Job(IdMixin, TimesMixin, Base):
    """A listing from a source, or a private job the user typed in (source 'manual')."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("(source = 'manual') = (owner_user_id IS NOT NULL)", name="manual_has_owner"),
        CheckConstraint("salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max", name="salary_range"),
        one_of("salary_period", SALARY_PERIODS),
        Index("uq_jobs_source_external_id", "source", "external_id", unique=True),
        Index("ix_jobs_search", "search", postgresql_using="gin"),
        Index(
            "ix_jobs_listed",
            text("coalesce(posted_at, created_at) DESC"),
            text("id DESC"),
            postgresql_where=text("closed_at IS NULL"),
        ),
        Index("ix_jobs_created_at", "created_at"),
        Index("ix_jobs_dedupe_key", "dedupe_key"),
        Index("ix_jobs_owner_user_id", "owner_user_id"),
        Index("ix_jobs_company_id", "company_id"),
    )

    source: Mapped[str] = mapped_column(String(30))
    external_id: Mapped[str] = mapped_column(String(300))
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"))
    public_only: Mapped[bool] = mapped_column(default=False)
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(500))
    remote: Mapped[bool | None]
    seniority: Mapped[str | None] = mapped_column(String(20))
    employment_type: Mapped[str | None] = mapped_column(String(40))
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    salary_period: Mapped[str | None] = mapped_column(String(10))
    skills: Mapped[list[str]] = mapped_column(ARRAY(String(80)), server_default=text("'{}'"))
    posted_at: Mapped[datetime | None]
    dedupe_key: Mapped[str] = mapped_column(String(64))
    content_hash: Mapped[str] = mapped_column(String(64))
    # The content that AI already read for missing details, so no listing is read twice.
    enriched_hash: Mapped[str | None] = mapped_column(String(64))
    missed_runs: Mapped[int] = mapped_column(default=0)
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    closed_at: Mapped[datetime | None]
    search_text: Mapped[str] = mapped_column(Text, default="")
    # region: search-column
    search: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(title, '')), 'A') || "
            "setweight(to_tsvector('english', coalesce(search_text, '')), 'B')",
            persisted=True,
        ),
        deferred=True,
    )
    # endregion: search-column


class JobDescription(Base):
    """Sanitized description. Kept apart because it is large and can be fetched again, so backups skip it."""

    __tablename__ = "job_descriptions"

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    html: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)


class JobEmbedding(Base):
    __tablename__ = "job_embeddings"
    __table_args__ = (
        Index(
            "ix_job_embeddings_vector",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))
    embedding_model: Mapped[str] = mapped_column(String(100))
    content_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class SavedSearch(IdMixin, UserOwnedMixin, TimesMixin, Base):
    __tablename__ = "saved_searches"

    name: Mapped[str] = mapped_column(String(120))
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())


class IngestionRun(IdMixin, Base):
    __tablename__ = "ingestion_runs"
    __table_args__ = (
        one_of("status", ("running", "success", "partial", "failed")),
        Index("ix_ingestion_runs_source_started", "source", "started_at"),
    )

    source: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="running")
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None]
    fetched: Mapped[int] = mapped_column(default=0)
    created: Mapped[int] = mapped_column(default=0)
    updated: Mapped[int] = mapped_column(default=0)
    closed: Mapped[int] = mapped_column(default=0)
    invalid: Mapped[int] = mapped_column(default=0)
    errors: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
