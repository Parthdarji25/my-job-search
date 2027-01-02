"""Keeps only the resume changes and letter sentences that the resume itself proves.

Amounts, names, known skills and strong words can be proven in code. Any other word that the resume does not have, such
as "intensive" in "intensive care", cannot, so the person is asked about it in `to_confirm`.
"""

from collections.abc import Sequence
from typing import Any

from app.agents.guardrails.facts import (
    ResumeFacts,
    about_the_employer,
    only_a_wish,
    to_confirm,
    unproven,
    unsupported,
)
from app.agents.guardrails.output import tidy
from app.agents.schemas.tailor import CoverLetter, ResumeEdits
from app.agents.state import JobData, LineData
from app.core.text import normalize
from app.services.resumes import SafeLine

MOST_EDITS = 8
MOST_PARAGRAPHS = 5
FEWEST_SENTENCES = 3

Removed = dict[str, Any]


def facts_of(lines: Sequence[LineData]) -> ResumeFacts:
    return ResumeFacts([SafeLine(line["id"], line["section"], line["kind"], line["text"]) for line in lines])


def _removed(text: str, reasons: list[str]) -> Removed:
    return {"text": text, "reasons": reasons}


# region: check-edits
def check_edits(draft: ResumeEdits, facts: ResumeFacts, job: JobData) -> tuple[list[dict[str, Any]], list[Removed]]:
    """Split the edits into those the resume proves, and those it does not, with the reasons."""
    kept: dict[str, dict[str, Any]] = {}
    removed: list[Removed] = []
    for edit in draft.edits[: 2 * MOST_EDITS]:
        line, text = facts.lines.get(edit.line_id), tidy(edit.new_text, 1_000, keep_marks=True, known=facts.text)
        # Names of employers, titles and dates stay exactly as the person wrote them.
        if line is None or line.kind == "entry" or edit.line_id in kept or normalize(text) == normalize(line.text):
            continue
        proof = facts.proof_for_edit(edit.line_id, edit.sources)
        reasons = unsupported(text, proof, wishes=job["skills"])
        if len(text) > max(300, 2 * len(line.text)):
            reasons.append("much longer than the line it replaces")
        if reasons or not text:
            removed += [_removed(text, reasons)] if text else []
            continue
        sources = facts.known([edit.line_id, *edit.sources])
        kept[edit.line_id] = {
            "line_id": edit.line_id,
            "text": text,
            "sources": sources,
            "why": tidy(edit.why, 200, known=f"{job['company']}\n{facts.text}"),
            "to_confirm": to_confirm(text, proof, job["text"], facts.text),
        }
    return list(kept.values())[:MOST_EDITS], removed


# endregion: check-edits


def check_letter(
    draft: CoverLetter, facts: ResumeFacts, job: JobData
) -> tuple[list[list[dict[str, Any]]], list[Removed]]:
    """The paragraphs with every sentence that is proven, and the sentences that are not."""
    names = f"{job['title']}\n{job['company']}\n{job['location']}"
    employer = "\n".join([job["text"], *job["skills"]])
    paragraphs, removed = [], []
    for paragraph in draft.paragraphs[:MOST_PARAGRAPHS]:
        kept = []
        for sentence in paragraph.sentences[:8]:
            text = tidy(sentence.text, 500, known=f"{names}\n{facts.text}")
            if not text:
                continue
            sources = facts.known(sentence.sources)
            reasons = unproven(
                text,
                sources,
                facts,
                employer=employer,
                company=job["company"],
                known_names=names,
                title=job["title"],
                wishes=job["skills"],
            )
            if reasons:
                removed.append(_removed(text, reasons))
                continue
            claim = not only_a_wish(text) and not about_the_employer(text, job["company"])
            proof = f"{facts.cited(sources) or facts.text}\n{names}"
            words = to_confirm(text, proof, employer, facts.text) if claim else []
            kept.append({"text": text, "sources": sources, "to_confirm": words})
        if kept:
            paragraphs.append(kept)
    enough = sum(len(kept) for kept in paragraphs) >= FEWEST_SENTENCES
    return paragraphs if enough else [], removed


def full_letter(paragraphs: Sequence[Sequence[dict[str, Any]]], company: str, name: str) -> str:
    """The body between a greeting and a signature. Code adds both, so the model never learns the name."""
    body = [" ".join(sentence["text"] for sentence in paragraph) for paragraph in paragraphs]
    greeting = f"Dear {company} team," if company else "Dear hiring team,"
    return "\n\n".join([greeting, *body, f"Kind regards,\n{name}".strip()])
