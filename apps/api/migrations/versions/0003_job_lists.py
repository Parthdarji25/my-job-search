"""job lists: newest first by posting date, or by the day we found the job

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ix_jobs_open_posted", table_name="jobs")
    op.create_index(
        "ix_jobs_listed",
        "jobs",
        [sa.text("coalesce(posted_at, created_at) DESC"), sa.text("id DESC")],
        postgresql_where=sa.text("closed_at IS NULL"),
    )
    op.create_index("ix_jobs_created_at", "jobs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_jobs_created_at", table_name="jobs")
    op.drop_index("ix_jobs_listed", table_name="jobs")
    op.create_index("ix_jobs_open_posted", "jobs", ["posted_at", "id"], postgresql_where=sa.text("closed_at IS NULL"))
