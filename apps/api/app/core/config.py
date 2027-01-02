from functools import lru_cache
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DB = "postgresql+psycopg://jobpilot:local-only@127.0.0.1:55432/jobpilot"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    """All configuration. Values come from the environment; names are listed in .env.example."""

    # A start error goes to the host's log, and by default it quotes the values, keys included.
    model_config = SettingsConfigDict(env_file=None, extra="ignore", populate_by_name=True, hide_input_in_errors=True)

    env: Literal["development", "test", "production"] = "development"
    app_name: str = "JobPilot"
    web_origin: str = "http://localhost:3100"
    database_url: SecretStr = SecretStr(LOCAL_DB)
    database_direct_url: SecretStr | None = None
    db_pool_size: int = Field(default=3, ge=1, le=10)

    session_days: int = Field(default=30, ge=1, le=90)
    test_sign_in_enabled: bool = False
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    github_client_id: str = ""
    github_client_secret: SecretStr = SecretStr("")
    # Number of proxies in front of the API that append to X-Forwarded-For. 0 ignores the header.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    adzuna_app_id: str = ""
    adzuna_app_key: SecretStr = SecretStr("")
    adzuna_country: str = Field(default="in", pattern="^[a-z]{2}$")

    groq_api_key: SecretStr = SecretStr("")
    cloudflare_account_id: str = ""
    cloudflare_api_token: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    # Development only: a model on this computer, or a folder with ready answers for browser tests.
    ollama_url: str = ""
    ollama_model: str = "qwen3:4b"
    ollama_embedding_model: str = "bge-m3"
    ai_fake_answers: str = ""

    sentry_dsn: SecretStr = SecretStr("")
    # The commit that runs. Render sets its own name for it.
    release: str = Field(default="", validation_alias=AliasChoices("RELEASE", "RENDER_GIT_COMMIT"))
    max_active_jobs: int = Field(default=30_000, ge=100)

    # Parts of the match score. They need not add up to 100.
    match_weight_meaning: int = Field(default=50, ge=0, le=100)
    match_weight_skills: int = Field(default=35, ge=1, le=100)
    match_weight_fit: int = Field(default=15, ge=0, le=100)
    # Vectors of unrelated texts are never far apart, so this range of their similarity is spread over 0 to 100.
    match_meaning_low: float = Field(default=0.35, ge=0, lt=1)
    match_meaning_high: float = Field(default=0.75, gt=0, le=1)

    @property
    def adzuna_ready(self) -> bool:
        return bool(self.adzuna_app_id and self.adzuna_app_key.get_secret_value())

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    def cookie_name(self, name: str) -> str:
        """The __Host- prefix stops other subdomains from planting a cookie. Browsers require https for it."""
        return f"__Host-{name}" if self.is_production else name

    @property
    def migration_url(self) -> str:
        return (self.database_direct_url or self.database_url).get_secret_value()

    # region: unsafe
    @model_validator(mode="after")
    def refuse_unsafe_values(self) -> Self:
        if self.is_production:
            if self.test_sign_in_enabled:
                raise ValueError("TEST_SIGN_IN_ENABLED must not be set when ENV=production")
            if not self.web_origin.startswith("https://"):
                raise ValueError("WEB_ORIGIN must use https when ENV=production")
            if self.trusted_proxy_hops < 1:
                raise ValueError("TRUSTED_PROXY_HOPS must be set when ENV=production")
            # endregion: unsafe
            if self.ollama_url or self.ai_fake_answers:
                raise ValueError("OLLAMA_URL and AI_FAKE_ANSWERS are for development only")
        if self.ollama_url and urlsplit(self.ollama_url).hostname not in LOCAL_HOSTS:
            # Personal data may go to a local model only because it stays on this computer.
            raise ValueError("OLLAMA_URL must point to this computer")
        if self.match_meaning_low >= self.match_meaning_high:
            raise ValueError("MATCH_MEANING_LOW must be below MATCH_MEANING_HIGH")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
