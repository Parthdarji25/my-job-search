"""Which model answers, in which order, and what happens when one cannot."""

import itertools
import json
import uuid
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.config import Model, Privacy, Task, ai_config
from app.ai.embeddings import Embedder
from app.ai.providers.base import ProviderError, TextReply, TextRequest
from app.ai.providers.fake import FakeVectors
from app.ai.router import AIProvider, Answer, Budget, Call, Prompt
from app.core.errors import AIAnswerError, AILimitError, AIUnavailableError
from app.jobs.ai_status import table
from app.models import AICache, AIProviderState, AIUsage, User

Sessions = async_sessionmaker[AsyncSession]
NOON = datetime(2027, 1, 5, 12, 0, tzinfo=UTC)
GOOD = TextReply('{"city": "Pune"}', input_tokens=100, output_tokens=20)
LARGE, LARGE_BACKUP, MEDIUM = (
    "groq/openai/gpt-oss-120b",
    "cloudflare/openai/gpt-oss-120b",
    "groq/qwen/qwen3.8-27b",
)


class Place(BaseModel):
    city: str = Field(max_length=20)


class Scripted:
    """A provider that gives the next prepared answer, then good ones, and remembers every question."""

    def __init__(self, *script: TextReply | ProviderError) -> None:
        self.script = list(script)
        self.asked: list[tuple[str, TextRequest]] = []

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        self.asked.append((model.name, request))
        step = self.script.pop(0) if self.script else GOOD
        if isinstance(step, ProviderError):
            raise step
        return step


class Always(Scripted):
    """A provider that fails every time."""

    def __init__(self, error: ProviderError) -> None:
        super().__init__()
        self.error = error

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        self.asked.append((model.name, request))
        raise self.error


class Clock:
    """Time that moves only when the router waits, or when a test says so."""

    def __init__(self) -> None:
        self.time, self.waits = NOON, list[float]()

    def now(self) -> datetime:
        return self.time

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.time += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def make(sessionmaker: Sessions, clock: Clock) -> Callable[..., AIProvider]:
    def build(**providers: Any) -> AIProvider:
        return AIProvider(ai_config(), providers, sessionmaker, now=clock.now, sleep=clock.sleep)

    return build


def prompt(text: str = "Which city?", task: Task = Task.WRITE, privacy: Privacy = Privacy.PERSONAL) -> Prompt:
    return Prompt(task, "test/v1", "Be brief.", text, privacy)


async def ask(ai: AIProvider, question: Prompt | None = None, **options: Any) -> Answer[Place]:
    options = {"user_id": None, "budget": Budget(calls=5, seconds=90), **options}
    return await ai.ask(question or prompt(), Place, **options)


async def test_the_first_choice_answers_when_it_can(make: Callable[..., AIProvider]) -> None:
    groq, cloudflare = Scripted(), Scripted()
    answer = await ask(make(groq=groq, cloudflare=cloudflare))
    assert (answer.value.city, answer.model, answer.weaker, answer.cached) == ("Pune", LARGE, False, False)
    assert len(groq.asked) == 1 and not cloudflare.asked


@pytest.mark.parametrize(
    ("error", "calls", "waits"),
    [
        (ProviderError("busy", status=503), 2, [1.0]),
        (ProviderError("busy", status=503, retry_after=3), 2, [3.1]),
        (ProviderError("limit", status=429, retry_after=2), 2, [2.1]),
        (ProviderError("limit", status=429, retry_after=600), 1, []),
        (ProviderError("limit", status=429), 1, []),
        (ProviderError("slow"), 1, []),
        (ProviderError("refused", status=401), 1, []),
    ],
)
async def test_the_backup_answers_after_a_failure(
    make: Callable[..., AIProvider], clock: Clock, error: ProviderError, calls: int, waits: list[float]
) -> None:
    """A provider gets one more try at most, after the wait it asks for when that is short."""
    groq, cloudflare = Always(error), Scripted()
    answer = await ask(make(groq=groq, cloudflare=cloudflare))
    assert answer.model == LARGE_BACKUP and not answer.weaker
    assert len(groq.asked) == calls
    assert clock.waits == pytest.approx(waits)


async def test_a_weaker_backup_is_marked(make: Callable[..., AIProvider]) -> None:
    groq = Scripted(ProviderError("limit", status=429, retry_after=900))
    answer = await ask(make(groq=groq))
    assert answer.model == MEDIUM and answer.weaker


