"""Delete what nobody needs any more: python -m app.jobs.cleanup"""

import asyncio

import httpx

from app.ai.config import ai_config
from app.core.config import get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.loop import new_event_loop
from app.services.auth import AuthService
from app.services.ingestion import IngestionService
from app.services.proposals import ProposalService
from app.services.runs import RunStore


async def main() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url.get_secret_value(), settings.db_pool_size)
    try:
        async with httpx.AsyncClient() as http:
            sessions = make_sessionmaker(engine)
            deleted = await IngestionService(sessions, settings, http).clean_up()
            async with sessions() as db:
                deleted["expired_suggestions"] = await ProposalService(db).expire_old()
                deleted |= await AuthService(db, settings).clean_up()
            deleted |= await RunStore(sessions).clean_up(ai_config().cache_days)
    finally:
        await engine.dispose()
    print(", ".join(f"{name.replace('_', ' ')}: {count}" for name, count in deleted.items()))


if __name__ == "__main__":
    with asyncio.Runner(loop_factory=new_event_loop) as runner:
        runner.run(main())
