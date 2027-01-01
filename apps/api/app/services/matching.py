"""Scores how well a job fits a profile. Plain arithmetic: no model ever sets a score."""

import re

from app.core.config import Settings
from app.core.jobs import Wishes
from app.core.places import in_place
from app.core.skills import own_spelling
from app.core.text import normalize
from app.models import Job, Profile
from app.schemas.jobs import Match, MatchParts

# A long listing names more skills than anyone has, so this many matches already count as a full fit.
ENOUGH_SKILLS = 8
# A listing that names one or two skills says little, so matching them all is not a full fit.
FEW_SKILLS = 4
NO_SKILLS_LIMIT = 0.5
LEVELS = {"intern": 0, "junior": 1, "mid": 2, "senior": 3, "lead": 4, "manager": 5, "director": 6}
SAME_WORD = {"developer": "engineer", "programmer": "engineer", "sr": "senior", "jr": "junior", "ml": "machinelearning"}
SMALL_WORDS = {"and", "or", "of", "the", "for", "in", "to", "a", "senior", "junior", "lead", "staff", "principal"}


def _words(text: str) -> set[str]:
    plain = normalize(text).replace("machine learning", "machinelearning")
    return {SAME_WORD.get(word, word) for word in re.split(r"\s+", plain) if word and word not in SMALL_WORDS}


class MatchingService:
    """Owns the score: the meaning of the texts, skill overlap, and the fit of title, level and place."""

    def __init__(self, settings: Settings) -> None:
        self.weights = {
            "meaning": settings.match_weight_meaning,
            "skills": settings.match_weight_skills,
            "fit": settings.match_weight_fit,
        }
        self.low, self.high = settings.match_meaning_low, settings.match_meaning_high

    def meaning(self, similarity: float | None) -> float | None:
        """Spread the similarity of two vectors over 0 to 1.

        Vectors of unrelated texts are never far apart, so the raw number would make every job look half right.
        """
        return None if similarity is None else min(1.0, max(0.0, (similarity - self.low) / (self.high - self.low)))

    def wishes(self, profile: Profile) -> Wishes:
        """Read a profile once, with skills in our own spelling."""
        names = [own_spelling(skill) for skill in profile.skills]
        return Wishes(
            skills={name.casefold(): name for name in names},
            roles=[words for role in profile.target_roles if (words := _words(role))],
            places=list(profile.target_locations),
            seniority=profile.seniority,
            remote_ok=profile.remote_ok,
            role_names=list(profile.target_roles),
        )

    def score(self, wishes: Wishes, job: Job, meaning: float | None = None) -> Match | None:
        """Compare one job with a profile. A part with nothing to compare is left out, not counted as zero.

        `meaning` comes from the method above, and is None while one of the two texts has no vector.
        Returns None for a profile without skills and target roles: a place alone says nothing about the fit.
        """
        if not wishes.ready:
            return None
        matched = [skill for skill in job.skills if skill.casefold() in wishes.skills]
        missing = [skill for skill in job.skills if skill.casefold() not in wishes.skills]
        needed = min(max(len(job.skills), FEW_SKILLS), ENOUGH_SKILLS)
        skills = min(1.0, len(matched) / needed) if wishes.skills and job.skills else None
        parts = {"meaning": meaning, "skills": skills, "fit": self._fit(wishes, job)}
        known = {name: value for name, value in parts.items() if value is not None}
        weight = sum(self.weights[name] for name in known)
        score = sum(self.weights[name] * value for name, value in known.items()) / weight if weight else 0.0
        # The listing names no skill we know, so a good title alone must not look like a full match.
        held_back = bool(wishes.skills) and not job.skills and meaning is None and score > NO_SKILLS_LIMIT
        if held_back:
            score = NO_SKILLS_LIMIT
        shares = {name: round(100 * self.weights[name] / weight) for name in known} if weight else {}
        return Match(
            score=round(100 * score),
            matched_skills=matched,
            missing_skills=missing,
            parts=MatchParts(**{name: round(100 * value) for name, value in known.items()}),
            shares=MatchParts(**shares),
            skills_for_full=needed,
            held_back=held_back,
        )

    @staticmethod
    def _fit(wishes: Wishes, job: Job) -> float | None:
        found: list[tuple[float, float]] = []
        if wishes.roles:
            title = _words(job.title)
            found.append((0.6, max(len(role & title) / len(role) for role in wishes.roles)))
        if wishes.seniority and job.seniority:
            found.append((0.2, {0: 1.0, 1: 0.5}.get(abs(LEVELS[wishes.seniority] - LEVELS[job.seniority]), 0.0)))
        if job.remote and wishes.remote_ok:
            found.append((0.2, 1.0))
        elif wishes.places and job.location:
            found.append((0.2, float(any(in_place(job.location, place) for place in wishes.places))))
        weight = sum(share for share, _ in found)
        return sum(share * value for share, value in found) / weight if weight else None
