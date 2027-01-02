import uuid

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.runner import AgentRunner
from app.core.errors import InvalidInputError, NotFoundError
from app.repositories.account import AccountRepository
from app.repositories.agents import RunRepository
from app.repositories.users import UserRepository

log = structlog.get_logger()


class AccountService:
    """Owns account deletion."""

    def __init__(self, db: AsyncSession, runner: AgentRunner) -> None:
        self.db, self.runner, self.repo, self.users = db, runner, AccountRepository(db), UserRepository(db)

    async def delete(self, user_id: uuid.UUID, confirm_email: str) -> None:
        """Permanently remove the account with its sessions, calendar link and every record it owns.

        Agents that work for the person stop first, so none of them can write anything afterwards. Raises
        InvalidInputError when the typed email does not match, and NotFoundError when it is already gone.
        """
        user = await self.users.by_id(user_id)
        if user is None:
            raise NotFoundError("This account no longer exists.")
        if confirm_email.lower() != user.email:
            raise InvalidInputError(
                "Some fields need attention.", fields={"confirm_email": "This is not the email of your account."}
            )
        for run_id in await RunRepository(self.db).open_ids(user_id):
            await self.runner.cancel(run_id)
        await self.repo.delete_user(user_id)
        await self.db.commit()
        # A restored backup can bring the account back. With this line it can be deleted again, see docs/runbook.md.
        log.info("account deleted", user_id=str(user_id))
