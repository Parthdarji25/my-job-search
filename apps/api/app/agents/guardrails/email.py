"""Checks what a model read in an email against the email, and reads it with keyword rules when no model can."""

import re
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.agents.guardrails.output import SENTENCE_END, tidy
from app.agents.guardrails.untrusted import gives_orders
from app.agents.schemas.email import EmailFacts, EmailKind, EmailReading
from app.core.when import Clock, Day, at, find_days, find_minutes, find_times, find_zone
from app.schemas.agents import ApplicationRef, MessageResult, SuggestedRound, SuggestedTask, TrackerChange
from app.schemas.applications import Stage
from app.schemas.interviews import RoundMode, RoundType

# The first kind whose words occur decides, so "thank you for applying, but unfortunately" is a rejection.
KINDS: dict[EmailKind, str] = {
    "rejection": (
        r"unfortunately|regret to (inform|tell)|not (be )?(moving|going|proceeding) forward|(move|moving|go) forward "
        r"with other|other (candidates|applicants)|will not be (proceeding|progressing|moving)|not (been )?selected|"
        r"position has been filled|decided not to|unsuccessful|leider"
    ),
    "offer": (
        r"(pleased|happy|delighted|excited|thrilled) to (offer|extend)|offer letter|letter of offer|job offer|"
        r"offer of employment|extend (you )?an offer"
    ),
    "interview": (
        r"(invite|invitation|inviting) .{0,60}(interview|conversation|round)|interview (is |has been )?"
        r"(scheduled|confirmed|booked|moved|rescheduled)|(schedule|arrange|set up|book|move) .{0,40}interview|"
        r"(next|second|final|technical|first) (round|interview)|interview (with|for) |vorstellungsgespr\u00e4ch"
    ),
    "screening": (
        r"(phone|recruiter|introductory|intro|screening|initial) (screen|call|chat)|online assessment|coding (test|"
        r"challenge)|take[- ]home|hackerrank|codility|schedule (a|an) (short |quick |brief )?(call|chat)"
    ),
    "received": (
        r"(received|submitted) your application|application (has been |was )?(received|submitted)|"
        r"thank you for (applying|your application)|successfully applied"
    ),
}
LABELS: dict[EmailKind, str] = {
    "interview": "Interview invitation",
    "screening": "First call or test",
    "offer": "Job offer",
    "rejection": "Rejection",
    "received": "Application received",
    "other": "Message about a job",
    "unrelated": "Not about a job",
}
ROUNDS: dict[RoundType, str] = {
    "system_design": r"system design|architecture (round|interview)",
    "coding": r"(live |pair )?coding|hackerrank|codility|programming (test|task)",
    "technical": r"technical|tech (round|interview)",
    "managerial": r"hiring manager|managerial|engineering manager|founder|\bc[et]o\b|director",
    "hr": r"\bhr\b|human resources|recruiter|people team|culture",
}
MODES: dict[RoundMode, str] = {
    "take_home": r"take[- ]home|home (task|assignment)|online assessment|coding (test|challenge)",
    "video": r"video|zoom|google meet|microsoft teams|ms teams|webex|online (interview|meeting|call)|virtual",
    "phone": r"phone|telephone|call you",
    "onsite": r"on[- ]?site|(our|the) office|in person|in-person",
}
STAGES: dict[EmailKind, Stage] = {
    "received": "applied",
    "screening": "screening",
    "interview": "interview",
    "offer": "offer",
    "rejection": "rejected",
}
ORDER: list[Stage] = ["saved", "applied", "screening", "interview", "offer", "accepted"]
# "If you do not hear from us, you were not selected" is no rejection, and "we might make you an offer" is no offer.
MAYBE = re.compile(r"\b(if|unless|might|may|could|whether|in case|should you)\b", re.I)
HEADER = re.compile(r"^((?:from|to|cc|subject|sent|date):.*)$", re.I | re.M)
EVENING, MORNING = time(18), time(9)
NO_CHANGE = "This email changes nothing in your tracker."
NO_PROOF = (
    "The AI could not show which sentence says what this email means, so nothing is suggested. Read the email yourself."
)
SPEAKS_TO_AI = "This email contains a message to AI tools. It was ignored. Read the email yourself before you approve."


