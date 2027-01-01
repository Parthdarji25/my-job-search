import uuid
from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OAuthAccount, Profile, Session, User


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def by_id(self, user_id: uuid.UUID) -> User | None:
        return await self.db.get(User, user_id)

    async def by_email(self, email: str) -> User | None:
        return await self.db.scalar(select(User).where(User.email == email))

    async def account(self, provider: str, subject: str) -> OAuthAccount | None:
        query = select(OAuthAccount).where(OAuthAccount.provider == provider, OAuthAccount.subject == subject)
        return await self.db.scalar(query)

    async def providers(self, user_id: uuid.UUID) -> list[str]:
        query = select(OAuthAccount.provider).where(OAuthAccount.user_id == user_id).order_by(OAuthAccount.provider)
        return list(await self.db.scalars(query))

    async def create(self, *, email: str, name: str) -> User:
        user = User(email=email, name=name)
        self.db.add(user)
        await self.db.flush()
        self.db.add(Profile(user_id=user.id))
        await self.db.flush()
        return user

    async def add_account(self, user_id: uuid.UUID, provider: str, subject: str) -> None:
        self.db.add(OAuthAccount(user_id=user_id, provider=provider, subject=subject))
        await self.db.flush()


class SessionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, user_id: uuid.UUID, token_hash: bytes, expires_at: datetime) -> None:
        self.db.add(Session(user_id=user_id, token_hash=token_hash, expires_at=expires_at))
        await self.db.flush()

    async def live_user(self, token_hash: bytes) -> User | None:
        query = (
            select(User)
            .join(Session, Session.user_id == User.id)
            .where(Session.token_hash == token_hash, Session.expires_at > func.now())
        )
        return await self.db.scalar(query)

    async def touch(self, token_hash: bytes, older_than: datetime) -> None:
        await self.db.execute(
            update(Session)
            .where(Session.token_hash == token_hash, Session.last_used_at < older_than)
            .values(last_used_at=func.now())
        )

    async def delete(self, token_hash: bytes) -> None:
        await self.db.execute(delete(Session).where(Session.token_hash == token_hash))

    async def delete_all(self, user_id: uuid.UUID) -> None:
        await self.db.execute(delete(Session).where(Session.user_id == user_id))

    async def delete_expired(self) -> int:
        gone = await self.db.scalars(delete(Session).where(Session.expires_at <= func.now()).returning(Session.id))
        return len(gone.all())
