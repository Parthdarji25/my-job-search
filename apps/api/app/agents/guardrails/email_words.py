"""What the words of an email show without AI: its meaning, the type of interview and how people meet.

The rules are careful in one direction: an email they do not understand is "other", and then nothing is suggested.
"""

import re
from itertools import groupby
from typing import NamedTuple

from app.agents.guardrails.output import SENTENCE_END
from app.agents.guardrails.untrusted import gives_orders
from app.agents.schemas.email import EmailKind
from app.schemas.interviews import RoundMode, RoundType


class Rule(NamedTuple):
    """Words that show a kind, and words before them that turn their meaning around."""

    kind: EmailKind
    words: re.Pattern[str]
    spoiled_by: re.Pattern[str] | None = None

    def fits(self, sentence: str) -> bool:
        """Whether a sentence has the words and nothing spoils them. Words after them never do."""
        found = self.words.search(sentence)
        if found is None:
            return False
        before = sentence[max(0, found.start() - 300) : found.start()]
        return not (self.spoiled_by and self.spoiled_by.search(before))


def _any(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(patterns), re.I)


# "If you do not hear from us, you were not selected" is no rejection. "May" with a capital letter is the month.
MAYBE = r"\b(?i:if|unless|whether|in case|should you|once (?:you|we|your|the))\b|\b(?:may|might)\b"
# "This is not a job offer", and "thank you for the interview with our team", which looks back.
NOT_BEFORE = r"(?i:\bnot|n['\u2019]t|\bno|\bnever|\bwithout|\bunable|\bcannot)(?:\s+\w+){0,3}\s*$"
THANKS_BEFORE = r"(?i:\bthank(?:s| you))(?:\s+\w+){0,6}\s*$"

NO = r"(?:\bnot|n['\u2019]t|\bno longer|\bunable to|\bcannot)(?! (?:yet|wait|only|just|hesitate)\b)"
SOMEONE = (
    r"(?:some(?:one|body)|(?:another|other|a different)(?: \w+){0,3} (?:candidate|applicant|person|people|profile)s?)"
)
JOB = r"(?:position|role|job|place|contract|employment|internship)"
NO_JOB = (
    r"(?:\w+[ -]){0,4}(?:interview|calls?|chat|slots?|meeting|conversation|talk|times?|dates?|chance|test|visit|tour|"
    r"speak|meet|feedback|advice|help|support|answers?)\b"
)
MEETING = r"(?:interview|vorstellungsgespr\u00e4ch|round|meeting|conversation|talk)"
CALL = r"(?:call|chat|phone screen)"
SHIFT = r"\b(?:mov(?:e|ed|ing)|reschedul(?:e|ed|ing)|postpon(?:e|ed|ing)|push(?:ed|ing)?|shift(?:ed|ing)?)"
SHIFTED = r"(?:moved|rescheduled|postponed|pushed|shifted|verschoben)\b"

