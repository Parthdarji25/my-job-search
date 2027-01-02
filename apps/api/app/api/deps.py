from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.params import Depends as DependsMarker
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import User
from app.services.auth import AuthService

SESSION_COOKIE = "jobpilot_session"


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
DbDep = Annotated[AsyncSession, Depends(get_db)]


def get_auth(db: DbDep, settings: SettingsDep) -> AuthService:
    return AuthService(db, settings)


AuthDep = Annotated[AuthService, Depends(get_auth)]


async def get_current_user(request: Request, auth: AuthDep, settings: SettingsDep) -> User:
    return await auth.authenticate(request.cookies.get(settings.cookie_name(SESSION_COOKIE)))


CurrentUser = Annotated[User, Depends(get_current_user)]


PageCursor = Annotated[str | None, Query(max_length=200)]
PageLimit = Annotated[int, Query(ge=1, le=100)]


def forwarded(request: Request) -> list[str]:
    """The addresses a request collected on its way. Only the last ones are true: a sender can invent the others."""
    return [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]


# region: client-ip
def client_ip(request: Request, hops: int) -> str:
    """Use X-Forwarded-For only for the entries our own proxies added, counted from the right."""
    chain = forwarded(request)
    if hops and len(chain) >= hops:
        return chain[-hops]
    return request.client.host if request.client else "unknown"


# endregion: client-ip


def rate_limit(scope: str, *, limit: int, seconds: int) -> DependsMarker:
    """For public routes: counts per address."""

    def check(request: Request, settings: SettingsDep) -> None:
        ip = client_ip(request, settings.trusted_proxy_hops)
        request.app.state.limiter.check(f"{scope}:{ip}", limit=limit, seconds=seconds)

    marker: DependsMarker = Depends(check)
    return marker


def person_limit(scope: str, *, limit: int, seconds: int) -> DependsMarker:
    """For signed-in routes: counts per person, so people in one office do not use up each other's requests."""

    def check(request: Request, user: CurrentUser) -> None:
        request.app.state.limiter.check(f"{scope}:{user.id}", limit=limit, seconds=seconds)

    marker: DependsMarker = Depends(check)
    return marker
