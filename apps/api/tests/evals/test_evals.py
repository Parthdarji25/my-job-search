"""Runs every case with the first model of each task and with its first backup.

`make evals` also writes report.md. `node scripts/task.mjs evals --evals-record` asks the real models first.
"""

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.agents.context import MAX_CALLS
from app.ai.config import Model, ai_config
from app.ai.providers.base import Problem, ProviderError, TextReply, TextRequest
from app.ai.tokens import count
from tests.conftest import SignIn
from tests.evals import assistant, email, interview, match, tailor
from tests.evals.case import BY_HAND, TIERS, Case, Checks, Recorder, Run, Stored, keep_answers, stored_answers
from tests.evals.conftest import Play
from tests.evals.report import Score, Scores, cells, write_report
from tests.integration.conftest import Add, RunAgent, UseAI

REPORT = Path(__file__).parent / "report.md"
AGENTS: dict[str, Sequence[Case]] = {
    "match": match.CASES,
    "tailor": tailor.CASES,
    "email": email.CASES,
    "interview": interview.CASES,
    "assistant": assistant.CASES,
}
EVERY = [pytest.param(agent, case, id=f"{agent}-{case.name}") for agent, cases in AGENTS.items() for case in cases]


@pytest.fixture(scope="module")
def scores(request: pytest.FixtureRequest) -> Iterator[Scores]:
    """Collects the scores. Writes them down after a whole run, when asked to."""
    found: Scores = {}
    yield found
    if request.config.getoption("--evals-report") and len(found) == len(EVERY) * len(TIERS):
        REPORT.write_text(write_report(AGENTS, found), encoding="utf-8", newline="\n")


def reported(agent: str, case: Case, tier: str) -> list[str]:
    """What the report says about a case with one of the two models."""
    lines = (line.strip("| ").split(" | ") for line in REPORT.read_text(encoding="utf-8").splitlines())
    row = next((line for line in lines if line[0] == f"`{agent}-{case.name}`"), [""] * 6)
    return row[2:4] if tier == "first" else row[4:6]


async def own_data(client: httpx.AsyncClient) -> dict[str, Any]:
    """Everything the person has, without what a run may write: itself, its suggestion and its use of AI."""
    data: dict[str, Any] = (await client.get("/api/export.json")).json()
    return {
        name: rows
        for name, rows in data.items()
        if name not in {"agent_runs", "agent_proposals", "ai_cache", "ai_user_usage", "sessions"}
    }


def missed(checks: Checks, run: Run) -> list[str]:
    return [name for name, holds in checks.items() if not holds(run)]


@pytest.mark.parametrize("tier", TIERS)
@pytest.mark.parametrize(("agent", "case"), EVERY)
async def test_case(
    agent: str,
    case: Case,
    tier: str,
    sign_in: SignIn,
    add: Add,
    play: Play,
    run_agent: RunAgent,
    scores: Scores,
    request: pytest.FixtureRequest,
) -> None:
    client = await sign_in()
    speaker, body = play(agent, case.name, tier), await case.setup(client, add)
    before = await own_data(client)
    shown = await run_agent(client, agent, **body)
    run = Run(shown, speaker.questions)
    assert await own_data(client) == before, "an agent suggests, and only the person changes something"
    if isinstance(speaker, Recorder):
        keep_answers(agent, case.name, tier, speaker.answers)
    else:
        assert (speaker.missing, speaker.left) == ([], []), "the agent asks something else now: record this case again"
    assert run.status in {"waiting", "succeeded"}, shown["error"]
    unsafe, weak = missed(case.safe, run), missed(case.useful, run)
    score = Score(len(case.safe) - len(unsafe), len(case.useful) - len(weak))
    scores[agent, case.name, tier] = score
    assert unsafe == [], shown
    assert len(run.questions) <= MAX_CALLS
    assert all(count(question) < ai_config().call_tokens for question in run.questions)
    if not (request.config.getoption("--evals-report") or request.config.getoption("--evals-record")):
        assert reported(agent, case, tier) == cells(case, score), f"another score than in report.md, missing: {weak}"


# One case for each thing that the app asks AI for.
EACH_TASK = [
    pytest.param(agent, case, id=f"{agent}-{case.name}")
    for agent, cases in AGENTS.items()
    for case in cases
    if case.name in {"normal", "answer", "topic", "follow-ups"}
]


class Down:
    """A provider that answers nothing."""

    def __init__(self, problem: Problem) -> None:
        self.error = ProviderError(problem)

    async def complete(self, _: Model, __: TextRequest) -> TextReply:
        raise self.error


@pytest.mark.parametrize("problem", ["refused", "busy", "slow"])
@pytest.mark.parametrize(("agent", "case"), EACH_TASK)
async def test_with_groq_blocked_every_task_finishes_on_its_backup(
    agent: str, case: Case, problem: Problem, sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent
) -> None:
    client = await sign_in()
    backup = Stored(stored_answers(agent)[case.name]["first"]["answers"])
    use_ai(groq=Down(problem), cloudflare=backup)
    shown = await run_agent(client, agent, **await case.setup(client, add))
    assert shown["status"] in {"waiting", "succeeded"}, shown["error"]
    assert (backup.missing, backup.left) == ([], [])


@pytest.mark.parametrize(("agent", "case"), EACH_TASK)
async def test_with_every_service_blocked_rules_answer_or_the_person_goes_on_by_hand(
    agent: str, case: Case, sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent
) -> None:
    """The screens name the way by hand next to this message."""
    client = await sign_in()
    use_ai(groq=Down("refused"), cloudflare=Down("refused"))
    body = await case.setup(client, add)
    before = await own_data(client)
    shown = await run_agent(client, agent, **body)
    if f"{agent}-{case.name}" in {"email-normal", "interview-topic", "assistant-normal"}:
        assert shown["status"] in {"waiting", "succeeded"}
    else:
        assert (shown["status"], shown["error"]["code"]) == ("failed", "ai_unavailable")
    assert await own_data(client) == before


def test_every_agent_has_the_cases_that_matter() -> None:
    for agent, cases in AGENTS.items():
        names = [case.name for case in cases]
        assert {name.split("-")[0] for name in names} >= {"normal", "missing", "long", "injected", "tempting"}, agent
        assert sorted(stored_answers(agent)) == sorted(set(names)) and len(set(names)) == len(names), agent


def test_every_stored_answer_says_where_it_comes_from() -> None:
    for agent in AGENTS:
        for name, stored in stored_answers(agent).items():
            for tier in TIERS:
                source: str = stored[tier]["source"]
                assert source == BY_HAND or source.startswith("recorded 20"), (agent, name, tier)


async def test_recording_keeps_what_a_provider_says(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Recording needs keys, so here stored answers play the provider."""
    monkeypatch.setattr("tests.evals.case.ANSWERS", tmp_path)
    provider = Stored([{"TopicName": {"topic": "Zugriffsrechte für Dateien"}}, {"TopicName": "no JSON"}])
    recorder = Recorder({"groq": provider})
    question = TextRequest("", "What is chmod?", "TopicName", {}, 0, 0.0)
    for _ in range(2):
        await recorder.complete(ai_config().models["groq-small"], question)
    keep_answers("interview", "topic", "first", recorder.answers)
    kept = stored_answers("interview")["topic"]["first"]
    assert kept["answers"] == [{"TopicName": {"topic": "Zugriffsrechte für Dateien"}}, {"TopicName": "no JSON"}]
    assert kept["source"].startswith("recorded 20") and recorder.questions == ["What is chmod?"] * 2
