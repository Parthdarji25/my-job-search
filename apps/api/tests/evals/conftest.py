"""Gives the evals their models: stored answers, or the real ones with `--evals-record`."""

import os
from collections.abc import AsyncIterator, Callable

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.config import ai_config
from app.ai.router import AIProvider
from app.ai.setup import make_ai
from app.core.config import Settings
from tests.conftest import make_runner
from tests.evals.case import Recorder, Stored, models, only, stored_answers
from tests.evals.report import TASKS
from tests.integration.conftest import add, run_agent, use_ai  # noqa: F401 - fixtures that the evals use too

Play = Callable[[str, str, str], Stored | Recorder]


@pytest.fixture
async def play(
    request: pytest.FixtureRequest, app: FastAPI, settings: Settings, sessionmaker: async_sessionmaker[AsyncSession]
) -> AsyncIterator[Play]:
    """`play(agent, case, tier)` lets the app ask one model per task, and returns what stands in for the provider."""
    async with httpx.AsyncClient() as http:

        def start(agent: str, case: str, tier: str) -> Stored | Recorder:
            speaker: Stored | Recorder
            if request.config.getoption("--evals-record"):
                keys = Settings(
                    env="test",
                    groq_api_key=SecretStr(os.environ.get("GROQ_API_KEY", "")),
                    cloudflare_account_id=os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""),
                    cloudflare_api_token=SecretStr(os.environ.get("CLOUDFLARE_API_TOKEN", "")),
                )
                real = make_ai(keys, http, sessionmaker)[0].providers
                if missing := {model.provider for model in models(ai_config(), tier, TASKS[agent])} - set(real):
                    pytest.skip(f"recording needs the key of {', '.join(sorted(missing))}")
                speaker = Recorder(real)
            else:
                speaker = Stored(stored_answers(agent)[case][tier]["answers"])
            providers = dict.fromkeys(("groq", "cloudflare"), speaker)
            app.state.ai = AIProvider(only(ai_config(), tier), dict(providers), sessionmaker)
            app.state.runner = make_runner(app, settings)
            return speaker

        yield start
