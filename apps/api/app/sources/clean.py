"""Turns what sources write into safe HTML, plain text and facts that are really stated."""

import html
import re
from datetime import UTC, datetime

import nh3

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


ESCAPED_TAG = re.compile(r"&lt;/(p|div|li|ul|ol|span|strong|h[1-6])&gt;", re.I)


def safe_html(value: str) -> str:
    """Keep simple formatting only. Scripts, styles, images, forms and event handlers are removed."""
    # Some listings reach us escaped once too often, and would show their tags as text.
    if ESCAPED_TAG.search(value):
        value = html.unescape(value)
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
