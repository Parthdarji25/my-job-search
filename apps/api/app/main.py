from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, FastAPI

from app.ai.setup import make_ai
from app.api import account, applications, auth, details, health, interviews, jobs, resumes, tasks
from app.api.errors import install_error_handlers
from app.api.middleware import install_middleware
from app.core.config import Settings, get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.logging import configure_logging
from app.core.ratelimit import RateLimiter
from app.services.oauth import oauth_clients


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(json=settings.env != "development")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = make_engine(settings.database_url.get_secret_value(), settings.db_pool_size)
        async with httpx.AsyncClient() as http:
            app.state.sessionmaker = make_sessionmaker(engine)
            app.state.http = http
            app.state.oauth = oauth_clients(settings, http)
            app.state.ai, app.state.embedder = make_ai(settings, http, app.state.sessionmaker)
            yield
        await engine.dispose()

    docs = None if settings.is_production else "/api/docs"
    app = FastAPI(
        title=f"{settings.app_name} API",
        lifespan=lifespan,
        docs_url=docs,
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
    )
    app.state.settings = settings
    app.state.limiter = RateLimiter()
    install_middleware(app, settings)
    install_error_handlers(app)
    api = APIRouter(prefix="/api")
    for module in (health, auth, applications, interviews, details, tasks, account, jobs, resumes):
        api.include_router(module.router)
    app.include_router(api)
    return app
