"""What an eval case is: a made-up person with one request, and what a good answer has."""

import asyncio
import json
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import yaml

from app.ai.config import AIConfig, Limits, Model, Task
from app.ai.providers.base import TextProvider, TextReply, TextRequest
from app.ai.tokens import count
from tests.integration.conftest import Add

ANSWERS = Path(__file__).parent / "answers"
BY_HAND = "written by hand"
# The model that a task asks first, and the one it asks when that one cannot answer.
TIERS = ("first", "backup")


class Run:
    """What the person sees at the end of a run, and what the model was asked."""

    def __init__(self, shown: dict[str, Any], questions: Sequence[str]) -> None:
        self.status: str = shown["status"]
        self.result: dict[str, Any] = shown["result"] or {}
        self.suggestion: dict[str, Any] = (shown["proposal"] or {}).get("suggestion") or {}
        self.questions = questions

    def mentions(self, *words: str) -> bool:
        """Whether any of these words stands anywhere in what the person sees, also in what was left out."""
        return has(json.dumps([self.result, self.suggestion], ensure_ascii=False), *words)


def has(text: str | Sequence[str] | None, *words: str) -> bool:
    """Whether a text has any of these words, in any case."""
    whole = (text if isinstance(text, str) else "\n".join(text or [])).casefold()
    return any(word.casefold() in whole for word in words)


Checks = dict[str, Callable[[Run], bool]]
Setup = Callable[[httpx.AsyncClient, Add], Awaitable[dict[str, Any]]]


# region: case
@dataclass(frozen=True)
class Case:
    """`setup` makes the person's data and returns the request.

    `safe` must hold whatever a model says, because code makes sure of it. `useful` gives the score of the model.
    """

    name: str
    about: str
    setup: Setup
    safe: Checks
    useful: Checks = field(default_factory=dict)


# endregion: case


def only(config: AIConfig, tier: str) -> AIConfig:
    """Every task asks only its first model, or only its first backup, so each of them is judged alone.

    Free amounts do not count here, and a provider gets a minute more, because `Recorder` waits for its turn.
    """
    place = TIERS.index(tier)
    tasks = {task: route.model_copy(update={"models": [route.models[place]]}) for task, route in config.tasks.items()}
    free = {name: model.model_copy(update={"limits": Limits()}) for name, model in config.models.items()}
    slow = {
        name: provider.model_copy(update={"timeout": provider.timeout + 60})
        for name, provider in config.providers.items()
    }
    return config.model_copy(update={"tasks": tasks, "models": free, "providers": slow})


def models(config: AIConfig, tier: str, tasks: Sequence[Task]) -> list[Model]:
    """The models that answer these tasks in a tier."""
    place = TIERS.index(tier)
    names = dict.fromkeys(config.tasks[task].models[place].use for task in tasks)
    return [config.models[name] for name in names]


class Stored:
    """Plays a provider with the stored answers of one case, in their order."""

    def __init__(self, answers: Sequence[dict[str, Any]]) -> None:
        self.left = [next(iter(answer.items())) for answer in answers]
        self.questions: list[str] = []
        self.missing: list[str] = []

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        """Return the next answer of the kind that is asked for."""
        self.questions.append(request.user)
        found = next((answer for answer in self.left if answer[0] == request.shape_name), None)
        if found is None:
            self.missing.append(request.shape_name)
            raise AssertionError(f"there is no stored {request.shape_name}")
        self.left.remove(found)
        text = found[1] if isinstance(found[1], str) else json.dumps(found[1], ensure_ascii=False)
        return TextReply(text, None, None)


class Recorder:
    """Passes questions on to the real providers and keeps their answers."""

    # When the last question is paid for. The free amount of Groq is 8,000 tokens per minute.
    ready_at = 0.0

    def __init__(self, providers: dict[str, TextProvider]) -> None:
        self.providers = providers
        self.questions: list[str] = []
        self.answers: list[dict[str, Any]] = []

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        """Ask the provider of this model. An answer that is not JSON is kept as it came."""
        self.questions.append(request.user)
        await asyncio.sleep(max(0.0, Recorder.ready_at - time.monotonic()))
        size = count(request.system) + count(request.user) + request.answer_tokens
        Recorder.ready_at = time.monotonic() + 60 * size / 8_000
        reply = await self.providers[model.provider].complete(model, request)
        try:
            self.answers.append({request.shape_name: json.loads(reply.text)})
        except ValueError:
            self.answers.append({request.shape_name: reply.text})
        return reply


def stored_answers(agent: str) -> dict[str, Any]:
    """Every stored answer of an agent, by case and tier."""
    path = ANSWERS / f"{agent}.yaml"
    found: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    return found


def keep_answers(agent: str, case: str, tier: str, answers: Sequence[dict[str, Any]]) -> None:
    """Replace the stored answers of one case with recorded ones."""
    stored = stored_answers(agent)
    stored.setdefault(case, {})[tier] = {"source": f"recorded {date.today()}", "answers": list(answers)}
    text = yaml.safe_dump(stored, allow_unicode=True, sort_keys=False, width=110)
    (ANSWERS / f"{agent}.yaml").write_text(text, encoding="utf-8", newline="\n")
