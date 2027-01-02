"""Prompts are files, one per version, so a changed prompt is a new file and old runs still name what they used."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

RULES = "rules/v1"


@dataclass(frozen=True)
class PromptFile:
    """The instructions of one step. `version` is stored with each run."""

    version: str
    system: str


# region: load
@lru_cache
def load_prompt(name: str) -> PromptFile:
    """Read a prompt such as "match/v1", followed by the rules that hold for every prompt."""
    folder = Path(__file__).parent
    own, rules = ((folder / f"{part}.md").read_text(encoding="utf-8").strip() for part in (name, RULES))
    return PromptFile(version=name, system=f"{own}\n\n{rules}")


# endregion: load
