"""Turns what the tools found into the blocks of a prompt, and makes them fit."""

import re
from collections.abc import Sequence

from app.agents.context import TAGS
from app.agents.guardrails.untrusted import block
from app.agents.state import AskedQuestion, JobData, ProfileData, ResumeLines
from app.ai.tokens import count, fit
from app.core.skills import find_skills
from app.core.text import normalize

WISHES = re.compile(
    r"\b(require\w*|must|experience|you will|you'll|responsib\w+|qualif\w+|skills?|years?|knowledge|familiar|build|"
    r"design|develop|degree|anforderung\w*|aufgaben|kenntnisse|erfahrung)\b",
    re.I,
)
NOISE = re.compile(
    r"\b(equal opportunity|regardless of|disabilit\w+|accommodation|privacy|insurance|401|parental|perks?|benefits|"
    r"founded in|investors?|series [a-f]|cookies?)\b",
    re.I,
)
LONG_LINE = 400


def best_lines(lines: Sequence[str], weights: Sequence[float], tokens: int) -> list[str]:
    """The heaviest lines that fit, in their own order."""
    left, chosen = tokens, set()
    for index in sorted(range(len(lines)), key=lambda index: (-weights[index], index)):
        size = count(lines[index]) + 1
        if size <= left:
            chosen.add(index)
            left -= size
    return [lines[index] for index in sorted(chosen)]


def shorten_job(text: str, tokens: int) -> str:
    """Keep what a listing asks for. Its start is often about the company, so cutting the end would lose the wishes."""
    if count(text) <= tokens:
        return text
    lines: list[str] = []
    for line in filter(None, (line.strip() for line in text.splitlines())):
        lines += re.split(r"(?<=[.!?])\s+", line) if len(line) > LONG_LINE else [line]
    weights = [
        2 * len(find_skills(line)) + 2 * bool(WISHES.search(line)) - 3 * bool(NOISE.search(line)) for line in lines
    ]
    return "\n".join(best_lines(lines, weights, tokens)) or fit(text, tokens)


def job_block(job: JobData, tokens: int) -> str:
    """A listing with its title, company and place. All of it was written by others."""
    head = f"Title: {job['title']}\nCompany: {job['company']}\nPlace: {job['location'] or 'not stated'}"
    return block("job", f"{head}\n\n{shorten_job(job['text'], tokens - count(head) - TAGS)}")


def profile_block(profile: ProfileData) -> str:
    places = [*profile["places"], *(["remote"] if profile["remote_ok"] else [])]
    rows = {
        "About": profile["headline"],
        "Wants to work as": ", ".join(profile["roles"]),
        "Skills": ", ".join(profile["skills"][:60]),
        "Level": profile["level"] or "",
        "Places": ", ".join(places),
    }
    return block("profile", "\n".join(f"{name}: {value or 'not stated'}" for name, value in rows.items()))


def resume_block(resume: ResumeLines, tokens: int, about: str = "") -> str:
    """The lines with their IDs. When they do not all fit, those that share least with `about` are left out."""
    lines = resume["lines"]
    rows = [
        f"{line['id']} | {line['section']}{' heading' if line['kind'] == 'entry' else ''} | {line['text']}"
        for line in lines
    ]
    if sum(count(row) + 1 for row in rows) > tokens - TAGS:
        words, skills = set(normalize(about).split()), set(find_skills(about, 200))
        weights = [
            1000.0 * (line["kind"] == "entry")
            + 3 * len(skills & set(find_skills(line["text"])))
            + len(words & set(normalize(line["text"]).split())) / 5
            for line in lines
        ]
        rows = best_lines(rows, weights, tokens - TAGS)
    return block("resume", "\n".join(rows))


def job_and_resume(job: JobData, resume: ResumeLines, tokens: int) -> str:
    """Both blocks. The resume goes first in importance, but the job always gets two fifths of the room."""
    wanted = sum(count(line["text"]) + 8 for line in resume["lines"]) + TAGS
    job_part = job_block(job, max(tokens - wanted, tokens * 2 // 5))
    return f"{job_part}\n\n{resume_block(resume, tokens - count(job_part), job['text'])}"


def asked_block(asked: Sequence[AskedQuestion], tokens: int) -> str:
    """Recorded questions with their IDs, badly answered ones first."""
    order = {"poor": 0, "okay": 1, None: 2, "good": 3}
    rows = [
        f"{row['id']} | {row['round']} round at {row['company']} | went {row['outcome'] or 'unknown'} | "
        f"{row['question'][:300]}"
        for row in sorted(asked, key=lambda row: order[row["outcome"]])
    ]
    return block("asked", "\n".join(best_lines(rows, [0.0] * len(rows), tokens - TAGS)))
