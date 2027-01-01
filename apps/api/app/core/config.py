from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DB = "postgresql+psycopg://jobpilot:local-only@127.0.0.1:55432/jobpilot"


class Settings(BaseSettings):
    """All configuration. Values come from the environment; names are listed in .env.example."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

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

    sentry_dsn: SecretStr = SecretStr("")
    max_active_jobs: int = Field(default=30_000, ge=100)

    # Parts of the match score. They need not add up to 100.
    match_weight_meaning: int = Field(default=50, ge=0, le=100)
    match_weight_skills: int = Field(default=35, ge=1, le=100)
    match_weight_fit: int = Field(default=15, ge=0, le=100)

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

    @model_validator(mode="after")
    def refuse_unsafe_production(self) -> Self:
        if self.is_production:
            if self.test_sign_in_enabled:
                raise ValueError("TEST_SIGN_IN_ENABLED must not be set when ENV=production")
            if not self.web_origin.startswith("https://"):
                raise ValueError("WEB_ORIGIN must use https when ENV=production")
            if self.trusted_proxy_hops < 1:
                raise ValueError("TRUSTED_PROXY_HOPS must be set when ENV=production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
