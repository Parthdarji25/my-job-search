"""Turns what sources write into safe HTML, plain text and facts that are really stated."""

import html
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

import nh3
import yaml

MAX_HTML = 60_000
TAGS = {"p", "br", "ul", "ol", "li", "strong", "b", "em", "i", "h3", "h4", "a", "blockquote", "code", "pre"}
BLOCK_END = re.compile(r"</(p|div|li|ul|ol|h[1-6]|blockquote|pre|tr)>|<br\s*/?>", re.I)
EMPTY = re.compile(r"<(p|li|h3|h4|strong|b|em|i|ul|ol)>(\s|&nbsp;|\xa0|<br>)*</\1>")

LEVELS = (
    ("intern", r"intern|interns|internship|trainee|apprentice|working student|werkstudent\w*|praktikum\w*"),
    ("director", r"director|vp|vice president|head of|chief"),
    (
        "manager",
        r"(engineering|development|delivery|data|design|qa|support|operations|platform|security) manager|manager of",
    ),
    ("lead", r"lead|staff|principal|architect"),
    ("senior", r"senior|sr"),
    ("junior", r"junior|jr|graduate|entry level|fresher"),
)
# The first words that fit decide, so "Full-time internship" is an internship.
JOB_TYPES = (
    ("Internship", r"intern(ship)?s?|trainee|apprentice(ship)?|working student|werkstudent\w*"),
    ("Part-time", r"part time"),
    ("Contract", r"contract(or|ual)?|freelance|fixed term|temporary|temp"),
    ("Full-time", r"full time|fulltime|permanent"),
)


def safe_html(value: str) -> str:
    """Keep simple formatting only. Scripts, styles, images, forms and event handlers are removed."""
    value = re.sub(r"<(/?)h[12]\b", r"<\1h3", value, flags=re.I)
    value = re.sub(r"<(/?)h[56]\b", r"<\1h4", value, flags=re.I)
    value = re.sub(r"<(/?)div\b", r"<\1p", value, flags=re.I)
    # region: safe-html
    cleaned = nh3.clean(
        value,
        tags=TAGS,
        clean_content_tags={"script", "style", "iframe", "noscript", "template", "svg"},
        attributes={"a": {"href"}},
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer nofollow",
    )
    # endregion: safe-html
    previous = None
    while previous != cleaned:
        previous, cleaned = cleaned, EMPTY.sub("", cleaned)
    if len(cleaned) > MAX_HTML:
        cleaned = nh3.clean(cleaned[:MAX_HTML], tags=TAGS, attributes={"a": {"href"}})
    return cleaned.strip()


def plain_text(value: str) -> str:
    text = html.unescape(nh3.clean(BLOCK_END.sub("\n", value), tags=set()))
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def seniority(title: str) -> str | None:
    """Only a level that the title names."""
    words = " ".join(re.sub(r"[^a-z]+", " ", title.lower()).split())
    return next((level for level, pattern in LEVELS if re.search(rf"\b({pattern})\b", words)), None)


def says_remote(location: str | None) -> bool | None:
    """True when the location says so. Anything else stays unknown."""
    return True if location and "remote" in location.lower() else None


def job_type(value: str | None) -> str | None:
    """One of four usual names, or the source's own words when none fits."""
    if not value or not value.strip():
        return None
    words = " ".join(re.sub(r"(?<=[a-z])(?=[A-Z])|[^A-Za-z]+", " ", value).lower().split())
    known = next((name for name, pattern in JOB_TYPES if re.search(rf"\b({pattern})\b", words)), None)
    return known or value.strip()[:40]


def moment(value: object) -> datetime | None:
    """A time from ISO text or a Unix number in seconds or milliseconds. Text without a timezone counts as UTC."""
    if isinstance(value, int | float) and value > 0:
        return datetime.fromtimestamp(value / 1000 if value > 10**11 else value, UTC)
    if isinstance(value, str) and value:
        try:
            found = datetime.fromisoformat(value)
        except ValueError:
            return None
        return found.astimezone(UTC) if found.tzinfo else found.replace(tzinfo=UTC)
    return None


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
