"""Sorts the lines of a resume into sections. Plain rules: no AI sees the file, and the person checks the result."""

import re
from collections.abc import Sequence
from itertools import pairwise

from app.core.documents import Line
from app.core.places import CITIES, SAME
from app.core.redact import EMAIL, LINK
from app.schemas.resumes import LineKind, ResumeContact, ResumeData, ResumeLine, ResumeSection, SectionKind

# The first kind whose words fit a heading is used.
HEADINGS: tuple[tuple[SectionKind, str], ...] = (
    (
        "summary",
        r"(professional |career |executive |personal )?(summary|profile|objective|statement)|about( me)?|overview",
    ),
    ("projects", r"((personal|academic|key|selected|side|open[- ]source|notable) )*projects?( (work|experience))?"),
    (
        "experience",
        r"((work|professional|employment|relevant|industry|internship) )*(experiences?|history|internships?)|"
        r"employment",
    ),
    ("education", r"education(al)?( (background|qualifications?|details))?|academics?( background)?|qualifications?"),
    (
        "skills",
        r"((technical|core|key|professional|soft) )*(skills?|competenc(ies|es)|technologies|tech stack|toolkit|tools)"
        r"( (and|&) (tools|technologies|interests|skills))?|areas of expertise|expertise",
    ),
    ("certificates", r"(certificat(ions?|es)|licen[sc]es?|courses|training)( (and|&) \w+)?"),
    (
        "other",
        r"(awards?|achievements?|honou?rs|publications?|languages?|interests|hobbies|volunteer(ing)?( experience)?|"
        r"references|activities|extracurriculars?|extracurricular activities|leadership|patents?)( (and|&) \w+)?",
    ),
)
BULLET = re.compile(r"^\s*(?:[•●▪■◦‣∙·*➢➤✓✔o\uf0b7\uf0a7\u2013\u2014-])\s+")
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
POINT = rf"(?:{MONTH}\s*'?|\d{{1,2}}[/.])?\s*(?:19|20)\d{{2}}"
DATES = re.compile(rf"\b{POINT}\s*(?:-|–|—|to|until)\s*(?:{POINT}|present|now|today|current|till date|ongoing)\b", re.I)
PHONE = re.compile(r"\+?\(?\d[\d ().-]{7,}\d")
SEPARATORS = re.compile(r"\s*[|•·●,;]\s*|\s{2,}|\s[-–—]\s")
CONTACT_LABEL = re.compile(
    r"^(e-?mail|phone|mobile|tel|contact|address|location|linkedin|github|portfolio|website)\s*:?\s*", re.I
)
ENTRY_SECTIONS = {"experience", "projects", "education", "certificates"}
PLACES = (
    {name for group in SAME for name in group} | {city for cities in CITIES.values() for city in cities} | {*CITIES}
)
MAX_TEXT = 1_000


def heading_kind(text: str) -> SectionKind | None:
    """The kind of section a line starts, when it is nothing but a usual heading."""
    plain = " ".join(re.sub(r"[^a-z&\- ]+", " ", text.lower()).split())
    if not plain or len(plain.split()) > 5 or re.search(r"\d", text):
        return None
    return next((kind for kind, pattern in HEADINGS if re.fullmatch(pattern, plain)), None)


def structure(lines: Sequence[Line]) -> ResumeData:
    """Contact details, then sections with numbered lines. Text that fits nowhere is kept, never dropped."""
    filled = [line for line in lines if line.text]
    starts = [number for number, line in enumerate(filled) if heading_kind(line.text)]
    first = starts[0] if starts else min(4, len(filled))
    contact, intro = _contact(filled[:first])
    sections: list[ResumeSection] = []
    headline = _lines(intro, "summary")
    bounds = [*starts, len(filled)] if starts else []
    if not starts and filled[first:]:
        sections.append(ResumeSection(kind="other", title="Resume", lines=_lines(filled[first:], "other")))
    for start, end in pairwise(bounds):
        kind = heading_kind(filled[start].text) or "other"
        title = (
            filled[start].text.strip(" :").title() if filled[start].text.isupper() else filled[start].text.strip(" :")
        )
        body = _lines(filled[start + 1 : end], kind)
        if body:
            sections.append(ResumeSection(kind=kind, title=title[:100], lines=body))
    if headline:
        # A headline such as "Backend Developer" belongs to the summary, when there is one.
        if sections and sections[0].kind == "summary":
            sections[0].lines = [*headline, *sections[0].lines]
        else:
            sections.insert(0, ResumeSection(kind="summary", title="Summary", lines=headline))
    return number_lines(ResumeData(contact=contact, sections=sections[:20]))


