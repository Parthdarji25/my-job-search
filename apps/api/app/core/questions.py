"""Turns pasted interview questions into a clean list."""

import re

MAX_QUESTIONS = 200
MAX_LENGTH = 2000
# "1.", "2)", "(3)", "Q4:", "Question 5 -", bullets and check boxes at the start of a line.
BULLET = r"(?:[-*•‣◦▪–—]|\[[ xX]?\])\s+"
NUMBER = r"(?:q(?:uestion)?\s*)?\(?\d{1,3}\s*[.):]\s+"
LABEL = r"q(?:uestion)?\s*\d{0,3}\s*[.):-]\s+"
MARKER = re.compile(rf"^\s*(?:{BULLET}|{NUMBER}|{LABEL})+", re.I)


def split_questions(text: str) -> list[str]:
    """One question per line, without numbering, bullets, blank lines or exact repeats."""
    found: dict[str, str] = {}
    for line in text.splitlines():
        question = " ".join(MARKER.sub("", line).split())[:MAX_LENGTH]
        if re.search(r"\w", question):
            found.setdefault(question.casefold(), question)
    return list(found.values())[:MAX_QUESTIONS]
