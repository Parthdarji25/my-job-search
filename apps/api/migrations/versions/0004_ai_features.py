"""ai features: run details, tailored resumes, profile vectors, and the checkpoint tables of LangGraph

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The tables of langgraph-checkpoint-postgres 3.3.1, as its own setup() makes them. They are written out here, so one
# tool owns the whole schema and the app needs no right to create tables. A test fails when a new version adds a step.
CHECKPOINT_STEPS = 10
CHECKPOINT_TABLES = """
CREATE TABLE checkpoint_migrations (v INTEGER PRIMARY KEY);
CREATE TABLE checkpoints (
    thread_id TEXT NOT NULL,
    checkpoint_ns TEXT NOT NULL DEFAULT '',
    checkpoint_id TEXT NOT NULL,
    parent_checkpoint_id TEXT,
    type TEXT,
    checkpoint JSONB NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}',
    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
);
CREATE TABLE checkpoint_blobs (
    thread_id TEXT NOT NULL,
    checkpoint_ns TEXT NOT NULL DEFAULT '',
    channel TEXT NOT NULL,
    version TEXT NOT NULL,
    type TEXT NOT NULL,
    blob BYTEA,
    PRIMARY KEY (thread_id, checkpoint_ns, channel, version)
);
CREATE TABLE checkpoint_writes (
    thread_id TEXT NOT NULL,
    checkpoint_ns TEXT NOT NULL DEFAULT '',
    checkpoint_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    idx INTEGER NOT NULL,
    channel TEXT NOT NULL,
    type TEXT,
    blob BYTEA NOT NULL,
    task_path TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
);
CREATE INDEX checkpoints_thread_id_idx ON checkpoints (thread_id);
CREATE INDEX checkpoint_blobs_thread_id_idx ON checkpoint_blobs (thread_id);
CREATE INDEX checkpoint_writes_thread_id_idx ON checkpoint_writes (thread_id);
"""

# A checkpoint can hold a pasted email or resume lines. It has no user_id, so it goes with its run, which goes with
# the account.
DELETE_WITH_RUN = """
CREATE FUNCTION delete_run_checkpoints() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM checkpoint_writes WHERE thread_id = OLD.id::text;
    DELETE FROM checkpoint_blobs WHERE thread_id = OLD.id::text;
    DELETE FROM checkpoints WHERE thread_id = OLD.id::text;
    RETURN OLD;
END $$;
CREATE TRIGGER agent_runs_delete_checkpoints AFTER DELETE ON agent_runs
    FOR EACH ROW EXECUTE FUNCTION delete_run_checkpoints();
"""


def upgrade() -> None:
    op.create_table(
        "profile_embeddings",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=False),
        sa.Column("embedding_model", sa.String(length=100), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_profile_embeddings_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_profile_embeddings")),
    )

    op.add_column("agent_runs", sa.Column("action", sa.String(length=30), nullable=False))
    op.add_column("agent_runs", sa.Column("attempts", sa.Integer(), nullable=False))
    op.add_column("agent_runs", sa.Column("job_id", sa.Uuid(), nullable=True))
    op.add_column("agent_runs", sa.Column("question_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_agent_runs_job_id"), "agent_runs", ["job_id"])
    op.create_index(op.f("ix_agent_runs_question_id"), "agent_runs", ["question_id"])
    op.create_foreign_key(op.f("fk_agent_runs_job_id"), "agent_runs", "jobs", ["job_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key(
        op.f("fk_agent_runs_question_id"),
        "agent_runs",
        "interview_questions",
        ["question_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.alter_column("agent_runs", "prompt_version", type_=sa.String(length=100))
    op.alter_column("agent_runs", "model", type_=sa.String(length=300))
    op.create_index("ix_agent_proposals_status", "agent_proposals", ["status", "created_at"])

    op.alter_column("ai_provider_state", "provider", new_column_name="name", type_=sa.String(length=140))

    op.add_column("applications", sa.Column("cover_letter", sa.Text(), nullable=True))
    op.add_column("jobs", sa.Column("enriched_hash", sa.String(length=64), nullable=True))

    op.add_column("resumes", sa.Column("content_hash", sa.String(length=64), nullable=False))
    op.add_column("resume_versions", sa.Column("based_on_id", sa.Uuid(), nullable=True))
    op.add_column("resume_versions", sa.Column("origin", sa.String(length=20), nullable=False))
    op.create_check_constraint("origin", "resume_versions", "origin IN ('upload', 'typed', 'tailored')")
    op.create_index(op.f("ix_resume_versions_based_on_id"), "resume_versions", ["based_on_id"])
    op.create_foreign_key(
        op.f("fk_resume_versions_based_on_id"),
        "resume_versions",
        "resume_versions",
        ["based_on_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.execute(CHECKPOINT_TABLES)
    op.execute(
        sa.text("INSERT INTO checkpoint_migrations (v) SELECT generate_series(0, :last)").bindparams(
            last=CHECKPOINT_STEPS - 1
        )
    )
    op.execute(DELETE_WITH_RUN)


def downgrade() -> None:
    op.execute("DROP TRIGGER agent_runs_delete_checkpoints ON agent_runs")
    op.execute("DROP FUNCTION delete_run_checkpoints()")
    op.execute("DROP TABLE checkpoint_writes, checkpoint_blobs, checkpoints, checkpoint_migrations")

    op.drop_constraint(op.f("fk_resume_versions_based_on_id"), "resume_versions", type_="foreignkey")
    op.drop_index(op.f("ix_resume_versions_based_on_id"), table_name="resume_versions")
    op.drop_constraint("origin", "resume_versions", type_="check")
    op.drop_column("resume_versions", "origin")
    op.drop_column("resume_versions", "based_on_id")
    op.drop_column("resumes", "content_hash")

    op.drop_column("jobs", "enriched_hash")
    op.drop_column("applications", "cover_letter")

    op.execute("DELETE FROM ai_provider_state")
    op.alter_column("ai_provider_state", "name", new_column_name="provider", type_=sa.String(length=30))

    op.drop_index("ix_agent_proposals_status", table_name="agent_proposals")
    op.alter_column("agent_runs", "model", type_=sa.String(length=100), postgresql_using="left(model, 100)")
    op.alter_column(
        "agent_runs", "prompt_version", type_=sa.String(length=40), postgresql_using="left(prompt_version, 40)"
    )
    op.drop_constraint(op.f("fk_agent_runs_question_id"), "agent_runs", type_="foreignkey")
    op.drop_constraint(op.f("fk_agent_runs_job_id"), "agent_runs", type_="foreignkey")
    op.drop_index(op.f("ix_agent_runs_question_id"), table_name="agent_runs")
    op.drop_index(op.f("ix_agent_runs_job_id"), table_name="agent_runs")
    op.drop_column("agent_runs", "question_id")
    op.drop_column("agent_runs", "job_id")
    op.drop_column("agent_runs", "attempts")
    op.drop_column("agent_runs", "action")

    op.drop_table("profile_embeddings")
