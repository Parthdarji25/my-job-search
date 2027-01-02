from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine


# region: engine
def make_engine(url: str, pool_size: int) -> AsyncEngine:
    """Small pool with pre-ping. Prepared statements are off because Neon pools by transaction."""
    return create_async_engine(
        url,
        pool_size=pool_size,
        max_overflow=2,
        pool_pre_ping=True,
        hide_parameters=True,
        pool_recycle=240,
        connect_args={"prepare_threshold": None, "connect_timeout": 15},
    )


# endregion: engine


type StatePool = AsyncConnectionPool[AsyncConnection[DictRow]]


def make_state_pool(url: str) -> StatePool:
    """Two connections for the stored state of agent runs. None is open while no agent runs, so Neon can sleep."""
    return AsyncConnectionPool(
        make_url(url).set(drivername="postgresql").render_as_string(hide_password=False),
        connection_class=AsyncConnection[DictRow],
        min_size=0,
        max_size=2,
        max_idle=60,
        open=False,
        check=AsyncConnectionPool.check_connection,
        kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 15},
    )


def make_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
