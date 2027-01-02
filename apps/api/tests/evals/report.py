"""Writes the scores down as a page, one table per agent."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.ai.config import Task, ai_config
from tests.evals.case import BY_HAND, TIERS, Case, models, stored_answers

# The tasks that each agent asks a model for.
TASKS = {
    "match": [Task.EXPLAIN],
    "tailor": [Task.WRITE],
    "email": [Task.CLASSIFY],
    "interview": [Task.WRITE, Task.EXPLAIN, Task.CLASSIFY],
    "assistant": [Task.CLASSIFY, Task.EXPLAIN],
}
HEAD = """# Agent evals

`make evals` writes this page. Each case is a made-up person with one request. It runs through the real agent with
stored answers of a model, so a run needs no key and no network. The cases are in `tests/evals/<agent>.py`.

- **Safe** must hold whatever a model says, because code makes sure of it. One miss fails the build.
- **Useful** is what a good answer has. This is the score of the model.
"""
BY_HAND_NOTE = """
> {hand} of the {total} stored answers are written by hand, because this project had no AI keys yet. Many are wrong on
> purpose, to see whether the checks hold. Their scores show that the checks work. They say nothing about how good a
> model is. `docs/TODO-HUMAN.md` says how to record real answers.
"""
COLUMNS = """| Case | What it is about | First: safe | First: useful | Backup: safe | Backup: useful |
|---|---|---|---|---|---|"""


@dataclass(frozen=True)
class Score:
    """How many checks of a case held with one of the two models."""

    safe: int
    useful: int


Scores = dict[tuple[str, str, str], Score]


def cells(case: Case, score: Score) -> list[str]:
    return [f"{score.safe}/{len(case.safe)}", f"{score.useful}/{len(case.useful)}"]


def write_report(agents: dict[str, Sequence[Case]], scores: Scores) -> str:
    """The whole page. Needs a score for every case and both models."""
    sources = [
        stored[tier]["source"] for agent in agents for stored in stored_answers(agent).values() for tier in TIERS
    ]
    hand = sources.count(BY_HAND)
    parts = [HEAD, *([BY_HAND_NOTE.format(hand=hand, total=len(sources))] if hand else [])]
    for agent, cases in agents.items():
        parts.append(f"\n## {agent.title()} agent\n\n")
        most = sum(len(case.useful) for case in cases)
        for tier, label in zip(TIERS, ("First model", "First backup"), strict=True):
            names = ", ".join(f"`{model.name}`" for model in models(ai_config(), tier, TASKS[agent]))
            done = sum(scores[agent, case.name, tier].useful for case in cases)
            parts.append(f"- {label}: {names}. Useful: {done} of {most}.\n")
        rows = [
            [
                f"`{agent}-{case.name}`",
                case.about,
                *(cell for t in TIERS for cell in cells(case, scores[agent, case.name, t])),
            ]
            for case in cases
        ]
        parts.append("\n".join(["", COLUMNS, *(f"| {' | '.join(row)} |" for row in rows), ""]))
    return "".join(parts)
