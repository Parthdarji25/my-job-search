"""Keeps only what a job text really states. A model may read well and still fill a gap with a guess."""

import re
from dataclasses import dataclass

from app.agents.schemas.job_facts import JobFacts
from app.core.pay import Pay, read_pay
from app.core.skills import own_spelling
from app.core.text import normalize

MODES = {
    "remote": r"remote(ly)?|work from home|wfh|home ?office|anywhere|distributed",
    "hybrid": r"hybrid",
    "onsite": r"on[- ]?site|in[- ](the )?office|in[- ]person|vor ort",
}
TYPES = {
    "Full-time": r"full[- ]?time|permanent|vollzeit|unbefristet",
    "Part-time": r"part[- ]?time|teilzeit",
    "Contract": r"contract(or)?|freelance|fixed[- ]term|temporary|befristet",
    "Internship": r"intern(ship)?|trainee|apprentice(ship)?|working student|werkstudent\w*|praktikum",
}
LEVELS = {
    "intern": r"intern(ship)?|trainee|apprentice|working student|werkstudent\w*|praktikum",
    "junior": r"junior|jr|graduate|entry[- ]level|fresher",
    "senior": r"senior|sr",
    "lead": r"lead|staff|principal|architect",
    "manager": r"manager",
    "director": r"director|vp|vice president|head of|chief",
}
MAX_SKILLS = 15
# Longer than any sentence about pay. Reading amounts out of a whole page would take seconds.
LONGEST_SENTENCE = 600


@dataclass(frozen=True)
class StatedFacts:
    """The facts that passed the check."""

    title: str | None
    company: str | None
    location: str | None
    work_mode: str | None
    employment_type: str | None
    seniority: str | None
    pay: Pay | None
    skills: list[str]


def _stated(value: str | None, words: set[str], most: int) -> str | None:
    """A value whose every word stands in the text."""
    value = " ".join((value or "").split())[:most].strip()
    parts = normalize(value).split()
    return value if parts and all(part in words for part in parts) else None


def _named(value: str | None, patterns: dict[str, str], text: str) -> str | None:
    return value if value and re.search(rf"\b(?:{patterns[value]})\b", text, re.I) else None


def check_job_facts(facts: JobFacts, text: str, location: str = "") -> StatedFacts:
    """Drop every fact that the text does not state, and read the amounts of the pay sentence in code."""
    plain = normalize(text)
    words = set(plain.split())
    place = _stated(facts.location, words, 300)
    sentence = " ".join((facts.pay_sentence or "").split())
    stated = 0 < len(sentence) <= LONGEST_SENTENCE and sentence in " ".join(text.split())
    pay = read_pay(sentence, place or location) if stated else None
    skills = []
    for skill in facts.skills:
        name = " ".join(skill.split())
        if 1 < len(name) <= 40 and len(name.split()) <= 4 and f" {normalize(name)} " in f" {plain} ":
            skills.append(own_spelling(name))
    return StatedFacts(
        title=_stated(facts.title, words, 300),
        company=_stated(facts.company, words, 300),
        location=place,
        work_mode=_named(facts.work_mode, MODES, text),
        employment_type=_named(facts.employment_type, TYPES, text),
        seniority=_named(facts.seniority, LEVELS, text),
        pay=pay,
        skills=list(dict.fromkeys(skills))[:MAX_SKILLS],
    )
