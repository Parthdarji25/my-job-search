"""Keeps text from outside apart from our own instructions."""

import re

from app.core.text import digest

CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")
ORDERS = re.compile(
    r"\b(ignore|disregard|forget|override)\b(\W+\w+){0,3}?\W+(previous|prior|above|earlier|all|any|your|these)\b"
    r"(\W+\w+){0,3}?\W+(instructions?|prompts?|rules)\b"
    r"|\byou are now\b|\bsystem prompt\b"
    r"|\b(as an ai|ai (model|assistant|reader|recruiter)s?[,:]? (must|should|please))\b"
    # A company writes "your application". Only an order to this app says "mark this application as".
    r"|(?<!\bwe )(?<!\bto )(?<!\bwill )\b(mark|record|log|set)\s+(this|every|each|all)\s+(\w+\s+)?applications?\s+"
    r"(as|to)\b",
    re.I | re.S,
)

LATIN_ENOUGH = 0.6
HIDDEN_ORDER = "The job text contains a message to AI tools. It was ignored. Read the listing yourself."


# region: block
def block(label: str, text: str) -> str:
    """Put foreign text between two tags that it cannot close itself.

    The tag holds a hash of the text. A writer would have to know the hash of a text before writing it, so no text can
    contain its own closing tag and go on as if it were our instructions.
    """
    clean = CONTROL.sub("", text).strip()
    tag = f"{label}-{digest(clean)[:16]}"
    return f"<{tag}>\n{clean}\n</{tag}>"


# endregion: block


def gives_orders(text: str) -> bool:
    """Whether a text seems to speak to an AI. Only used to tell the person; the tags protect either way."""
    return bool(ORDERS.search(text))


def order_notice(job_text: str) -> list[str]:
    """What to tell the person about a job text that speaks to AI tools."""
    return [HIDDEN_ORDER] if gives_orders(job_text) else []


def mostly_latin(text: str) -> bool:
    """Whether code can check a text: it compares names, skills and keywords by their Latin letters."""
    letters = [character for character in text if character.isalpha()]
    return sum(character < "\u0250" for character in letters) >= LATIN_ENOUGH * len(letters)
