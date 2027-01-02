"""Checks the explanation of a score against the score and the skills that code has compared."""

from app.agents.guardrails.facts import numbers
from app.agents.guardrails.output import tidy
from app.agents.schemas.match import MatchNotes, Point
from app.agents.state import JobData, ProfileData
from app.core.skills import find_skills, own_spelling
from app.schemas.agents import MatchPoint, MatchResult
from app.schemas.jobs import Match

MOST_POINTS = 4


def score_facts(match: Match) -> str:
    """What code knows about this score, in the words that the prompt names."""
    parts = {"meaning": "Meaning of the texts", "skills": "Skills", "fit": "Role, level and place"}
    rows = [f"Score: {match.score} of 100"]
    for name, label in parts.items():
        value, share = getattr(match.parts, name), getattr(match.shares, name)
        rows.append(f"{label}: {f'{value} of 100, counts {share}%' if value is not None else 'nothing to compare'}")
    rows.append(f"Skills in both: {', '.join(match.matched_skills) or 'none'}")
    rows.append(f"Skills only in the job: {', '.join(match.missing_skills) or 'none'}")
    return "\n".join(rows)


def plain_summary(match: Match) -> str:
    """What to say when the model's summary does not pass."""
    both, only = len(match.matched_skills), len(match.missing_skills)
    if not both + only:
        return "This job names no skill we know, so the score rests on the texts, the role, the level and the place."
    return f"Your profile names {both} of the {both + only} skills that this job asks for."


def check_match(notes: MatchNotes, job: JobData, profile: ProfileData) -> MatchResult:
    """Keep the points that the facts allow. A strength needs a skill of the profile, and no number may be new."""
    match = Match.model_validate(job["match"])
    own = {own_spelling(skill).casefold() for skill in profile["skills"]}
    asked = {skill.casefold() for skill in (*match.matched_skills, *match.missing_skills)}
    known = numbers(f"{score_facts(match)}\n{job['text']}\n{profile['headline']}")

    def point(found: Point) -> MatchPoint:
        return MatchPoint(skill=own_spelling(found.skill) if found.skill else None, text=tidy(found.text, 240))

    def is_strength(found: MatchPoint) -> bool:
        named = [*find_skills(found.text, 50), *([found.skill] if found.skill else [])]
        return all(skill.casefold() in own for skill in named)

    def is_gap(found: MatchPoint) -> bool:
        return found.skill is None or (found.skill.casefold() not in own and found.skill.casefold() in asked)

    def stated(text: str) -> bool:
        return bool(text) and numbers(text) <= known

    strengths = [found for found in map(point, notes.strengths) if stated(found.text) and is_strength(found)]
    gaps = [found for found in map(point, notes.gaps) if stated(found.text) and is_gap(found)]
    summary, advice = tidy(notes.summary), tidy(notes.advice, 240)
    good_summary = stated(summary) and {skill.casefold() for skill in find_skills(summary, 50)} <= own | asked
    return MatchResult(
        title=job["title"],
        company=job["company"],
        score=match.score,
        summary=summary if good_summary else plain_summary(match),
        strengths=strengths[:MOST_POINTS],
        gaps=gaps[:MOST_POINTS],
        advice=advice if stated(advice) else None,
        left_out=len(notes.strengths) + len(notes.gaps) - len(strengths) - len(gaps),
    )