async def test_a_provider_is_asked_again_once_per_question_even_with_two_models(
    make: Callable[..., AIProvider],
) -> None:
    groq, cloudflare = Always(ProviderError("busy")), Always(ProviderError("refused"))
    with pytest.raises(AIUnavailableError, match="No AI service is answering"):
        await ask(make(groq=groq, cloudflare=cloudflare))
    assert [name for name, _ in groq.asked] == [LARGE, LARGE, MEDIUM], "the second model gets no extra try"
    assert len(cloudflare.asked) == 1


async def test_three_failures_in_a_row_pause_a_provider_for_five_minutes(
    make: Callable[..., AIProvider], clock: Clock, db: AsyncSession
) -> None:
    groq = Scripted(*[ProviderError("slow")] * 3)
    ai = make(groq=groq, cloudflare=Scripted())
    for number in range(3):
        assert (await ask(ai, prompt(f"Question {number}"))).model == LARGE_BACKUP
    assert len(groq.asked) == 3
    await ask(ai, prompt("While paused"))
    assert len(groq.asked) == 3, "a paused provider is not asked"
    clock.time += timedelta(minutes=5, seconds=1)
    assert (await ask(ai, prompt("After the pause"))).model == LARGE
    state = await db.get(AIProviderState, "groq")
    assert state is not None and state.failures_in_row == 0 and state.skip_until is None


async def test_a_good_answer_between_failures_starts_the_row_again(make: Callable[..., AIProvider]) -> None:
    refused = ProviderError("refused")
    groq = Scripted(refused, refused, GOOD, refused, refused, GOOD)
    ai = make(groq=groq, cloudflare=Scripted())
    for number in range(6):
        await ask(ai, prompt(f"Question {number}"))
    assert len(groq.asked) == 6


def subsets(names: Iterable[str]) -> list[tuple[str, ...]]:
    names = list(names)
    return [group for size in range(len(names) + 1) for group in itertools.combinations(names, size)]


@pytest.mark.parametrize("task", list(Task))
@pytest.mark.parametrize("failing", subsets(["groq", "cloudflare"]), ids=lambda group: "+".join(group) or "none")
async def test_personal_data_never_reaches_gemini(
    make: Callable[..., AIProvider], task: Task, failing: tuple[str, ...]
) -> None:
    """Every task, with every combination of failing providers, and for the one public task also with personal text."""
    gemini = Scripted()
    others = {name: Always(ProviderError("busy")) if name in failing else Scripted() for name in ("groq", "cloudflare")}
    ai = make(gemini=gemini, **others)
    try:
        await ask(ai, prompt("My resume", task, Privacy.PERSONAL))
    except AIUnavailableError:
        assert "groq" in failing
    assert gemini.asked == []


async def test_public_job_text_goes_to_gemini_first_then_to_groq(make: Callable[..., AIProvider]) -> None:
    gemini, groq = Scripted(GOOD, ProviderError("slow")), Scripted()
    ai = make(gemini=gemini, groq=groq)
    first = await ask(ai, prompt("A listing", Task.EXTRACT_PUBLIC, Privacy.PUBLIC))
    second = await ask(ai, prompt("Another listing", Task.EXTRACT_PUBLIC, Privacy.PUBLIC))
    assert (first.model, second.model) == ("gemini/gemini-3.5-flash-lite", "groq/openai/gpt-oss-20b")


@pytest.mark.parametrize("task", list(Task))
async def test_every_task_has_a_backup_outside_of_groq(make: Callable[..., AIProvider], task: Task) -> None:
    privacy = ai_config().tasks[task].privacy
    ai = make(groq=Always(ProviderError("refused", status=403)), cloudflare=Scripted(), gemini=Scripted())
    answer = await ask(ai, prompt("A text", task, privacy))
    assert answer.value.city == "Pune" and not answer.model.startswith("groq/")


async def test_contact_details_are_removed_on_the_way_out(make: Callable[..., AIProvider]) -> None:
    groq = Scripted()
    await ask(make(groq=groq), prompt("Reach me at me@example.com or +91 98765 43210"))
    assert groq.asked[0][1].user == "Reach me at [email] or [phone]"


async def test_an_unusable_answer_gets_one_second_try(make: Callable[..., AIProvider]) -> None:
    groq = Scripted(TextReply('{"city": "An extremely long place name"}', 10, 5), GOOD)
    assert (await ask(make(groq=groq))).value.city == "Pune"
    note = groq.asked[1][1].user
    assert "city" in note and "extremely long place name" not in note


