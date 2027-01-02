"""Makes AI text safe to show: plain words, without links, contact details or markup."""

import re

from app.agents.guardrails.untrusted import CONTROL
from app.core.redact import redact

MARKUP = re.compile(r"\*\*|__|`|<[^<>]{1,80}>")
SENTENCE_END = re.compile(r"(?<=[.!?\u0964])\s+")


def tidy(text: str | None, most: int = 400) -> str:
    """One paragraph of plain words, cut at the end of a sentence when it is too long.

    A job text or an email can try to make a model pass on a link. No answer needs one, so none gets through.
    """
    plain = " ".join(redact(MARKUP.sub("", CONTROL.sub("", text or ""))).split())
    if len(plain) <= most:
        return plain
    kept = ""
    for sentence in SENTENCE_END.split(plain):
        if len(kept) + len(sentence) > most:
            break
        kept = f"{kept} {sentence}".strip()
    return kept or f"{plain[: most - 1].rsplit(' ', 1)[0]}\u2026"
