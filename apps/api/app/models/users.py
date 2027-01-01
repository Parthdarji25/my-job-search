import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, LargeBinary, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimesMixin, UserOwnedMixin, one_of

PROVIDERS = ("google", "github", "test")


class User(IdMixin, TimesMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True)
    name: Mapped[str] = mapped_column(String(200), default="")


class OAuthAccount(IdMixin, UserOwnedMixin, TimesMixin, Base):
    __tablename__ = "oauth_accounts"
    __table_args__ = (UniqueConstraint("provider", "subject"), one_of("provider", PROVIDERS))

    provider: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str] = mapped_column(String(255))


class Session(IdMixin, UserOwnedMixin, Base):
    """A signed-in browser. Only the hash of the cookie value is stored."""

    __tablename__ = "sessions"

    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_used_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(index=True)


class Profile(TimesMixin, Base):
    """What the user is looking for. Skills are confirmed by the user, never only parsed."""

    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    headline: Mapped[str] = mapped_column(String(200), default="")
    target_roles: Mapped[list[str]] = mapped_column(ARRAY(String(120)), server_default=text("'{}'"))
    target_locations: Mapped[list[str]] = mapped_column(ARRAY(String(120)), server_default=text("'{}'"))
    skills: Mapped[list[str]] = mapped_column(ARRAY(String(80)), server_default=text("'{}'"))
    seniority: Mapped[str | None] = mapped_column(String(20))
    remote_ok: Mapped[bool] = mapped_column(default=True)
    preferences: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'"))
    setup_done_at: Mapped[datetime | None]
    calendar_token_hash: Mapped[bytes | None] = mapped_column(LargeBinary(32), unique=True)


class IdempotencyKey(IdMixin, UserOwnedMixin, Base):
    """Remembers the first response to a create request, so a retry returns it instead of a second record."""

    __tablename__ = "idempotency_keys"
    __table_args__ = (UniqueConstraint("user_id", "scope", "key"),)

    scope: Mapped[str] = mapped_column(String(50))
    key: Mapped[str] = mapped_column(String(100))
    request_hash: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
