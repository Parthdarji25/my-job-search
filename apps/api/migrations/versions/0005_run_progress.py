"""run progress: what a run is doing, one proposal per run, and no stored state after a run ended

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Migration 0004 removes the checkpoints of a deleted run. A run that ended needs them no more either, and they can hold
# a pasted email, so every way a run can end removes them in the same transaction.
DELETE_AT_END = """
CREATE TRIGGER agent_runs_end_checkpoints AFTER UPDATE OF status ON agent_runs
    FOR EACH ROW WHEN (NEW.status IN ('succeeded', 'failed', 'cancelled'))
    EXECUTE FUNCTION delete_run_checkpoints();
"""


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("progress", sa.String(length=80), nullable=True))
    op.drop_index(op.f("ix_agent_proposals_run_id"), table_name="agent_proposals")
    # A graph step runs again after a restart. This makes sure that it cannot propose the same thing twice.
    op.create_index(op.f("ix_agent_proposals_run_id"), "agent_proposals", ["run_id"], unique=True)
    op.execute(DELETE_AT_END)


def downgrade() -> None:
    op.execute("DROP TRIGGER agent_runs_end_checkpoints ON agent_runs")
    op.drop_index(op.f("ix_agent_proposals_run_id"), table_name="agent_proposals")
    op.create_index(op.f("ix_agent_proposals_run_id"), "agent_proposals", ["run_id"])
    op.drop_column("agent_runs", "progress")
