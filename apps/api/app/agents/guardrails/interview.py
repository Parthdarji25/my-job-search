"""Decides what is a recorded question and what is only a suggestion, and checks every example against the resume."""

import re
from collections.abc import Sequence
from typing import Any

from app.agents.guardrails.facts import ResumeFacts, about_the_person, only_a_plan, to_confirm, unproven
from app.agents.guardrails.output import tidy
from app.agents.schemas.interview import InterviewPack, Outline, SpokenAnswer
from app.agents.state import AskedQuestion
from app.core.skills import find_skills
from app.core.text import normalize
from app.schemas.agents import OutlinePart, PackItem

MOST_QUESTIONS, MOST_OUTLINES = 8, 4
PARTS = ("situation", "task", "action", "result")
TOPIC = re.compile(r"[^\W\d_][\w+#./&' -]*")


def _outline(draft: Outline | None, facts: ResumeFacts, wishes: Sequence[str]) -> list[OutlinePart]:
    """All four parts, or nothing: a story with a hole would invite the person to fill it with an invention."""
    found = []
    for name in PARTS if draft else ():
        line = getattr(draft, name)
        text, sources = tidy(line.text, 300, known=facts.text), facts.known(line.sources)
        if not text or not sources or unproven(text, sources, facts, wishes=wishes):
            return []
        words = to_confirm(text, facts.cited(sources), resume=facts.text)
        proof = [facts.lines[source].text for source in sources]
        found.append(OutlinePart(part=name, text=text, proof=proof, to_confirm=words))
    return found


# region: label
def check_pack(
    draft: InterviewPack,
    asked: Sequence[AskedQuestion],
    facts: ResumeFacts,
    wishes: Sequence[str] = (),
    names: str = "",
) -> list[PackItem]:
    """Label every question in code. Only the person's own records can say "you were asked this".

    A recorded question comes back in the recorded words, whatever the model made of them. `wishes` are the skills of
    the job, which an outline may name only when the resume does. `names` holds the company and the title.
    """
    by_id = {row["id"]: row for row in asked}
    by_words = {normalize(row["question"]): row for row in asked}
    found: dict[str, PackItem] = {}
    outlines = 0
    for item in draft.questions[: 2 * MOST_QUESTIONS]:
        question = tidy(item.question, 300, known=names)
        record = by_words.get(normalize(question)) or by_id.get(item.asked_id or "")
        text = record["question"] if record else question
        if not text or normalize(text) in found:
            continue
        outline = _outline(item.outline, facts, wishes) if outlines < MOST_OUTLINES else []
        outlines += bool(outline)
        found[normalize(text)] = PackItem(
            asked=record is not None, question=text, why=tidy(item.why, 200, known=names), outline=outline
        )
    return list(found.values())[:MOST_QUESTIONS]


# endregion: label


def check_answer(
    draft: SpokenAnswer, facts: ResumeFacts, own_words: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The sentences that the resume or the person's own answer proves, and those that nothing proves."""
    kept, removed = [], []
    for sentence in draft.sentences[:10]:
        text = tidy(sentence.text, 400, known=f"{own_words}\n{facts.text}")
        if not text:
            continue
        # Naming a source that does not exist, such as an answer they never wrote, neither proves nor spoils a sentence.
        cited = facts.known(sentence.sources)
        own = ["answer"] if own_words and "answer" in sentence.sources else []
        reasons = unproven(text, [*cited, *own], facts, own_words=own_words, general=True)
        if reasons:
            removed.append({"text": text, "reasons": reasons})
            continue
        # A sentence that explains something, or says what they would do, claims nothing that they did.
        claim = (cited or own or about_the_person(text)) and not only_a_plan(text)
        words = to_confirm(text, f"{facts.cited(cited)}\n{own_words}", resume=facts.text) if claim else []
        kept.append({"text": text, "proof": [facts.lines[line].text for line in cited], "to_confirm": words})
    return kept, removed


def check_topic(topic: str, known: Sequence[str]) -> str | None:
    """A short name in the spelling the person already uses, or None when it is not a topic."""
    name = tidy(topic, 60).strip(" .\"'")
    if not TOPIC.fullmatch(name) or len(name) > 40 or len(name.split()) > 4:
        return None
    return next((own for own in known if own.casefold() == name.casefold()), name)


def topic_by_rules(question: str, known: Sequence[str]) -> str | None:
    """The topic without AI: one the person uses and the question names, or the first skill in it."""
    plain = f" {normalize(question)} "
    used = next((own for own in known if f" {normalize(own)} " in plain), None)
    return used or next(iter(find_skills(question)), None)
