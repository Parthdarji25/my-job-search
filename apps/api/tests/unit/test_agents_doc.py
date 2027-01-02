"""docs/agents.md names what the code has: steps, tools, prompts and eval scores."""

import inspect
import re
from pathlib import Path

import pytest

from app.agents.engine import GRAPHS
from app.agents.graphs import email, interview, match, supervisor, tailor

ROOT = Path(__file__).resolve().parents[4]
PAGE = (ROOT / "docs/agents.md").read_text(encoding="utf-8")
REPORT = (ROOT / "apps/api/tests/evals/report.md").read_text(encoding="utf-8")
MODULES = {"match": match, "tailor": tailor, "email": email, "interview": interview, "assistant": supervisor}


def section(text: str, title: str) -> str:
    return text.split(f"\n## {title}\n", 1)[1].split("\n## ", 1)[0]


@pytest.mark.parametrize("agent", GRAPHS)
def test_the_page_of_an_agent_names_its_parts(agent: str) -> None:
    page, source = section(PAGE, f"{agent.title()} agent"), inspect.getsource(MODULES[agent])
    tools = {
        name.strip()
        for names in re.findall(r"^from app\.agents\.tools\.\w+ import (.+)$", source, re.M)
        for name in names.split(",")
        if name.strip().islower() and name.strip() not in {"ask_person", "hide_details"}
    }
    prompts = set(re.findall(r'"(\w+/v\d+)"', source))
    for name in {*GRAPHS[agent]().nodes, *tools, *prompts}:
        assert f"`{name}`" in page, name
    assert "```mermaid" in page


@pytest.mark.parametrize("agent", GRAPHS)
def test_the_scores_are_those_of_the_report(agent: str) -> None:
    first, backup = re.findall(r"Useful: (\d+ of \d+)", section(REPORT, f"{agent.title()} agent"))
    assert f"First model {first}, first backup {backup}" in section(PAGE, f"{agent.title()} agent")
