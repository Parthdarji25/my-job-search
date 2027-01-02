"""Makes AI text safe to show: plain words, without links, contact details or markup."""

import re

from app.agents.guardrails.untrusted import CONTROL
from app.core.redact import MARK, has_contact_details

MARKUP = re.compile(r"\*\*|__|`|<[^<>]{1,80}>")
SENTENCE_END = re.compile(r"(?<=[.!?\u0964])\s+")


def tidy(text: str | None, most: int = 400, *, keep_marks: bool = False) -> str:
    """One paragraph of plain words, cut at the end of a sentence when it is too long.

    A job text or an email can try to make a model pass on a link or an address. No answer needs one, so a sentence
    with one is left out. `keep_marks` is for the person's own texts, where "[email]" stands for their own address.
    """
    words = " ".join(MARKUP.sub("", CONTROL.sub("", text or "")).split())
    sentences = [
        sentence
        for sentence in SENTENCE_END.split(words)
        if not has_contact_details(sentence) and (keep_marks or not MARK.search(sentence))
    ]
    plain, kept = " ".join(sentences), ""
    if len(plain) <= most:
        return plain
    for sentence in sentences:
        if len(kept) + len(sentence) > most:
            break
        kept = f"{kept} {sentence}".strip()
    return kept or f"{plain[: most - 1].rsplit(' ', 1)[0]}\u2026"