@pytest.mark.parametrize("bad", [TextReply("no idea", 1, 1), TextReply("", None, None), TextReply("{", 1, 1, True)])
async def test_two_unusable_answers_end_the_question(
    make: Callable[..., AIProvider], bad: TextReply, db: AsyncSession
) -> None:
    groq, cloudflare = Scripted(bad, bad), Scripted()
    with pytest.raises(AIAnswerError, match="Nothing was changed"):
        await ask(make(groq=groq, cloudflare=cloudflare))
    assert len(groq.asked) == 2 and not cloudflare.asked
    assert await db.scalar(select(AICache.key)) is None


async def test_json_inside_other_text_is_found(make: Callable[..., AIProvider]) -> None:
    groq = Scripted(TextReply('Here you go:\n```json\n{"city": "Pune"}\n```', 10, 5))
    assert (await ask(make(groq=groq))).value.city == "Pune"


async def user(db: AsyncSession) -> uuid.UUID:
    person = User(email=f"{uuid.uuid4().hex}@example.com")
    db.add(person)
    await db.commit()
    return person.id


async def test_the_same_question_is_asked_once_per_person(
    make: Callable[..., AIProvider], db: AsyncSession, clock: Clock
) -> None:
    groq, one, two = Scripted(), await user(db), await user(db)
    ai = make(groq=groq)
    assert not (await ask(ai, user_id=one)).cached
    again = await ask(ai, user_id=one, budget=Budget(calls=0, seconds=0))
    assert again.cached and again.value.city == "Pune" and len(groq.asked) == 1
    assert not (await ask(ai, user_id=two)).cached, "another person never gets this answer"
    assert not (await ask(ai, user_id=one, fresh=True)).cached
    clock.time += timedelta(days=31)
    assert not (await ask(ai, user_id=one)).cached
    assert len(groq.asked) == 4


async def test_counters_survive_a_restart(make: Callable[..., AIProvider], db: AsyncSession, clock: Clock) -> None:
    """Ten requests a minute for one model. A new router reads the same counters from the database."""
    groq = Scripted()
    for number in range(4):
        await ask(make(groq=groq), prompt(f"Question {number}"))
    rows = (await db.scalars(select(AIUsage).where(AIUsage.model == "openai/gpt-oss-120b"))).all()
    assert {(row.period, row.requests, row.tokens) for row in rows} == {("minute", 4, 480), ("day", 4, 480)}


async def test_the_status_command_shows_what_is_left(
    make: Callable[..., AIProvider], sessionmaker: Sessions, clock: Clock
) -> None:
    groq = Scripted(GOOD, ProviderError("limit", status=429, retry_after=7200))
    ai = make(groq=groq)
    await ask(ai, prompt("First"))
    await ask(ai, prompt("Second"))
    shown = table(ai, Embedder(ai_config(), None, sessionmaker), await ai.quotas.report(clock.time), clock.time)
    lines = {line.split()[0]: line for line in shown.splitlines() if line}
    assert "paused until 14:00 UTC" in lines[LARGE] and "98 of 100" in lines[LARGE]
    assert " ready " in lines[MEDIUM] and "99 of 100" in lines[MEDIUM]
    assert all("no key" in line for name, line in lines.items() if name.startswith(("cloudflare/", "gemini/")))
    assert "start again at 00:00 UTC, in 12 hours" in shown
    assert lines["write"].split(maxsplit=1)[1] == f"{LARGE} -> {MEDIUM}"


async def test_a_used_up_minute_moves_the_question_to_the_next_model(
    make: Callable[..., AIProvider], clock: Clock
) -> None:
    groq = Scripted()
    ai = make(groq=groq)
    for number in range(10):
        await ask(ai, prompt(f"Question {number}"))
    assert (await ask(ai, prompt("Eleventh"))).model == MEDIUM
    clock.time += timedelta(minutes=1)
    assert (await ask(ai, prompt("Next minute"))).model == LARGE


async def test_everything_used_up_says_when_it_works_again(
    make: Callable[..., AIProvider], clock: Clock, db: AsyncSession
) -> None:
    groq = Scripted(*[ProviderError("limit", status=429, retry_after=seconds) for seconds in (3600, 7200)])
    ai = make(groq=groq)
    with pytest.raises(AIUnavailableError):
        await ask(ai)
    with pytest.raises(AIUnavailableError) as caught:
        await ask(ai, prompt("Later"))
    assert caught.value.again_at == NOON + timedelta(hours=1)
    assert len(groq.asked) == 2


