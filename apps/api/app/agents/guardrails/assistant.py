"""Keyword rules for the assistant, and the check of its answers against the rows that code has looked up."""

import re

from app.agents.guardrails.facts import numbers
from app.agents.guardrails.output import tidy
from app.agents.schemas.assistant import AssistantAction, Route, TrackerAnswer
from app.core.skills import find_skills
from app.schemas.applications import Stage

LIKE_AN_EMAIL = re.compile(
    r"^\s*(from|subject|sent|date):|\b(kind|best|warm) regards\b|\bsincerely\b|^\s*(dear|hi|hello) [A-Z\[][^\n]{0,40},",
    re.I | re.M,
)
ACTIONS: tuple[tuple[AssistantAction, str], ...] = (
    ("tailor", r"\btailor|cover letter|(adapt|adjust|change|improve) (my|the) (resume|cv)\b"),
    ("prepare", r"\bprepar(e|ing)\b|interview questions|practi[sc]e|mock interview"),
    ("explain_match", r"\bwhy\b.{0,40}\b(fit|match|score)|good fit|am i (a )?(fit|qualified|suited)|do i (fit|match)"),
    (
        "find_jobs",
        r"\b(find|search|show|any|look(ing)? for|new|open)\b.{0,40}\b(jobs?|openings?|vacanc\w+|positions?)\b",
    ),
    (
        "applications",
        r"\bappl(y|ied|ications?)\b|\b(stage|interviews?|offers?|reject\w*|repl(y|ied)|heard|tracker|saved|next step|"
        r"waiting|follow(ed)?[- ]up)\b",
    ),
)
STAGE_WORDS: dict[Stage, str] = {
    "saved": r"\bsaved\b",
    "screening": r"\bscreening\b",
    "interview": r"\binterviews?\b",
    "offer": r"\boffers?\b",
    "accepted": r"\baccepted\b",
    "rejected": r"\breject\w*|turned me down",
    "withdrawn": r"\bwithdr[ae]w\w*",
}
WORD_NUMBERS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
PERIOD = re.compile(rf"\b(\d{{1,3}}|{'|'.join(WORD_NUMBERS)})\s+(day|week|month)s?\b", re.I)
LENGTH = {"day": 1, "week": 7, "month": 30}
NO_NEWS = re.compile(
    r"\b(no|without|any|not?|never|have ?n.t|has ?n.t)\b.{0,30}\b(repl\w+|answer\w*|hear\w*|news|response)", re.I
)
# The assistant can only look things up, so an answer that says it changed something is wrong.
SAYS_IT_ACTED = re.compile(
    r"\bI(?:'ve| have|'ll| will| just)?(?: now| just| already)? (?:delet|remov|updat|chang|mov|add|sav|mark|set|"
    r"sen[dt]|appli|appl[iy]|cancel|reject|archiv|schedul)\w*",
    re.I,
)
PLACE = re.compile(r"\bin ([A-Z][\w-]+(?: [A-Z][\w-]+)?)")

HELP = (
    "I can answer questions about your applications, look for open jobs, explain how a job fits you, suggest resume "
    "changes and a letter, prepare you for an interview, and read an email from a company. What do you need?"
)


def days_in(text: str) -> int | None:
    """ "two weeks" is 14."""
    match = PERIOD.search(text)
    if match is None:
        return 7 if re.search(r"\b(this|last) week\b", text, re.I) else None
    amount = int(match[1]) if match[1].isdigit() else WORD_NUMBERS[match[1].lower()]
    return min(amount * LENGTH[match[2].lower()], 365) or None


def route_by_rules(text: str) -> Route:
    """What a message asks for, by its words only. Used when no model can answer."""
    action: AssistantAction = "help"
    if len(text) > 200 and LIKE_AN_EMAIL.search(text):
        action = "read_email"
    else:
        action = next((name for name, pattern in ACTIONS if re.search(pattern, text, re.I)), "help")
    days, silent = days_in(text), bool(NO_NEWS.search(text))
    jobs = action == "find_jobs"
    place = PLACE.search(text) if jobs else None
    return Route(
        action=action,
        company=None,
        job_title=None,
        stages=[] if silent else [stage for stage, pattern in STAGE_WORDS.items() if re.search(pattern, text, re.I)],
        applied_within_days=days if not silent and re.search(r"\bappl(y|ied)\b", text, re.I) else None,
        no_reply_days=(days or 14) if silent else None,
        words=" ".join(find_skills(text)[:3]) or None if jobs else None,
        location=place[1] if place else None,
        remote=jobs and bool(re.search(r"\bremote\b", text, re.I)),
    )


def check_route(route: Route) -> Route:
    """Limits for the filters a model names, so no value can break a search."""

    def days(value: int | None) -> int | None:
        return min(value, 365) if value and value > 0 else None

    return route.model_copy(
        update={
            "company": tidy(route.company, 200) or None,
            "job_title": tidy(route.job_title, 200) or None,
            "stages": list(dict.fromkeys(route.stages)),
            "applied_within_days": days(route.applied_within_days),
            "no_reply_days": days(route.no_reply_days),
            "words": tidy(route.words, 200) or None,
            "location": tidy(route.location, 120) or None,
        }
    )


def check_answer(draft: TrackerAnswer, known: str, rows: int) -> tuple[str, list[int]] | None:
    """The answer and the rows it is about. None when it names a number that code never gave it, or claims a change."""
    text = tidy(draft.text, 700)
    if not text or numbers(text) - numbers(known) or SAYS_IT_ACTED.search(text):
        return None
    return text, [row for row in dict.fromkeys(draft.rows) if 1 <= row <= rows]


def plain_answer(totals: str, rows: int, where: str) -> str:
    """An answer in code: what was found, for when no model can put it into words."""
    return totals if rows else f"Nothing in your {where} fits. {totals}"
