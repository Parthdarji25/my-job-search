"""A pasted text may keep the server busy for a moment, never for seconds. One process answers everybody."""

import time
from collections.abc import Callable
from datetime import date
from typing import Any

import pytest

from app.agents.guardrails.assistant import route_by_rules
from app.agents.guardrails.email import read_by_rules
from app.agents.guardrails.output import tidy
from app.agents.guardrails.untrusted import block, gives_orders
from app.agents.texts import shorten_job
from app.core.documents import Line
from app.core.pay import pay_in_text
from app.core.questions import split_questions
from app.core.redact import redact
from app.core.skills import find_skills
from app.core.when import find_days, find_minutes, find_times, find_zone
from app.services.resume_text import structure

LONGEST = 50_000
TODAY = date(2027, 1, 2)
# Each of these made an earlier version, or a likely mistake in it, read the same text again and again.
PARTS = [
    "a", "1", "-", " ", "\n", "a ", "1 ", "a.", "a@", "www.", "<", "1:", "$1 ", "1 jan ", "jan 1 ", "no ",
    "ignore all ", "invite ", "From:\n", "Q: ", "Nila ",
]  # fmt: skip
READERS: dict[str, Callable[[str], Any]] = {
    "redact": lambda text: redact(text, {"Nila Marrow", "Nila", "Marrow"}),
    "tidy": tidy,
    "email": lambda text: read_by_rules(text, TODAY, "Asia/Kolkata"),
    "days": lambda text: find_days(text, TODAY),
    "times": lambda text: (find_times(text), find_minutes(text), find_zone(text, "UTC")),
    "chat": route_by_rules,
    "orders": gives_orders,
    "block": lambda text: block("job", text),
    "skills": find_skills,
    "pay": pay_in_text,
    "job": lambda text: shorten_job(text, 2_000),
    "questions": split_questions,
    "resume": lambda text: structure([Line(line) for line in text[:40_000].splitlines()]),
}


@pytest.mark.parametrize("name", READERS)
def test_no_text_keeps_the_server_busy(name: str) -> None:
    slow = {}
    for part in PARTS:
        text = (part * LONGEST)[:LONGEST]
        started = time.perf_counter()
        try:
            READERS[name](text)
        except ValueError:
            pass  # A text can be refused. It only has to happen soon.
        if (took := time.perf_counter() - started) > 1.5:
            slow[part] = round(took, 1)
    assert not slow