async def test_cloudflare_used_up_for_today_pauses_all_its_models(
    make: Callable[..., AIProvider], clock: Clock
) -> None:
    cloudflare = Scripted(ProviderError("limit", status=429, until_tomorrow=True))
    ai = make(cloudflare=cloudflare)
    for question in (prompt(), prompt("Sort this", Task.CLASSIFY)):
        with pytest.raises(AIUnavailableError) as caught:
            await ask(ai, question)
    assert len(cloudflare.asked) == 1
    assert caught.value.again_at == datetime(2027, 1, 6, tzinfo=UTC)


async def test_text_cannot_use_up_what_vectors_need(
    make: Callable[..., AIProvider], sessionmaker: Sessions, clock: Clock
) -> None:
    """Text may use 7,000 of the 10,000 Neurons of a day. The other 3,000 are kept for vectors."""
    expensive = TextReply('{"city": "Pune"}', input_tokens=100_000, output_tokens=0)  # 3,182 Neurons
    cloudflare = Scripted(*[expensive] * 9)
    ai = make(cloudflare=cloudflare)
    answered = 0
    with pytest.raises(AIUnavailableError):
        for number in range(9):
            await ask(ai, prompt(f"Question {number}"))
            answered += 1
    assert answered == 3  # the third one starts below the limit, and its real cost is known only afterwards
    embedder = Embedder(ai_config(), FakeVectors(1024), sessionmaker, now=clock.now)
    assert len(await embedder.embed(["A text"])) == 1


async def test_a_run_never_makes_more_calls_than_its_budget(make: Callable[..., AIProvider]) -> None:
    calls: list[Call] = []

    async def record(call: Call) -> None:
        calls.append(call)

    sent: list[int] = []

    async def spend() -> None:
        sent.append(len(groq.asked))

    budget = Budget(calls=2, seconds=90, spend=spend, record=record)
    groq = Scripted()
    ai = make(groq=groq)
    await ask(ai, prompt("One"), budget=budget)
    await ask(ai, prompt("Two"), budget=budget)
    with pytest.raises(AILimitError):
        await ask(ai, prompt("Three"), budget=budget)
    assert len(groq.asked) == 2 and sent == [0, 1], "each one is counted before it is sent"
    assert [(call.model, call.status, call.input_tokens, call.output_tokens) for call in calls] == [
        (LARGE, "answered", 100, 20)
    ] * 2


async def test_without_any_key_the_message_offers_the_way_by_hand(make: Callable[..., AIProvider]) -> None:
    ai = make()
    assert not ai.ready(Task.WRITE)
    with pytest.raises(AIUnavailableError, match="by hand"):
        await ask(ai)


async def test_a_question_that_leaves_no_room_is_a_programming_error(make: Callable[..., AIProvider]) -> None:
    ai = make(groq=Scripted())
    room = ai.room(Task.WRITE, "Be brief.", Place)
    assert 3000 < room < 4000
    with pytest.raises(ValueError, match="no room"):
        await ask(ai, prompt("word " * 6000))


async def test_vectors_wait_when_their_amount_is_used_up(sessionmaker: Sessions, clock: Clock) -> None:
    fake = FakeVectors(1024)
    embedder = Embedder(ai_config(), fake, sessionmaker, now=clock.now)
    similar, other = "python backend engineer", "gardener for a hotel"
    first, second, third = await embedder.embed([f"{similar} with fastapi", similar, other])

    def closeness(a: list[float], b: list[float]) -> float:
        return sum(x * y for x, y in zip(a, b, strict=True))

    assert closeness(first, second) > 0.7 > 0.2 > closeness(second, third)
    assert embedder.name == "cloudflare/baai/bge-m3"
    await embedder.quotas.hold(embedder.model, 2_790_000, 0, clock.now())
    with pytest.raises(AIUnavailableError) as caught:
        await embedder.embed(["word " * 400] * 20)
    assert caught.value.again_at == datetime(2027, 1, 6, tzinfo=UTC)


async def test_vectors_of_the_wrong_size_are_never_stored(sessionmaker: Sessions, clock: Clock) -> None:
    embedder = Embedder(ai_config(), FakeVectors(8), sessionmaker, now=clock.now)
    with pytest.raises(AIUnavailableError):
        await embedder.embed(["A text"])


def test_the_stored_answer_is_plain_data() -> None:
    assert json.loads(Place(city="Pune").model_dump_json()) == {"city": "Pune"}
