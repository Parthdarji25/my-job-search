from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def production(**values: object) -> Settings:
    return Settings(
        **{"env": "production", "web_origin": "https://jobpilot.example", "trusted_proxy_hops": 1, **values}
    )  # type: ignore[arg-type]


def test_production_refuses_the_test_sign_in() -> None:
    with pytest.raises(ValidationError, match="TEST_SIGN_IN_ENABLED"):
        production(test_sign_in_enabled=True)


def test_production_needs_https() -> None:
    with pytest.raises(ValidationError, match="WEB_ORIGIN"):
        production(web_origin="http://jobpilot.example")


def test_production_needs_the_proxy_count() -> None:
    with pytest.raises(ValidationError, match="TRUSTED_PROXY_HOPS"):
        production(trusted_proxy_hops=0)


def test_the_container_image_defaults_to_production() -> None:
    dockerfile = Path(__file__).resolve().parents[2] / "Dockerfile"
    assert " ENV=production " in dockerfile.read_text(encoding="utf-8")


def test_secrets_are_hidden_when_printed() -> None:
    settings = production(google_client_secret="very-private")
    assert "very-private" not in repr(settings)


def test_a_start_error_names_the_setting_and_no_value() -> None:
    with pytest.raises(ValidationError) as caught:
        production(web_origin="http://jobpilot.example", sentry_dsn="https://very-private@sentry.example/1")
    assert "WEB_ORIGIN" in str(caught.value) and "very-private" not in str(caught.value)


def test_migrations_prefer_the_direct_url() -> None:
    settings = production(database_url="postgresql://pooled", database_direct_url="postgresql://direct")
    assert settings.migration_url == "postgresql://direct"


def test_the_example_file_lists_every_setting_without_values() -> None:
    lines = (Path(__file__).resolve().parents[4] / ".env.example").read_text(encoding="utf-8").splitlines()
    names = [line for line in lines if line and not line.startswith("#")]
    assert all(name.endswith("=") for name in names)
    assert {name.upper() for name in Settings.model_fields} <= {name.removesuffix("=") for name in names}


@pytest.mark.parametrize("name", ["ollama_url", "ai_fake_answers"])
def test_production_refuses_the_development_ai(name: str) -> None:
    with pytest.raises(ValidationError, match="development only"):
        production(**{name: "http://localhost:11434"})


@pytest.mark.parametrize("url", ["http://models.example.com", "https://10.0.0.5:11434", "localhost:11434"])
def test_a_local_model_must_run_on_this_computer(url: str) -> None:
    """Personal data may go to it only because it never leaves the machine."""
    with pytest.raises(ValidationError, match="this computer"):
        Settings(ollama_url=url)
