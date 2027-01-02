import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

import httpx
from fastapi import APIRouter, FastAPI

from app.agents.runner import AgentRunner, load_engine, open_state
from app.ai.setup import make_ai
from app.api import (
    account,
    agents,
    applications,
    auth,
    details,
    health,
    insights,
    interviews,
    jobs,
    resumes,
    tasks,
    web_errors,
)
from app.api.errors import install_error_handlers
from app.api.middleware import install_middleware
from app.core.config import Settings, get_settings
from app.core.db import make_engine, make_sessionmaker
from app.core.logging import configure_logging
from app.core.monitoring import finish_reports, start_monitoring
from app.core.ratelimit import RateLimiter
from app.services.bundle import service_opener
from app.services.oauth import oauth_clients
from app.services.runs import RunStore


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(json=settings.env != "development")
    start_monitoring(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database_url = settings.database_url.get_secret_value()
        engine = make_engine(database_url, settings.db_pool_size)
        async with httpx.AsyncClient() as http, open_state(database_url) as pool:
            sessions = app.state.sessionmaker = make_sessionmaker(engine)
            app.state.http = http
            app.state.oauth = oauth_clients(settings, http)
            app.state.ai, app.state.embedder = make_ai(settings, http, sessions)
            services = service_opener(sessions, settings, app.state.embedder)
            runner = app.state.runner = AgentRunner(
                RunStore(sessions), app.state.ai, services, partial(load_engine, pool)
            )
            # In the background, so the first page does not wait for a sleeping database.
            recovering = asyncio.create_task(runner.recover())
            yield
            recovering.cancel()
            await runner.close()
        await engine.dispose()
        finish_reports()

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
    parts = (
        health,
        web_errors,
        auth,
        applications,
        interviews,
        details,
        tasks,
        account,
        jobs,
        resumes,
        agents,
        insights,
    )
    for module in parts:
        api.include_router(module.router)
    app.include_router(api)
    return app