def _found[K: str](patterns: dict[K, str], text: str) -> K | None:
    return next((name for name, pattern in patterns.items() if re.search(pattern, text, re.I)), None)


def sentences(text: str) -> list[str]:
    """The sentences of an email. A line break inside a paragraph is only where a mail program wrapped it."""
    paragraphs = re.split(r"\n\s*\n", HEADER.sub(r"\1\n\n", text))
    return [sentence for part in paragraphs for sentence in SENTENCE_END.split(" ".join(part.split())) if sentence]


def is_sure(kind: EmailKind, sentence: str) -> bool:
    """Whether a sentence settles an offer or a rejection, or only says that it may come.

    Only the words before it count: "unfortunately not, but we will write if another job opens" is a clear answer.
    """
    words = re.search(KINDS[kind], sentence, re.I) if kind in {"offer", "rejection"} else None
    return kind not in {"offer", "rejection"} or not MAYBE.search(sentence[: words.start()] if words else sentence)


def kind_by_words(text: str) -> tuple[EmailKind, str | None]:
    """The kind that the words of an email show, and the sentence they stand in."""
    found = sentences(text)
    for kind, pattern in KINDS.items():
        for sentence in found:
            if re.search(pattern, sentence, re.I) and is_sure(kind, sentence):
                return kind, sentence[:300]
    return "other", None


def _in_text(part: str | None, text: str) -> bool:
    return bool(part) and " ".join((part or "").split()).casefold() in " ".join(text.split()).casefold()


def _moment(day: Day, clock: Clock, text: str, home: str, notices: list[str]) -> tuple[datetime, str]:
    zone = find_zone(text, home)
    if zone is None:
        notices.append(f"The email names no timezone, so yours ({home}) was used.")
    return at(day.value, clock.value, zone.info if zone else ZoneInfo(home)), zone.name if zone and zone.name else home


def _finish(facts: EmailFacts, day: Day | None, clock: Clock | None, minutes: int | None, text: str, home: str) -> None:
    """Turn the day, the time and the timezone that the email names into one moment."""
    if day is None:
        return
    facts.day = day.value
    facts.notices += [day.doubt] if day.doubt else []
    if clock is None:
        facts.notices.append(f"The email names {day.value:%d %B %Y}, but no time. Add the time yourself.")
        return
    facts.starts_at, facts.timezone = _moment(day, clock, text, home, facts.notices)
    facts.ends_at = facts.starts_at + timedelta(minutes=minutes) if minutes else None


# region: check-email
def check_email(reading: EmailReading, text: str, today: date, home: str) -> EmailFacts:
    """Keep what the email really says. A kind needs its sentence, and a date must be one that code finds too."""
    facts = EmailFacts(kind=reading.kind, timezone=home)
    by_words, sentence = kind_by_words(text)
    proof = " ".join((reading.proof or "").split())
    if reading.kind in STAGES:
        if _in_text(proof, text) and is_sure(reading.kind, proof) and not gives_orders(proof):
            facts.proof = proof[:300]
        else:
            facts.kind, facts.proof, facts.unproven = by_words, sentence, sentence is None
        if by_words in {"offer", "rejection"} and by_words != facts.kind:
            facts.notices.append("Some words in this email point to another meaning. Read it before you approve.")
    facts.company = tidy(reading.company, 200) if _in_text(reading.company, text) else None
    facts.job_title = tidy(reading.job_title, 200) if _in_text(reading.job_title, text) else None

    day = next((day for day in find_days(text, today) if day.value.isoformat() == reading.day), None)
    if reading.day and day is None:
        facts.notices.append("The AI read a date that could not be found in the email, so it was left out.")
    wanted = next(iter(find_times(reading.time or "")), None)
    clock = next((clock for clock in find_times(text) if wanted and clock.value == wanted.value), None)
    minutes = reading.minutes if reading.minutes in find_minutes(text) else None
    _finish(facts, day, clock, minutes, text, home)

    facts.round = reading.round if reading.round in ROUNDS and re.search(ROUNDS[reading.round], text, re.I) else None
    facts.mode = reading.mode if reading.mode and re.search(MODES[reading.mode], text, re.I) else None
    facts.task = tidy(reading.task, 120, keep_marks=True) or None
    due = next((day for day in find_days(text, today) if day.value.isoformat() == reading.task_day), None)
    facts.task_due = at(due.value, MORNING, ZoneInfo(home)) if facts.task and due else None
    return facts


