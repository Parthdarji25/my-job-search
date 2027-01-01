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


def make_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