REJECTED = _any(
    r"\bregret to (?:inform|tell|say|let|advise)\b",
    # "Won't be moving forward", "not take your application further", "decided not to go on".
    rf"{NO}(?: \w+){{0,4}}? (?:mov(?:e|ing)|go(?:ing)?|proceed(?:ing)?|progress(?:ing)?|tak(?:e|ing))"
    r"(?: (?:you|your|this|the)(?: \w+){0,2})? (?:forward|ahead|further)\b",
    rf"{NO}(?: \w+){{0,4}}? (?:go|going|move|moving) on\b",
    rf"{NO}(?: \w+){{0,4}}? (?:mov|go|proceed|progress|continu|pursu|consider)\w{{0,3}}(?: \w+)? (?:your|this|the) "
    r"(?:application|candidacy|profile)\b",
    # "Proceed with another candidate", "we chose someone else", "the position has been filled".
    r"\b(?:mov(?:e|ed|ing)|go|going|gone|went|proceed(?:ed|ing)?|progress(?:ed|ing)?|continu(?:e|ed|ing)|decided)"
    rf"(?: \w+){{0,6}} (?:with|on|for) {SOMEONE}",
    rf"\b(?:chose|chosen|hired|selected|picked|appointed|offered(?: \w+){{0,3}} to)(?: \w+){{0,2}} {SOMEONE}",
    r"\b(?:position|role|job|vacancy|post) (?:(?:has|have|is|was|been|already|now|since|recently) ){1,4}"
    r"(?:filled|closed|cancell?ed|withdrawn|taken)\b(?! (?:with|by)\b)",
    r"\b(?:you|application|candidacy|profile)(?: \w+){0,3}?(?: not| \w*n['\u2019]t)(?: \w+){0,2} "
    r"(?:selected|successful|shortlisted|chosen)\b",
    r"\bunsuccessful\b|\bdecided against\b|\b(?:another|a different) direction\b",
    rf"{NO}(?: \w+){{0,3}} (?:offer(?:ing)? you(?: \w+){{0,4}} {JOB}|invit(?:e|ing) you)\b",
    rf"{NO}(?: \w+){{0,3}}? (?:a|the|an ideal|quite the) (?:(?:right|good|best) )?(?:fit|match)\b",
    r"\bno longer (?:being )?(?:considered|under consideration)\b",
)
# "Unfortunately" alone says little: the interviewer can be ill. It needs a "no" and the application with it.
SAD = _any(
    r"\b(?:unfortunately|sadly|sorry|afraid|leider|bedauer\w*)\b"
    rf"(?=.{{0,300}}?(?:{NO}|\b(?:no|other|another|else|nicht|kein\w*|ander\w*|absag\w*)\b))"
    r"(?=.{0,300}?(?:application|candida|applicant|profile|forward|further|select|success|offer|proceed|progress|"
    r"\brole\b|\bposition\b|\bjob\b|bewerb|stelle|absage))"
    r"(?!.{0,300}?\b(?:make it|attend|ill|sick|unwell|reach(?:ed)?|open|find|attach\w*|links?|documents?|files?|today|"
    r"tomorrow|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b)"
)
MOVED = _any(
    rf"\b{MEETING}(?: \w+){{0,4}} {SHIFTED}",
    rf"{SHIFT} (?:your|the|our|this|that)(?: \w+){{0,2}} {MEETING}\b",
    rf"\bnew (?:date|time|slot|day)(?: \w+){{0,3}} {MEETING}\b",
    rf"{MEETING}\b.{{0,60}}?{SHIFT} it to\b",
)
CALL_MOVED = _any(
    rf"\b{CALL}(?: \w+){{0,4}} {SHIFTED}",
    rf"{SHIFT} (?:your|the|our|this|that)(?: \w+){{0,2}} {CALL}\b",
)
CANCELLED = _any(
    rf"\bcancel\w*(?: \w+){{0,4}} (?:{MEETING}|{CALL})\b", rf"\b(?:{MEETING}|{CALL})(?: \w+){{0,5}} cancell?ed\b"
)
OFFERED = _any(
    rf"\b(?:pleased|happy|delighted|excited|thrilled|proud) to offer you\b(?! {NO_JOB})",
    rf"\boffer(?:ing)? you (?:\w+[ -]){{0,5}}{JOB}\b",
    r"\b(?:pleased|happy|delighted|excited|thrilled|proud) to offer (?:the|this) (?:\w+ ){0,4}?(?:position|role|job)\b",
    r"\b(?:offer letter|letter of offer|job offer|offer of employment)\b",
    r"\b(?:extend|mak(?:e|ing)|send|sending)(?: you)? (?:an|the|our|this|a formal|a written) offer\b",
    r"\byour (?:\w+ )?offer (?:is|for the|letter|package)\b",
)
INVITED = _any(
    r"\b(?:invite|invited|invitation|inviting)\b.{0,60}?\b(?:interview|conversation|round)",
    r"\boffer(?:ing)? you (?:\w+ ){0,4}(?:interview|round)\b",
    r"\binterview (?:is |has been |was )?(?:scheduled|confirmed|booked)\b",
    r"\b(?:schedule|arrange|set up|book|plan)\b.{0,40}?\binterview",
    r"\b(?:next|second|third|final|last|technical|first) (?:round|interview)\b",
    r"\binterview (?:with|for|on|at) ",
    r"\b(?:available|availability|free|times?|slots?) (?:for|to) (?:\w+ ){0,3}interview\b",
    r"vorstellungsgespr\u00e4ch",
)
FIRST_CALL = _any(
    r"\b(?:phone|recruiter|introductory|intro|screening|initial|first|short|quick|brief|video) (?:screen|call|chat)\b",
    r"\bonline assessment\b|\bcoding (?:test|challenge)\b|\btake[- ]home\b|\bhackerrank\b|\bcodility\b",
    r"\bschedule an? (?:\w+ )?(?:call|chat)\b|\boffer you an? (?:\w+ ){0,2}(?:call|chat)\b",
)
ARRIVED = _any(
    r"(?:received|submitted) your application|application (?:has been |was )?(?:received|submitted)",
    r"thank you for (?:applying|your application)|successfully applied",
)

