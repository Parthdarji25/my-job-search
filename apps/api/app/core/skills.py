"""The skills we know, with their other spellings. Sources, matching and the fact check all use this one list."""

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml


@dataclass(frozen=True)
class SkillWords:
    """The spellings of one group from skills.yaml, as one pattern that finds them all in a single pass."""

    lower: bool
    spellings: tuple[tuple[re.Pattern[str], str], ...]
    anywhere: re.Pattern[str]

    def name_of(self, word: str) -> str | None:
        word = word.lower() if self.lower else word
        return next((name for pattern, name in self.spellings if pattern.fullmatch(word)), None)


@lru_cache
def _skill_words() -> tuple[SkillWords, SkillWords]:
    found = yaml.safe_load((Path(__file__).parent / "skills.yaml").read_text(encoding="utf-8"))

    def group(name: str, *, lower: bool) -> SkillWords:
        forms = []
        for skill, others in found[name].items():
            forms += [(form, skill) for form in ([others] if isinstance(others, str) else [re.escape(skill), *others])]
        if lower:
            forms = [(form.lower(), skill) for form, skill in forms]
        # Longer spellings first, so "react native" is not read as "react".
        forms.sort(key=lambda form: len(form[0]), reverse=True)
        anywhere = re.compile(rf"(?:{'|'.join(form for form, _ in forms)})(?![\w+#]|[.-]\w)")
        return SkillWords(lower, tuple((re.compile(form), skill) for form, skill in forms), anywhere)

    return group("any_case", lower=True), group("exact_case", lower=False)


@lru_cache(maxsize=2_000)
def _skill_of(word: str, *, lower: bool) -> str | None:
    return _skill_words()[0 if lower else 1].name_of(word)


def find_skills(text: str, limit: int = 30) -> list[str]:
    """Skills that the text names, in our spelling and in the order of their first mention."""
    found = []
    for words in _skill_words():
        source = text.lower() if words.lower else text
        for match in words.anywhere.finditer(source):
            before = source[match.start() - 1] if match.start() else " "
            # A match inside a longer word, such as "java" in "myjava", is not a mention.
            if not (before.isalnum() or before in "_.+#-") and (name := _skill_of(match[0], lower=words.lower)):
                found.append((match.start(), name))
    return list(dict.fromkeys(name for _, name in sorted(found)))[:limit]


def own_spelling(skill: str) -> str:
    """Our name for a skill that a person typed, or the same text when we do not know it."""
    typed = skill.strip()
    any_case, exact_case = _skill_words()
    same = next((name for _, name in exact_case.spellings if name.casefold() == typed.casefold()), None)
    return same or any_case.name_of(typed) or exact_case.name_of(typed) or typed
