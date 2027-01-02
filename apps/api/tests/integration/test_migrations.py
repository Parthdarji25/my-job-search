"""The migrations alone build the tables that the code expects, and each of them can be undone."""

import psycopg
from alembic import command

from tests.conftest import new_database

LEFT = """
SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'v', 'S')
UNION ALL
SELECT proname FROM pg_proc WHERE pronamespace = 'public'::regnamespace
    AND NOT EXISTS (SELECT FROM pg_depend WHERE objid = pg_proc.oid AND deptype = 'e')
"""


def test_up_down_and_up_again(server_url: str, worker_id: str) -> None:
    with new_database(server_url, f"migrations{worker_id}") as config:
        # region: both-ways
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        with psycopg.connect(config.attributes["url"].replace("+psycopg", "")) as connection:
            left = {name for (name,) in connection.execute(LEFT)}
        assert left == {"alembic_version"}, "a way back leaves something behind"
        command.upgrade(config, "head")
        # Fails when a table, column or index of the code is missing in the database, or the other way round.
        command.check(config)
        # endregion: both-ways