# endregion: check-email


def read_by_rules(text: str, today: date, home: str) -> EmailFacts:
    """Read an email with keywords only, for when no model can answer. Names no company and asks for a check."""
    kind, proof = kind_by_words(text)
    facts = EmailFacts(kind=kind, proof=proof, timezone=home, by_rules=True)
    if kind in {"interview", "screening"}:
        days, times = find_days(text, today), find_times(text)
        coming = [day for day in days if day.value >= today] or days
        day = coming[0] if coming else None
        clock = next((clock for clock in times if day and clock.place > day.place), times[0] if times else None)
        _finish(facts, day, clock, next(iter(find_minutes(text)), None), text, home)
        facts.round, facts.mode = _found(ROUNDS, text), _found(MODES, text)
    return facts


def next_stage(kind: EmailKind, current: Stage | None) -> Stage | None:
    """The stage an email leads to, or None when the application is there already or further on."""
    wanted = STAGES.get(kind)
    if wanted is None or wanted == current:
        return None
    if current is None or wanted not in ORDER or current not in ORDER:
        return wanted if current != "withdrawn" or wanted != "rejected" else None
    return wanted if ORDER.index(wanted) > ORDER.index(current) else None


def suggested_round(facts: EmailFacts) -> SuggestedRound | None:
    """The interview that an email announces. A first call counts only when it has a day."""
    if facts.kind != "interview" and not (facts.kind == "screening" and facts.day):
        return None
    return SuggestedRound(
        kind=facts.round or ("hr" if facts.kind == "screening" else "other"),
        mode=facts.mode,
        starts_at=facts.starts_at,
        ends_at=facts.ends_at,
        timezone=facts.timezone,
    )


def suggested_task(facts: EmailFacts, match: ApplicationRef, now: datetime, home: str) -> SuggestedTask | None:
    """What the email asks for, or getting ready on the evening before an interview."""
    if facts.task:
        return SuggestedTask(title=facts.task, due_at=facts.task_due)
    if facts.kind not in {"interview", "screening"} or facts.starts_at is None:
        return None
    local = facts.starts_at.astimezone(ZoneInfo(home))
    due = at(local.date() - timedelta(days=1), EVENING, ZoneInfo(home))
    return SuggestedTask(title=f"Prepare for the interview at {match.company}"[:120], due_at=due) if due > now else None


def plan_change(
    facts: EmailFacts, matches: Sequence[ApplicationRef], planned: Sequence[datetime], now: datetime, home: str
) -> TrackerChange | MessageResult:
    """What an email means for the tracker. `planned` holds the interviews this application already has."""
    label = LABELS[facts.kind]
    if facts.kind in {"other", "unrelated"} and not facts.task:
        return MessageResult(text=NO_PROOF if facts.unproven else NO_CHANGE, by_rules=facts.by_rules)
    if not matches:
        sender = f" from {facts.company}" if facts.company else ""
        text = f"{label}{sender}. No application in your tracker fits this email. Add the job first, then try again."
        return MessageResult(text=text, by_rules=facts.by_rules)
    first, single = matches[0], len(matches) == 1
    notices, interview = list(facts.notices), suggested_round(facts)
    if interview and interview.starts_at in planned:
        interview = None
        notices.append("This interview is already in your tracker.")
    if facts.starts_at and facts.starts_at < now:
        notices.append("This date is in the past.")
    change = TrackerChange(
        meaning=label,
        proof=facts.proof,
        matches=list(matches),
        stage=next_stage(facts.kind, first.stage if single else None),
        interview=interview,
        task=suggested_task(facts, first, now, home) if interview or facts.task else None,
        notices=notices,
        by_rules=facts.by_rules,
    )
    if change.stage or change.interview or change.task:
        return change
    return MessageResult(text=f"{label}. Your tracker already says so.", by_rules=facts.by_rules)
