"""Count the reminders that are due, without names or titles: python -m app.jobs.reminders

Nothing has to run on time. Home and the calendar work out reminders when someone opens them.
"""

import asyncio

from app.core.config import get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.loop import new_event_loop
from app.services.reminders import ReminderService


async def main() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url.get_secret_value(), settings.db_pool_size)
    try:
        async with make_sessionmaker(engine)() as db:
            reminders, people = await ReminderService(db).count_due()
    finally:
        await engine.dispose()
    print(f"reminders due: {reminders}, people: {people}")


if __name__ == "__main__":
    with asyncio.Runner(loop_factory=new_event_loop) as runner:
        runner.run(main())
