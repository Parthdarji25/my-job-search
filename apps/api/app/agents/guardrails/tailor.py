"""Keeps only the resume changes and letter sentences that the resume itself proves."""

from collections.abc import Sequence
from typing import Any

from app.agents.guardrails.facts import ResumeFacts, unproven, unsupported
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
def check_edits(draft: ResumeEdits, facts: ResumeFacts) -> tuple[list[dict[str, Any]], list[Removed]]:
    """Split the edits into those the resume proves, and those it does not, with the reasons."""
    kept: dict[str, dict[str, Any]] = {}
    removed: list[Removed] = []
    for edit in draft.edits[: 2 * MOST_EDITS]:
        line, text = facts.lines.get(edit.line_id), tidy(edit.new_text, 1_000)
        # Names of employers, titles and dates stay exactly as the person wrote them.
        if line is None or line.kind == "entry" or edit.line_id in kept or normalize(text) == normalize(line.text):
            continue
        reasons = unsupported(text, facts.proof_for_edit(edit.line_id, edit.sources))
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
            "why": tidy(edit.why, 200),
        }
    return list(kept.values())[:MOST_EDITS], removed


# endregion: check-edits


def check_letter(
    draft: CoverLetter, facts: ResumeFacts, job: JobData
) -> tuple[list[list[dict[str, Any]]], list[Removed]]:
    """The paragraphs with every sentence that is proven, and the sentences that are not."""
    names = f"{job['title']}\n{job['company']}\n{job['location']}"
    paragraphs, removed = [], []
    for paragraph in draft.paragraphs[:MOST_PARAGRAPHS]:
        kept = []
        for sentence in paragraph.sentences[:8]:
            text = tidy(sentence.text, 500)
            if not text:
                continue
            reasons = unproven(text, sentence.sources, facts, employer=job["text"], known_names=names)
            if reasons:
                removed.append(_removed(text, reasons))
            else:
                kept.append({"text": text, "sources": facts.known(sentence.sources)})
        if kept:
            paragraphs.append(kept)
    enough = sum(len(kept) for kept in paragraphs) >= FEWEST_SENTENCES
    return paragraphs if enough else [], removed


def full_letter(paragraphs: Sequence[Sequence[dict[str, Any]]], company: str, name: str) -> str:
    """The body between a greeting and a signature. Code adds both, so the model never learns the name."""
    body = [" ".join(sentence["text"] for sentence in paragraph) for paragraph in paragraphs]
    greeting = f"Dear {company} team," if company else "Dear hiring team,"
    return "\n\n".join([greeting, *body, f"Kind regards,\n{name}".strip()])