LOOKS_BACK = re.compile(f"{MAYBE}|{NOT_BEFORE}|{THANKS_BEFORE}")
# region: rules
# The first rule that fits a sentence decides, so "thank you for applying, but we chose someone else" is a rejection.
RULES = (
    Rule("rejection", REJECTED, re.compile(rf"{MAYBE}|(?i:\bplease don?)\s*$")),
    Rule("interview", MOVED, re.compile(MAYBE)),
    Rule("screening", CALL_MOVED, re.compile(MAYBE)),
    Rule("other", CANCELLED, re.compile(MAYBE)),
    Rule("rejection", SAD, re.compile(MAYBE)),
    Rule("offer", OFFERED, re.compile(rf"{MAYBE}|{NOT_BEFORE}|(?i:\b(?:could|hop(?:e|ing))\b)")),
    Rule("interview", INVITED, LOOKS_BACK),
    Rule("screening", FIRST_CALL, LOOKS_BACK),
    Rule("received", ARRIVED),
)
# endregion: rules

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

# The lines above an email that say who sent it and when.
HEADER = re.compile(r"[> \t]*(from|to|cc|bcc|reply-to|subject|sent|date|von|an|betreff|gesendet|datum):", re.I)
SENDER = {"from", "to", "subject", "von", "an", "betreff"}
SECONDS = re.compile(r"\d:\d\d:\d\d")
# "On 2 January 2027 at 10 am Tom wrote:" above an older email, and "09:15 (2 hours ago)" in a copied one.
WROTE = re.compile(
    r"^[> \t]*(?:On|Am) [^\n]{5,120}?(?:wrote|schrieb[^\n:]{0,60}):|^[^\n]{0,80}\(\d{1,3} \w{3,8} ago\)", re.I | re.M
)


def body(text: str) -> str:
    """An email without the lines about its sending, so that day is never taken for the day of an interview.

    The subject stays, and so do "Date: 12 January" and "Time: 3 pm" in the middle of an invitation.
    """
    kept: list[str] = []
    for header, group in groupby(WROTE.sub("", text).splitlines(), key=lambda line: bool(HEADER.match(line))):
        lines = list(group)
        names = [found[1].lower() for line in lines if (found := HEADER.match(line))] if header else []
        alone = len(lines) == 1 and not "".join(kept).strip() and names[:1] != ["subject"]
        sending = alone and (names[:1] in (["sent"], ["gesendet"]) or bool(SECONDS.search(lines[0])))
        if header and (sending or (len(lines) > 1 and SENDER & set(names))):
            lines = [line for line, name in zip(lines, names, strict=True) if name in {"subject", "betreff"}]
        # The empty line keeps a subject from running into the first sentence.
        kept += [*lines, ""] if header else lines
    return "\n".join(kept)


def sentences(text: str) -> list[str]:
    """The sentences of an email that may prove something.

    A line break inside a paragraph is only where a mail program wrapped it. From words that speak to an AI to the end
    of their paragraph nothing counts, so an order is never the proof of what it orders.
    """
    found: list[str] = []
    for paragraph in re.split(r"\n\s*\n", body(text)):
        for sentence in SENTENCE_END.split(" ".join(paragraph.split())):
            if gives_orders(sentence):
                break
            found += [sentence] if sentence else []
    return found


def kind_by_words(text: str) -> tuple[EmailKind, str | None]:
    """The kind that the words of an email show, and the sentence they stand in."""
    found = sentences(text)
    for rule in RULES:
        for sentence in found:
            if rule.fits(sentence):
                return rule.kind, sentence[:300]
    return "other", None


def is_sure(kind: EmailKind, sentence: str) -> bool:
    """Whether a sentence settles an offer or a rejection, and not only says that it may come, or something else."""
    if kind not in {"offer", "rejection"}:
        return True
    shown = next((rule.kind for rule in RULES if rule.fits(sentence)), None)
    return shown == kind or (shown in {None, "received"} and not re.search(MAYBE, sentence))
