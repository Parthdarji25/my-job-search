"""Removes contact details from text before it leaves the server, and puts them back into the answer."""

import re
import unicodedata
from collections.abc import Iterable
from functools import lru_cache

# A pattern starts only where a word starts. Without that, a long word would be read again from each of its letters,
# and a pasted text of 50,000 letters would keep the whole server busy for 20 seconds.
EMAIL = re.compile(r"(?<![\w.+'-])[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
# These look like web addresses and are none: "ASP.NET/Azure", "Node.js/React", "B.Tech/M.Sc".
NO_SITE = (
    r"(?!(?i:(?:asp|vb|ado)\.net|socket\.io|[bm]\.(?:tech|sc|com|ed|arch|des|pharm|phil))\b|[\w.-]+\.(?i:js|ts|py)\b)"
)
# The last character is not punctuation, so "see x.example/a." keeps its full stop. An address counts without "https://"
# too, when a path follows.
LINK = re.compile(
    rf"(?:(?i:https?://|www\.)|(?<![\w@./-]){NO_SITE}(?:[\w-]+\.)+(?:[a-z]{{2,24}}|(?i:com|net|org|example))(?=/))"
    r"\S*[^\s.,;:!?()\[\]{}'\"]"
)
NUMBER = re.compile(r"(?<![\w.,/])\+?\(?\d[\d ().\-\u2010-\u2015]{7,}\d(?![\w/])")
DATE = re.compile(
    r"\b\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}\b|\b\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\b|\b\d{1,2}[-/.](?:19|20)\d{2}\b"
)
YEARS = re.compile(r"(?:\D*\b(?:19|20)\d{2}\b)+\D*")
MARK = re.compile(r"\[(email|link|phone|name)\]")
APOSTROPHES, HYPHENS = "'\u2019\u02bc`", "-\u2010\u2011"


def _letters(name: str) -> str:
    """A name as a pattern. Mail programs change its apostrophe, and many people leave it or the accents out."""
    found = []
    for letter in name:
        plain = "".join(part for part in unicodedata.normalize("NFKD", letter) if not unicodedata.combining(part))
        if letter in APOSTROPHES:
            found.append(f"[{APOSTROPHES} ]?")
        elif letter in HYPHENS:
            found.append(f"[{HYPHENS} ]")
        elif letter == " ":
            found.append(r"\s+")
        else:
            found.append(f"[{letter}{plain}]" if plain != letter and len(plain) == 1 else re.escape(letter))
    return "".join(found)


def _name(name: str) -> str:
    """One part of a name, such as "Will", counts only with a capital letter, because it can also be a usual word."""
    if " " in name:
        return f"(?i:{_letters(name)})"
    form = f"{_letters(name[0].upper())}(?i:{_letters(name[1:])})"
    return f"{form}|{_letters(name)}" if name[0].islower() and not name.islower() else form


@lru_cache(maxsize=256)
def _pattern(names: tuple[str, ...]) -> re.Pattern[str]:
    """One pattern for everything that must go, so the details are found in the order of the text."""
    parts = [f"(?P<email>{EMAIL.pattern})", f"(?P<link>{LINK.pattern})", f"(?P<phone>{NUMBER.pattern})"]
    if names:
        parts.append(rf"(?P<name>(?<!\w)(?:{'|'.join(map(_name, names))})(?!\w))")
    return re.compile("|".join(parts))


def _is_phone(text: str) -> bool:
    """A phone number has 9 to 15 digits and is neither a date nor a row of years."""
    return 9 <= sum(c.isdigit() for c in text) <= 15 and not DATE.search(text) and not YEARS.fullmatch(text)


# region: take-out
def take_out(text: str, names: Iterable[str] = ()) -> tuple[str, list[tuple[str, str]]]:
    """Replace contact details by words such as "[email]". Also returns what stood there, in the order of the text."""
    taken: list[tuple[str, str]] = []
    plain = (" ".join(unicodedata.normalize("NFC", name).split()) for name in names)
    wanted = sorted({name for name in plain if len(name) > 1}, key=lambda name: (-len(name), name))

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
