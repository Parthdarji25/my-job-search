"""Checks the explanation of a score against the score and the skills that code has compared."""

import re

from app.agents.guardrails.facts import borrowed, meaning, numbers, says, strong_words
from app.agents.guardrails.output import tidy
from app.agents.guardrails.untrusted import order_notice
from app.agents.schemas.match import MatchNotes, Point
from app.agents.state import JobData, ProfileData
from app.core.skills import find_skills, own_spelling
from app.schemas.agents import MatchPoint, MatchResult
from app.schemas.jobs import Match

MOST_POINTS = 4
# "62 of 100" names one number that matters, and "100 of 100" must not pass because of the other one.
OF_HUNDRED = re.compile(r"\s*(?:/|(?:out )?of)\s*(?:a )?(?:100|hundred)\b", re.I)
SCORE = re.compile(rf"(\d+)(?:{OF_HUNDRED.pattern}|\s*(?:%|percent)\s+(?:match|fit|score))", re.I)
# "You have 10 years of Python" is about the person, so the job that asks for 10 years does not prove it.
CLAIM = re.compile(r"\byou(?:'ve| have| bring)\b[^.]*\d|\byour \d", re.I)


def score_facts(match: Match) -> str:
    """What code knows about this score, in the words that the prompt names."""
    parts = {"meaning": "Meaning of the texts", "skills": "Skills", "fit": "Role, level and place"}
    rows = [f"Score: {match.score} of 100"]
    for name, label in parts.items():
        value, share = getattr(match.parts, name), getattr(match.shares, name)
        rows.append(f"{label}: {f'{value} of 100, counts {share}%' if value is not None else 'nothing to compare'}")
    both, only = match.matched_skills, match.missing_skills
    rows.append(f"Skills in both ({len(both)} of {len(both) + len(only)}): {', '.join(both) or 'none'}")
    rows.append(f"Skills only in the job ({len(only)}): {', '.join(only) or 'none'}")
    return "\n".join(rows)


def plain_summary(match: Match) -> str:
    """What to say when the model's summary does not pass."""
    both, only = len(match.matched_skills), len(match.missing_skills)
    if not both + only:
        return "This job names no skill we know, so the score rests on the texts, the role, the level and the place."
    return f"Your profile names {both} of the {both + only} skills that this job asks for."


# region: check-match
def check_match(notes: MatchNotes, job: JobData, profile: ProfileData) -> MatchResult:
    """Keep the points that the facts allow.

    A strength rests on something the profile names, and says no skill, number, "led" or "expert" that it does not.
    Every other number comes from the profile or the job, and the only score is the one from code.
    """
    match, listing = Match.model_validate(job["match"]), job["text"]
    own = {own_spelling(skill).casefold() for skill in profile["skills"]}
    asked = {skill.casefold() for skill in (*match.matched_skills, *match.missing_skills)}
    places = [*profile["places"], "remote" if profile["remote_ok"] else ""]
    about = "\n".join([profile["headline"], *profile["roles"], *profile["skills"], profile["level"] or "", *places])
    facts, names = score_facts(match), f"{job['title']}\n{job['company']}\n{about}"
    ours = {match.score, match.parts.meaning, match.parts.skills, match.parts.fit}

    def point(found: Point) -> MatchPoint:
        skill = own_spelling(found.skill) if found.skill else None
        return MatchPoint(skill=skill, text=tidy(found.text, 240, known=names))

    def numbers_hold(text: str, *, person: bool = False) -> bool:
        proof = f"{facts}\n{about}" if person or CLAIM.search(text) else f"{facts}\n{about}\n{listing}"
        right_score = all(int(score) in ours for score in SCORE.findall(text))
        return right_score and numbers(OF_HUNDRED.sub("", text)) <= numbers(OF_HUNDRED.sub("", proof))

    def is_strength(found: MatchPoint) -> bool:
        text, skill = found.text, found.skill or ""
        named = {name.casefold() for name in find_skills(text, 50)}
        if not named | ({skill.casefold()} if skill else set()) <= own or strong_words(text, about):
            return False
        if named or (skill and says(text, skill)):
            return True
        # Without the name of a skill, every word that the job uses must be one of the profile too.
        return bool(meaning(text).keys() & meaning(about).keys()) and not borrowed(text, about, listing)

    def is_gap(found: MatchPoint) -> bool:
        return found.skill is None or (found.skill.casefold() not in own and found.skill.casefold() in asked)

    strengths = [
        found
        for found in map(point, notes.strengths)
        if found.text and numbers_hold(found.text, person=True) and is_strength(found)
    ]
    gaps = [found for found in map(point, notes.gaps) if found.text and numbers_hold(found.text) and is_gap(found)]
    summary, advice = tidy(notes.summary, known=names), tidy(notes.advice, 240, known=names)
    named = {skill.casefold() for skill in find_skills(summary, 50)}
    good = numbers_hold(summary) and named <= own | asked and not strong_words(summary, f"{about}\n{listing}")
    return MatchResult(
        title=job["title"],
        company=job["company"],
        score=match.score,
        summary=summary if summary and good else plain_summary(match),
        strengths=strengths[:MOST_POINTS],
        gaps=gaps[:MOST_POINTS],
        advice=advice if advice and numbers_hold(advice) else None,
        left_out=len(notes.strengths) + len(notes.gaps) - len(strengths) - len(gaps),
        notices=order_notice(job["text"]),
    )


# endregion: check-match
