"""Makes AI text safe to show: plain words, without links, contact details or markup."""

import re

from app.agents.guardrails.untrusted import CONTROL
from app.core.redact import MARK, NO_SITE, has_contact_details
from app.core.skills import find_skills

MARKUP = re.compile(r"\*\*|__|`|<[^<>]{1,80}>")
# A web address without "https://" and without a path. Other endings are left alone, because "end.It" can be a slip.
SITE = re.compile(
    rf"(?<![\w@./-]){NO_SITE}(?:[\w-]+\.)+(?:(?i:com|net|org|info|biz|io|co|dev|app|ai|xyz|online|site|top|shop|store|"
    r"click|link|live|club|pro|cloud|page|example|test)|de|eu|fr|uk|in|nl|ch|ru|cn|cc|ly|me|tk|ml|cf|gq|ws)(?![\w-])"
)
SENTENCE_END = re.compile(r"(?<=[.!?\u0964])\s+")


def _leads_away(text: str, known: str) -> bool:
    """Whether a text names an address. "Booking.com" may be a company, so a known name stays."""
    sites = [site for site in SITE.findall(text) if site.casefold() not in known.casefold() and not find_skills(site)]
    return bool(sites) or has_contact_details(text)


def tidy(text: str | None, most: int = 400, *, keep_marks: bool = False, known: str = "") -> str:
    """One paragraph of plain words, cut at the end of a sentence when it is too long.

    A job text or an email can try to make a model pass on a link or an address. No answer needs one, so a sentence
    with one is left out. `keep_marks` is for the person's own texts, where "[email]" stands for their own address.
    `known` holds the company and the person's own words, which may name a company such as "Booking.com".
    """
    words = " ".join(MARKUP.sub("", CONTROL.sub("", text or "")).split())
    sentences = [
        sentence
        for sentence in SENTENCE_END.split(words)
        if not _leads_away(sentence, known) and (keep_marks or not MARK.search(sentence))
    ]
    plain, kept = " ".join(sentences), ""
    if len(plain) <= most:
        return plain
    for sentence in sentences:
        if len(kept) + len(sentence) > most:
            break
        kept = f"{kept} {sentence}".strip()
    return kept or f"{plain[: most - 1].rsplit(' ', 1)[0]}\u2026"
