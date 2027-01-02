import asyncio
import os
import re
import socket
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import sql
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.agents.engine import Engine
from app.agents.runner import AgentRunner
from app.ai.config import ai_config
from app.ai.embeddings import Embedder
from app.ai.router import AIProvider
from app.core.config import Settings
from app.core.loop import new_event_loop
from app.core.ratelimit import RateLimiter
from app.main import create_app
from app.services.bundle import service_opener
from app.services.runs import RunStore

ORIGIN = "http://localhost:3100"
THIS_COMPUTER = {None, "", "localhost", "127.0.0.1", "::1"}
API_ROOT = Path(__file__).resolve().parent.parent


def pytest_addoption(parser: pytest.Parser) -> None:
    """Options of `make evals`."""
    parser.addoption("--evals-report", action="store_true", help="write tests/evals/report.md")
    parser.addoption("--evals-record", action="store_true", help="ask the real models and store their answers")


@pytest.fixture(scope="session", autouse=True)
def no_internet(request: pytest.FixtureRequest) -> Iterator[None]:
    """Everything outside has a fake. A test that forgets one fails here, and never reaches the real service."""
    if request.config.getoption("--evals-record"):
        yield
        return
    connect, look_up = socket.socket.connect, socket.getaddrinfo

    # region: this-computer
    def check(host: Any) -> None:
        name = host.decode() if isinstance(host, bytes) else host
        if name not in THIS_COMPUTER:
            raise RuntimeError(f"A test tried to reach {name}")

    def connect_here(self: socket.socket, address: Any) -> None:
        if isinstance(address, tuple):
            check(address[0])
        connect(self, address)

    def look_up_here(host: Any, *args: Any, **options: Any) -> Any:
        check(host)
        return look_up(host, *args, **options)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket.socket, "connect", connect_here)
        patch.setattr(socket, "getaddrinfo", look_up_here)
        yield
    # endregion: this-computer


def pytest_asyncio_loop_factories() -> dict[str, Callable[[], asyncio.AbstractEventLoop]]:
    """The tests run on the same event loop as the app."""
    return {"app": new_event_loop}


@pytest.fixture(scope="session")
def server_url() -> Iterator[str]:
    """A Postgres server: TEST_DATABASE_URL when set, otherwise a throwaway container."""
    if url := os.environ.get("TEST_DATABASE_URL"):
        yield url
        return
    from testcontainers.postgres import PostgresContainer

    with PostgresContainer("pgvector/pgvector:pg17", driver="psycopg") as container:
        yield container.get_connection_url()


@contextmanager
def new_database(server_url: str, name: str) -> Iterator[Config]:
    """An empty database, and the settings with which Alembic works on it. Its name starts with jobpilot_test_."""
    name = f"jobpilot_test_{re.sub(r'[^a-z0-9]', '', name)}"
    admin = server_url.replace("+psycopg", "")
    drop = sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(drop)
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "migrations"))
    config.attributes["url"] = f"{server_url.rsplit('/', 1)[0]}/{name}"
    yield config
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(drop)


@pytest.fixture(scope="session")
def database_url(server_url: str, worker_id: str) -> Iterator[str]:
    """One migrated database per test worker."""
    with new_database(server_url, worker_id) as config:
        command.upgrade(config, "head")
        yield config.attributes["url"]


@pytest.fixture(scope="session")
def settings(database_url: str) -> Settings:
    return Settings(env="test", database_url=database_url, test_sign_in_enabled=True, web_origin=ORIGIN)  # type: ignore[arg-type]


@pytest.fixture
# region: rollback
async def connection(database_url: str) -> AsyncIterator[AsyncConnection]:
    """Each test runs inside one outer transaction that is rolled back, so tests cannot affect each other."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        yield connection
        await transaction.rollback()
    await engine.dispose()


# endregion: rollback


@pytest.fixture
def sessionmaker(connection: AsyncConnection) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(connection, expire_on_commit=False, join_transaction_mode="create_savepoint")


@pytest.fixture
async def db(sessionmaker: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    async with sessionmaker() as session:
        yield session


@pytest.fixture(scope="session")
def built_app(settings: Settings) -> FastAPI:
    """Building every route and schema is slow, so each worker does it once."""
    return create_app(settings)


class PatientRunner(AgentRunner):
    """Starts work only in `idle`. All sessions of a test share one connection, which a request still uses."""

    def __init__(self, *args: Any, **options: Any) -> None:
        super().__init__(*args, **options)
        self.asked_for: list[tuple[uuid.UUID, Any]] = []

    def _spawn(self, run_id: uuid.UUID, given: Any) -> None:
        self.asked_for.append((run_id, given))

    async def idle(self) -> None:
        while self.asked_for:
            super()._spawn(*self.asked_for.pop(0))
            await super().idle()


def make_runner(app: FastAPI, settings: Settings) -> AgentRunner:
    """Runs agents with the state of this app. What the graphs remember stays in memory."""
    state = app.state
    services = service_opener(state.sessionmaker, settings, state.embedder)
    memory = InMemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=None))

    async def load() -> Engine:
        return Engine(memory)

    return PatientRunner(RunStore(state.sessionmaker), state.ai, services, load)


@pytest.fixture
def app(built_app: FastAPI, settings: Settings, sessionmaker: async_sessionmaker[AsyncSession]) -> FastAPI:
    """The app with fresh state: this test's database, no sign-in or AI providers and no used-up rate limits."""
    built_app.state.sessionmaker = sessionmaker
    built_app.state.oauth = {}
    built_app.state.limiter = RateLimiter()
    built_app.state.ai = AIProvider(ai_config(), {}, sessionmaker)
    built_app.state.embedder = Embedder(ai_config(), None, sessionmaker)
    built_app.state.runner = make_runner(built_app, settings)
    return built_app


def make_client(app: FastAPI) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url=ORIGIN, headers={"Origin": ORIGIN})


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with make_client(app) as client:
        yield client


SignIn = Callable[..., Awaitable[httpx.AsyncClient]]


@pytest.fixture
async def sign_in(app: FastAPI) -> AsyncIterator[SignIn]:
    """Return a client signed in as a new user."""
    clients: list[httpx.AsyncClient] = []

    async def start(email: str | None = None, **values: str) -> httpx.AsyncClient:
        client = make_client(app)
        clients.append(client)
        person = {"email": email or f"{uuid.uuid4().hex}@example.com", **values}
        response = await client.post("/api/auth/test", json=person)
        assert response.status_code == 200, response.text
        return client

    yield start
    for client in clients:
        await client.aclose()
