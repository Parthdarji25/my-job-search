"""Removes contact details from text before it leaves the server, and puts them back into the answer."""

import re
from collections.abc import Iterable
from functools import lru_cache

EMAIL = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
# The last character is not punctuation, so "see x.example/a." keeps its full stop.
LINK = re.compile(
    r"(?:(?i:https?://|www\.)|\b(?i:linkedin\.com|github\.com|gitlab\.com|twitter\.com|x\.com)/)\S*[^\s.,;:!?()\[\]{}'\"]"
)
NUMBER = re.compile(r"(?<![\w.,/])\+?\(?\d[\d ().\-\u2010-\u2015]{7,}\d(?![\w/])")
DATE = re.compile(
    r"\b\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}\b|\b\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\b|\b\d{1,2}[-/.](?:19|20)\d{2}\b"
)
YEARS = re.compile(r"(?:\D*\b(?:19|20)\d{2}\b)+\D*")
MARK = re.compile(r"\[(email|link|phone|name)\]")


@lru_cache(maxsize=256)
def _pattern(names: tuple[str, ...]) -> re.Pattern[str]:
    """One pattern for everything that must go, so the details are found in the order of the text.

    One part of a name, such as "Will", counts only with a capital letter, because it can also be a usual word.
    """
    parts = [f"(?P<email>{EMAIL.pattern})", f"(?P<link>{LINK.pattern})", f"(?P<phone>{NUMBER.pattern})"]
    if names:
        forms = [
            f"(?i:{re.escape(name)})" if " " in name else f"{re.escape(name.capitalize())}|{re.escape(name.upper())}"
            for name in names
        ]
        parts.append(rf"(?P<name>(?<!\w)(?:{'|'.join(forms)})(?!\w))")
    return re.compile("|".join(parts))


def _is_phone(text: str) -> bool:
    """A phone number has 9 to 15 digits and is neither a date nor a row of years."""
    return 9 <= sum(c.isdigit() for c in text) <= 15 and not DATE.search(text) and not YEARS.fullmatch(text)


# region: take-out
def take_out(text: str, names: Iterable[str] = ()) -> tuple[str, list[tuple[str, str]]]:
    """Replace contact details by words such as "[email]". Also returns what stood there, in the order of the text."""
    taken: list[tuple[str, str]] = []
    wanted = sorted({" ".join(name.split()) for name in names if len(name.strip()) > 1}, key=len, reverse=True)

    def replace(match: re.Match[str]) -> str:
        kind = match.lastgroup or "name"
        if kind == "phone" and not _is_phone(match.group()):
            return match.group()
        taken.append((kind, match.group()))
        return f"[{kind}]"

    return _pattern(tuple(wanted)).sub(replace, text), taken


# endregion: take-out


def redact(text: str, names: Iterable[str] = ()) -> str:
    """The text without email addresses, links, phone numbers and the given names."""
    return take_out(text, names)[0]


def has_contact_details(text: str) -> bool:
    """Whether `redact` would still find something, apart from names."""
    return bool(take_out(text)[1])


def put_back(text: str, taken: list[tuple[str, str]]) -> str | None:
    """Undo `take_out` in a changed text. None when it names a detail that the first text did not have."""
    left = {kind: [value for other, value in taken if other == kind] for kind in {kind for kind, _ in taken}}
    if any(mark not in left for mark in MARK.findall(text)):
        return None

    def original(match: re.Match[str]) -> str:
        values = left[match.group(1)]
        return values.pop(0) if len(values) > 1 else values[0]

    return MARK.sub(original, text)
