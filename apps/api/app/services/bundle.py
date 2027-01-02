"""All services an agent tool may need, on one short database session."""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from functools import cached_property

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.embeddings import Embedder
from app.core.config import Settings
from app.services.applications import ApplicationService
from app.services.interviews import InterviewService
from app.services.jobs import JobService
from app.services.profile import ProfileService
from app.services.proposals import ProposalService
from app.services.reminders import ReminderService
from app.services.resumes import ResumeService


class Services:
    """Makes each service when a tool first asks for it."""

    def __init__(self, db: AsyncSession, settings: Settings, embedder: Embedder) -> None:
        self.db, self.settings, self.embedder = db, settings, embedder

    @cached_property
    def applications(self) -> ApplicationService:
        return ApplicationService(self.db)

    @cached_property
    def interviews(self) -> InterviewService:
        return InterviewService(self.db)

    @cached_property
    def jobs(self) -> JobService:
        return JobService(self.db, self.settings, self.embedder)

    @cached_property
    def profiles(self) -> ProfileService:
        return ProfileService(self.db)

    @cached_property
    def proposals(self) -> ProposalService:
        return ProposalService(self.db)

    @cached_property
    def reminders(self) -> ReminderService:
        return ReminderService(self.db)

    @cached_property
    def resumes(self) -> ResumeService:
        return ResumeService(self.db)


OpenServices = Callable[[], AbstractAsyncContextManager[Services]]


def service_opener(sessions: async_sessionmaker[AsyncSession], settings: Settings, embedder: Embedder) -> OpenServices:
    """A function that opens the services for one tool call, so no connection is held while a model answers."""

    @asynccontextmanager
    async def opened() -> AsyncIterator[Services]:
        async with sessions() as db:
            yield Services(db, settings, embedder)

    return opened
