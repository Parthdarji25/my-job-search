"""Picks a model by task, then by privacy, then by what is left of its free amount."""

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from datetime import datetime

import structlog
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.cache import Cache, cache_key
from app.ai.config import AIConfig, Choice, Model, Privacy, Task
from app.ai.providers.base import ProviderError, TextProvider, TextReply, TextRequest
from app.ai.quotas import Blocked, Hold, Quotas, tomorrow, utc_now
from app.ai.shapes import json_shape, read_json, shape_size
from app.ai.tokens import count
from app.core.errors import AIAnswerError, AILimitError, AIUnavailableError
from app.core.redact import redact

log = structlog.get_logger()

LONGEST_WAIT = 5.0
SHORTEST_CALL = 3.0
BUSY_WAIT = 0.9
MARGIN = 120
UNFIT_NOTE = "Your last answer did not fit the JSON Schema. Answer again with one JSON object that fits it."


@dataclass(frozen=True)
class Prompt:
    """One question for a task. `version` names the prompt file, so a changed prompt never gets an old answer."""

    task: Task
    version: str
    system: str
    user: str
    privacy: Privacy


@dataclass(frozen=True)
class Call:
    """What is logged about one request to a provider. Never the text."""

    model: str
    status: str
    input_tokens: int
    output_tokens: int
    milliseconds: int


@dataclass(frozen=True)
class Answer[T]:
    value: T
    model: str
    weaker: bool
    cached: bool


class Budget:
    """The most calls and seconds that one run may use, whatever goes wrong on the way.

    `spend` is told before a question is sent, and `record` after the answer.
    """

    def __init__(
        self,
        *,
        calls: int,
        seconds: float,
        spend: Callable[[], Awaitable[None]] | None = None,
        record: Callable[[Call], Awaitable[None]] | None = None,
    ) -> None:
        self.calls, self.spend, self.record = calls, spend, record
        self.ends = time.monotonic() + seconds

    @property
    def seconds(self) -> float:
        return self.ends - time.monotonic()

    @property
    def empty(self) -> bool:
        return self.calls < 1 or self.seconds < SHORTEST_CALL


@dataclass
class _Tries:
    """What happened so far with one question."""

    waits: list[datetime] = field(default_factory=list)
    failures: int = 0
    # Providers that already got their one second chance.
    repeated: set[str] = field(default_factory=set)


