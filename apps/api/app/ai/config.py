"""Reads models.yaml: which model does which work, and every limit."""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Any, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Privacy(StrEnum):
    """What a prompt contains. A profile without contact details is still personal."""

    PUBLIC = "public"
    PERSONAL = "personal"


class Task(StrEnum):
    """The kinds of work agents may ask for. They never name a model."""

    WRITE = "write"
    EXPLAIN = "explain"
    CLASSIFY = "classify"
    EXTRACT_PUBLIC = "extract_public"
    EXTRACT_PASTED = "extract_pasted"


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Provider(Part):
    personal_data: bool
    timeout: float
    neurons_per_day: int | None = None
    neurons_for_embeddings: int = 0


class Limits(Part):
    requests_per_minute: int | None = None
    requests_per_day: int | None = None
    tokens_per_minute: int | None = None
    tokens_per_day: int | None = None


class Price(Part):
    input: int
    output: int


class Model(Part):
    provider: str
    id: str
    limits: Limits = Limits()
    parameters: dict[str, Any] = Field(default_factory=dict)
    neurons_per_million: Price | None = None
    reasoning_tokens: int = 0

    @property
    def name(self) -> str:
        """The name stored with results and vectors."""
        return f"{self.provider}/{self.id.removeprefix('@cf/')}"

    def neurons(self, input_tokens: int, output_tokens: int) -> int:
        """Cloudflare's unit of work, rounded up. Zero for providers that count requests."""
        if self.neurons_per_million is None:
            return 0
        used = input_tokens * self.neurons_per_million.input + output_tokens * self.neurons_per_million.output
        return -(-used // 1_000_000)


class Choice(Part):
    use: str
    weaker: bool = False


class Route(Part):
    privacy: Privacy
    models: list[Choice] = Field(min_length=1)
    answer_tokens: int
    temperature: float

    @model_validator(mode="before")
    @classmethod
    def short_names(cls, data: dict[str, Any]) -> dict[str, Any]:
        """A model that is not weaker may be written as its name alone."""
        models = [{"use": item} if isinstance(item, str) else item for item in data["models"]]
        return {**data, "models": models}


class Embeddings(Part):
    model: str
    dimensions: int
    texts_per_call: int
    characters: int


class Pauses(Part):
    failures: int
    minutes: int


class AIConfig(Part):
    runs_per_user_per_day: int
    call_tokens: int
    cache_days: int
    pauses: Pauses
    providers: dict[str, Provider]
    models: dict[str, Model]
    tasks: dict[Task, Route]
    embeddings: Embeddings

    @model_validator(mode="after")
    def check(self) -> Self:
        """Refuse to start with a route that would send personal data to a provider that may not have it."""
        if missing := set(Task) - set(self.tasks):
            raise ValueError(f"no models for: {', '.join(sorted(missing))}")
        for task, route in self.tasks.items():
            for choice in route.models:
                provider = self.providers[self.models[choice.use].provider]
                if route.privacy is Privacy.PERSONAL and not provider.personal_data:
                    raise ValueError(f"{choice.use} may not get personal data, but {task} uses it")
        if not self.providers[self.models[self.embeddings.model].provider].personal_data:
            raise ValueError("vectors are made from profiles too, so their provider must accept personal data")
        return self

    def may_receive(self, model: Model, privacy: Privacy) -> bool:
        """Whether this model may see data of this class."""
        return privacy is Privacy.PUBLIC or self.providers[model.provider].personal_data

    def with_local(self, text_model: str, vector_model: str) -> Self:
        """The same settings with a model on this computer in front of every other one, for development."""
        local = {
            "local": Model(provider="ollama", id=text_model),
            "local-embeddings": Model(provider="ollama", id=vector_model),
        }
        tasks = {
            task: route.model_copy(update={"models": [Choice(use="local"), *route.models]})
            for task, route in self.tasks.items()
        }
        embeddings = self.embeddings.model_copy(update={"model": "local-embeddings"})
        return self.model_copy(update={"models": self.models | local, "tasks": tasks, "embeddings": embeddings})

    def without_limits(self) -> Self:
        """The same settings for prepared answers. They cost nothing, and a missing one must not pause the rest."""
        free = {"limits": Limits(), "neurons_per_million": None}
        models = {name: model.model_copy(update=free) for name, model in self.models.items()}
        return self.model_copy(update={"models": models, "pauses": Pauses(failures=1_000_000, minutes=0)})


@lru_cache
def ai_config() -> AIConfig:
    """The settings file, checked once."""
    return AIConfig.model_validate(yaml.safe_load((Path(__file__).parent / "models.yaml").read_text(encoding="utf-8")))
