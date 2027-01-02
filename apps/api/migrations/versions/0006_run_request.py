"""run request: what a run was asked for, so a restart can begin it again, until the run ends

Revision ID: 0006
Revises: 0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The request can hold a pasted email. As with the checkpoints, every way a run can end removes it at the same moment.
CLEAR_AT_END = """
CREATE FUNCTION clear_run_request() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.request = NULL;
    RETURN NEW;
END $$;
CREATE TRIGGER agent_runs_end_request BEFORE UPDATE OF status ON agent_runs
    FOR EACH ROW WHEN (NEW.status IN ('succeeded', 'failed', 'cancelled'))
    EXECUTE FUNCTION clear_run_request();
"""


# region: both-ways
def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("request", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.execute(CLEAR_AT_END)


def downgrade() -> None:
    op.execute("DROP TRIGGER agent_runs_end_request ON agent_runs")
    op.execute("DROP FUNCTION clear_run_request()")
    op.drop_column("agent_runs", "request")


# endregion: both-ways
