import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, NotSignedInError
from app.core.security import hash_token, new_token
from app.models import User
from app.repositories.idempotency import IdempotencyRepository
from app.repositories.users import SessionRepository, UserRepository
from app.services.oauth import Identity


class AccountLinkRequiredError(ConflictError):
    """The email belongs to an account that uses another sign-in method."""

    code = "account_link_required"

    def __init__(self, existing: list[str]) -> None:
        names = " or ".join(p.capitalize() if p != "github" else "GitHub" for p in existing)
        super().__init__(
            f"This email already has an account. Sign in with {names}, then connect this method in Settings."
        )
        self.existing = existing


class AuthService:
    """Owns identities and sessions."""

    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self.db, self.settings = db, settings
        self.users, self.sessions = UserRepository(db), SessionRepository(db)

    async def sign_in(self, identity: Identity, *, current_user_id: uuid.UUID | None = None) -> tuple[User, str]:
        """Sign in with a verified identity and return the user with a new session token.

        Rules: a known identity signs in to its own account. A new identity is linked only to the account that is
        already signed in; an email match alone never links, because that would let one provider take over another.
        Raises AccountLinkRequiredError when the email has an account, and ConflictError when the identity belongs
        to someone else.
        """
        account = await self.users.account(identity.provider, identity.subject)
        if account is not None:
            if current_user_id is not None and account.user_id != current_user_id:
                raise ConflictError("That sign-in method is connected to a different account.")
            user = await self.users.by_id(account.user_id)
        elif current_user_id is not None:
            user = await self.users.by_id(current_user_id)
            if user is not None:
                await self.users.add_account(user.id, identity.provider, identity.subject)
        else:
            existing = await self.users.by_email(identity.email)
            if existing is not None:
                raise AccountLinkRequiredError(await self.users.providers(existing.id))
            user = await self.users.create(email=identity.email, name=identity.name)
            await self.users.add_account(user.id, identity.provider, identity.subject)
        if user is None:
            raise NotFoundError("This account no longer exists.")
        token = new_token()
        expires = datetime.now(UTC) + timedelta(days=self.settings.session_days)
        await self.sessions.create(user.id, hash_token(token), expires)
        await self.db.commit()
        return user, token

    async def authenticate(self, token: str | None) -> User:
        """Return the user of a live session. Raises NotSignedInError for a missing, unknown or expired token."""
        user = await self.sessions.live_user(hash_token(token)) if token else None
        if token is None or user is None:
            raise NotSignedInError("Your session has ended. Please sign in again.")
        await self.sessions.touch(hash_token(token), datetime.now(UTC) - timedelta(hours=1))
        await self.db.commit()
        return user

    async def connected_providers(self, user_id: uuid.UUID) -> list[str]:
        """List the sign-in methods connected to the user's account."""
        return await self.users.providers(user_id)

    async def sign_out(self, token: str) -> None:
        """End one session. Unknown tokens are ignored."""
        await self.sessions.delete(hash_token(token))
        await self.db.commit()

    async def sign_out_everywhere(self, user_id: uuid.UUID) -> None:
        """End every session of the user, including the current one."""
        await self.sessions.delete_all(user_id)
        await self.db.commit()

    async def clean_up(self) -> dict[str, int]:
        """Delete sessions that ended, and what protects against double saves after 30 days: no retry comes so late."""
        month = datetime.now(UTC) - timedelta(days=30)
        deleted = {
            "ended_sessions": await self.sessions.delete_expired(),
            "old_save_keys": await IdempotencyRepository(self.db).delete_old(month),
        }
        await self.db.commit()
        return deleted