class AIProvider:
    """Owns model routing, the privacy rule, free amounts, fallbacks and the cache.

    Agents ask for a task and never name a model. Personal prompts reach only providers that may have them.
    """

    def __init__(
        self,
        config: AIConfig,
        providers: dict[str, TextProvider],
        sessions: async_sessionmaker[AsyncSession],
        *,
        now: Callable[[], datetime] = utc_now,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.config, self.providers, self.now, self.sleep = config, providers, now, sleep
        self.quotas = Quotas(sessions, config)
        self.cache = Cache(sessions, config.cache_days)

    # region: choices
    def choices(self, task: Task, privacy: Privacy) -> list[Choice]:
        """The models for a task that are set up and may see this data, best first."""
        found = []
        for choice in self.config.tasks[task].models:
            model = self.config.models[choice.use]
            if model.provider in self.providers and self.config.may_receive(model, privacy):
                found.append(choice)
        return found

    # endregion: choices

    def ready(self, task: Task) -> bool:
        """Whether any model for this task is set up. It may still be used up for today."""
        return bool(self.choices(task, self.config.tasks[task].privacy))

    async def again_at(self, task: Task) -> datetime | None:
        """When this task can be answered again, or None when a model is free now or none is set up."""
        now = self.now()
        choices = {self.config.models[c.use].name for c in self.choices(task, self.config.tasks[task].privacy)}
        states = [state for state in await self.quotas.report(now) if state.model.name in choices]
        waits = [state.paused_until or (tomorrow(now) if state.used_up else None) for state in states]
        return None if None in waits or not waits else min(wait for wait in waits if wait)

    def room(self, task: Task, system: str, answer: type[BaseModel]) -> int:
        """How many tokens of text fit beside the instructions, whichever model answers in the end."""
        route = self.config.tasks[task]
        thinking = max(self.config.models[choice.use].reasoning_tokens for choice in route.models)
        fixed = count(system) + count(shape_size(json_shape(answer))) + route.answer_tokens + thinking
        return self.config.call_tokens - fixed - MARGIN

    async def ask[T: BaseModel](
        self, prompt: Prompt, answer: type[T], *, user_id: uuid.UUID | None, budget: Budget, fresh: bool = False
    ) -> Answer[T]:
        """Ask the first model that can answer, and check the answer against `answer`.

        Rules: an earlier answer to the same question is used again unless `fresh` is set; a provider is asked once
        more at most, after the wait it names; then the next one is asked; an answer that does not fit gets one
        second try. Raises AIUnavailableError when nobody can answer, AIAnswerError after two unusable answers, and
        AILimitError when the run has no calls or time left.
        """
        route = self.config.tasks[prompt.task]
        privacy = Privacy.PERSONAL if Privacy.PERSONAL in (prompt.privacy, route.privacy) else Privacy.PUBLIC
        shape = json_shape(answer)
        request = TextRequest(
            system=prompt.system,
            # The callers already remove contact details. This is the last check before the text leaves the server.
            user=redact(prompt.user) if privacy is Privacy.PERSONAL else prompt.user,
            shape_name=answer.__name__,
            shape=shape,
            answer_tokens=route.answer_tokens,
            temperature=route.temperature,
        )
        key = cache_key(
            user=user_id if privacy is Privacy.PERSONAL else None,
            task=prompt.task,
            version=prompt.version,
            system=request.system,
            question=request.user,
            shape=shape,
        )
        choices = self.choices(prompt.task, privacy)
        weaker = {self.config.models[choice.use].name for choice in route.models if choice.weaker}
        if not fresh and (kept := await self.cache.get(key, self.now())):
            model_name, earlier = kept
            return Answer(answer.model_validate(earlier), model_name, model_name in weaker, cached=True)
        if not choices:
            raise AIUnavailableError("AI is not set up on this server. You can still do this by hand.")

        tries = _Tries()
        for choice in choices:
            model = self.config.models[choice.use]
            value = await self._ask_model(model, request, answer, budget, tries)
            if value is not None:
                owner = user_id if privacy is Privacy.PERSONAL else None
                await self.cache.put(key, owner, prompt.task, model.name, value.model_dump(mode="json"))
                return Answer(value, model.name, choice.weaker, cached=False)
        raise _unavailable(tries)

    async def _ask_model[T: BaseModel](
        self, model: Model, request: TextRequest, answer: type[T], budget: Budget, tries: _Tries
    ) -> T | None:
        """Ask one model, at most twice. None means: go on with the next model."""
        provider, note = self.providers[model.provider], ""
        for _ in range(2):
            if budget.empty:
                if tries.failures:
                    raise _unavailable(tries)
                raise AILimitError("This took too long, so it was stopped. Nothing was changed. Please try again.")
            asked = replace(request, user=f"{request.user}\n\n{note}") if note else request
            hold = await self._hold(model, asked)
            if isinstance(hold, Blocked):
                tries.waits.append(hold.until)
                return None
            budget.calls -= 1
            if budget.spend:
                await budget.spend()
            started = time.monotonic()
            try:
                async with asyncio.timeout(min(self.config.providers[model.provider].timeout, budget.seconds)):
                    reply = await provider.complete(model, asked)
            except (ProviderError, TimeoutError) as caught:
                error = caught if isinstance(caught, ProviderError) else ProviderError("slow")
                await self.quotas.failed(hold, error, self.now())
                await self._record(budget, model, error.problem, started)
                if error.problem == "unfit":
                    note = UNFIT_NOTE
                    continue
                tries.failures += 1
                wait = error.retry_after if error.retry_after is not None else BUSY_WAIT
                again = error.problem == "busy" or (error.problem == "limit" and error.retry_after is not None)
                if (
                    not again
                    or error.until_tomorrow
                    or model.provider in tries.repeated
                    or wait > min(LONGEST_WAIT, budget.seconds)
                ):
                    return None
                tries.repeated.add(model.provider)
                await self.sleep(wait + 0.1)
                continue
            used = hold.input_tokens if reply.input_tokens is None else reply.input_tokens
            made = count(reply.text) if reply.output_tokens is None else reply.output_tokens
            await self.quotas.settle(hold, used, made)
            value, note = _check(reply, answer)
            await self._record(budget, model, "unfit" if value is None else "answered", started, used, made)
            if value is not None:
                return value
        if note:
            raise AIAnswerError("The AI gave an answer that could not be used. Nothing was changed. Please try again.")
        return None

    async def _hold(self, model: Model, request: TextRequest) -> Hold | Blocked:
        question = count(request.system) + count(request.user) + count(shape_size(request.shape))
        most = request.answer_tokens + model.reasoning_tokens
        if question + most > self.config.call_tokens:
            raise ValueError(f"the question needs {question} tokens, which leaves no room for the answer")
        return await self.quotas.hold(model, question, most, self.now())

    async def _record(
        self, budget: Budget, model: Model, status: str, started: float, used: int = 0, made: int = 0
    ) -> None:
        call = Call(model.name, status, used, made, round(1000 * (time.monotonic() - started)))
        log.info("ai call", model=call.model, status=status, tokens=used + made, ms=call.milliseconds)
        if budget.record:
            await budget.record(call)


def _unavailable(tries: _Tries) -> AIUnavailableError:
    if tries.waits and not tries.failures:
        return AIUnavailableError("The free AI amount is used up for now.", again_at=min(tries.waits))
    return AIUnavailableError("No AI service is answering right now. Try again in a few minutes.")


def _check[T: BaseModel](reply: TextReply, answer: type[T]) -> tuple[T | None, str]:
    """The answer as its type, or what to tell the model for its second try. The note never repeats the answer."""
    try:
        return answer.model_validate_json(read_json(reply.text)), ""
    except ValidationError as error:
        if reply.cut_off:
            return None, "Your last answer was too long and was cut off. Answer again, much shorter."
        places = {
            ".".join(str(part) for part in item["loc"]) or "the whole answer": item["msg"] for item in error.errors()
        }
        problems = "; ".join(f"{place}: {message}" for place, message in list(places.items())[:5])
        return None, f"{UNFIT_NOTE} Problems: {problems}"
