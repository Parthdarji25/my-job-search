"""question bank: similar-text index and undo for deleted questions

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.add_column("interview_questions", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "ix_interview_questions_similar",
        "interview_questions",
        ["question"],
        postgresql_using="gin",
        postgresql_ops={"question": "gin_trgm_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_interview_questions_similar", table_name="interview_questions")
    op.drop_column("interview_questions", "deleted_at")
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
