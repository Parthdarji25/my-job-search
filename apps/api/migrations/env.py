"""Runs migrations over the direct database URL, never the pooled one."""

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import get_settings
from app.models import Base

# Tables of the LangGraph checkpointer. Migration 0004 makes them, and no model describes them.
EXTERNAL_TABLES = {"checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"}


def include_name(name: str | None, type_: str, _parents: object) -> bool:
    return not (type_ == "table" and name in EXTERNAL_TABLES)


def run() -> None:
    if context.is_offline_mode():
        context.configure(url=get_settings().migration_url, target_metadata=Base.metadata, literal_binds=True)
        with context.begin_transaction():
            context.run_migrations()
        return
    url = context.config.attributes.get("url") or get_settings().migration_url
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=Base.metadata, include_name=include_name, compare_type=True
        )
        with context.begin_transaction():
            context.run_migrations()


run()