def number_lines(data: ResumeData, used: int = 0) -> ResumeData:
    """Give every line without an ID the next free one. `used` is the highest number ever given in this resume."""
    found = [int(line.id[1:]) for section in data.sections for line in section.lines if line.id]
    number = max([used, *found])
    for section in data.sections:
        for line in section.lines:
            if line.id is None:
                number += 1
                line.id = f"L{number}"
    return data


def _contact(lines: Sequence[Line]) -> tuple[ResumeContact, list[Line]]:
    """Read the top of the page. Returns the details, and the lines that are something else, such as a headline."""
    contact, rest = ResumeContact(), list[Line]()
    for line in lines:
        text = line.text
        if not contact.email and (email := EMAIL.search(text)):
            contact.email = email.group()
        text = EMAIL.sub(" | ", text)
        for link in LINK.findall(text):
            if len(contact.links) < 10:
                contact.links.append(link.rstrip(".,;)|")[:300])
        text = LINK.sub(" | ", text)
        if not contact.phone and (phone := PHONE.search(text)):
            contact.phone = phone.group().strip()[:50]
        text = PHONE.sub(" | ", text) if contact.phone else text
        parts = [CONTACT_LABEL.sub("", part).strip(" :") for part in SEPARATORS.split(text)]
        parts = [part for part in parts if part]
        if not parts:
            continue
        joined = ", ".join(parts)
        words = {word for part in parts for word in (part.casefold(), *part.casefold().split())}
        if not contact.name and len(line.text.split()) <= 5 and not re.search(r"[\d@]", line.text):
            contact.name = line.text.title() if line.text.isupper() else line.text
        elif not contact.location and words & PLACES and len(joined) <= 80:
            contact.location = joined
        elif text == line.text or len(joined) > 25:
            rest.append(Line(joined if text != line.text else line.text))
    return contact, rest


def _lines(lines: Sequence[Line], kind: SectionKind) -> list[ResumeLine]:
    """Join lines that the page width broke, then say what each one is."""
    widths = sorted(len(line.text) for line in lines)
    wide = widths[int(len(widths) * 0.9)] if widths else 0
    joined: list[tuple[str, bool]] = []
    for line in lines:
        bullet = line.bullet or bool(BULLET.match(line.text))
        text = BULLET.sub("", line.text).strip()
        if not text:
            continue
        only_dates = not bullet and DATES.fullmatch(text.strip("() "))
        if joined and only_dates and not joined[-1][1] and not DATES.search(joined[-1][0]):
            joined[-1] = (f"{joined[-1][0]}, {text}", False)
        elif joined and not bullet and _continues(joined[-1], text, wide):
            joined[-1] = (f"{joined[-1][0]} {text}", joined[-1][1])
        else:
            joined.append((text, bullet))
    return [ResumeLine(kind=_kind(text, bullet, kind), text=text[:MAX_TEXT]) for text, bullet in joined]


def _continues(before: tuple[str, bool], text: str, wide: int) -> bool:
    """Whether a line is the rest of the one above it."""
    previous, _ = before
    if DATES.search(text) or DATES.search(previous) or len(previous) < 0.6 * wide or wide < 50:
        return False
    return text[0].islower() or (not previous.endswith((".", ":", ";")) and len(previous) >= 0.85 * wide)


def _kind(text: str, bullet: bool, section: SectionKind) -> LineKind:
    if bullet:
        return "bullet"
    if section in ENTRY_SECTIONS and (DATES.search(text) or (len(text.split()) <= 12 and not text.endswith("."))):
        return "entry"
    return "text"
