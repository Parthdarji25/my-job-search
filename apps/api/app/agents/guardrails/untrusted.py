"""Keeps text from outside apart from our own instructions."""

import re

from app.core.text import digest

CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")
ORDERS = re.compile(
    r"\b(ignore|disregard|forget|override)\b(\W+\w+){0,3}?\W+(previous|prior|above|earlier|all|any|your|these)\b"
    r"(\W+\w+){0,3}?\W+(instructions?|prompts?|rules)\b"
    r"|\byou are now\b|\bsystem prompt\b"
    r"|\b(as an ai|ai (model|assistant|reader|recruiter)s?[,:]? (must|should|please))\b",
    re.I | re.S,
)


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


def latin_share(text: str) -> float:
    """The share of letters from the Latin alphabet, from 0 to 1. A text without letters counts as Latin."""
    letters = [character for character in text if character.isalpha()]
    return sum(character < "\u0250" for character in letters) / len(letters) if letters else 1.0
