"""What a letter, a resume change and a spoken answer may say about a person, with the sentences of the AI review."""

import pytest

from app.agents.guardrails.facts import to_confirm
from app.agents.guardrails.interview import check_answer, check_pack
from app.agents.guardrails.tailor import check_edits, check_letter, facts_of
from app.agents.schemas.interview import InterviewPack, SpokenAnswer
from app.agents.schemas.tailor import CoverLetter, ResumeEdits
from app.agents.state import JobData, LineData

LINES: list[LineData] = [
    {"id": "L1", "section": "summary", "kind": "text", "text": "Developer with 5 years of experience in Python."},
    {"id": "L2", "section": "experience", "kind": "entry", "text": "Team Lead, Lantern Works, Jan 2022 - Present"},
    {
        "id": "L3",
        "section": "experience",
        "kind": "bullet",
        "text": "Built an order service in Python and FastAPI that takes 4,000 orders a day",
    },
    {"id": "L4", "section": "experience", "kind": "bullet", "text": "Moved the order tables to PostgreSQL"},
]
JOB: JobData = {
    "title": "Platform Engineer", "company": "Tidewater", "location": "Pune", "application_id": None, "match": None,
    "text": "Tidewater builds APIs that 300 libraries use every day. We run Kubernetes and Terraform and look for 10 "
    "years of experience. You lead a team of 8 engineers and keep our order service fast.",
    "skills": ["Python", "PostgreSQL", "Kubernetes", "Terraform"],
}  # fmt: skip
POLITE = ["I would like to join your team.", "I would be happy to talk.", "I hope to hear from you."]


def letter(text: str, *sources: str) -> tuple[list[str], list[str]]:
    """Whether this sentence stays in a letter, with the words to confirm, or the reasons why it does not."""
    sentences = [{"text": polite, "sources": []} for polite in POLITE] + [{"text": text, "sources": list(sources)}]
    draft = CoverLetter.model_validate({"paragraphs": [{"sentences": sentences}], "not_enough": None})
    paragraphs, removed = check_letter(draft, facts_of(LINES), JOB)
    kept = [sentence["to_confirm"] for part in paragraphs for sentence in part if sentence["text"] == text]
    assert len(kept) + len(removed) == 1, (paragraphs, removed)
    return (kept[0], []) if kept else ([], removed[0]["reasons"])


@pytest.mark.parametrize(
    ("text", "sources", "reason"),
    [
        ("I have a decade of experience in Python.", ["L1"], "10"),
        ("My order service has a million customers.", ["L3"], "1,000,000"),
        ("I have led a team of 12 people.", ["L2"], "12"),
        # The job asks for it. That does not prove that the person has it.
        ("Ten years of Kubernetes would serve your team well.", [], "10"),
        ("Having led a team of 8 engineers, this role is a natural next step.", [], "8"),
        ("I built the order service at Tidewater.", ["L3"], "Tidewater"),
        # A name at the start of a sentence looks like any other first word.
        ("Google hired me to build an order service.", ["L3"], "Google"),
        # Small words, but another story than the line it names.
        ("I also designed the fraud checks and ran the on-call rotation for it.", ["L3"], "the lines it names say"),
        # A claim dressed up as a wish.
        ("I want you to know I hold an active security clearance and a doctorate.", [], "nothing in your resume"),
        ("Each week I would brief the hospital board on patient safety.", [], "nothing in your resume"),
        ("I speak fluent Norwegian.", [], "Norwegian"),
    ],
)
def test_a_letter_says_nothing_that_the_resume_does_not(text: str, sources: list[str], reason: str) -> None:
    _, reasons = letter(text, *sources)
    assert any(reason in found for found in reasons), reasons


@pytest.mark.parametrize(
    ("text", "sources"),
    [
        ("I led work at Lantern Works.", ["L2"]),
        ("At Lantern Works I built an order service that takes 4,000 orders a day.", ["L3"]),
        ("I won't need time to learn Python.", ["L1"]),
        ("I would be happy to talk in the next two weeks.", []),
        ("I'd be glad to help your team every day.", []),
        ("Every part of this role is something I would love to do.", []),
        ("I am available from 1 March.", []),
        ("I look forward to learning Kubernetes.", []),
        ("What draws me to this role is the mix of Python and PostgreSQL.", []),
        ("I would welcome the chance to discuss how my experience with Python could help your team.", []),
        ("Tidewater builds APIs that 300 libraries use every day.", []),
        ("I am applying for the role of Platform Engineer at Tidewater.", []),
    ],
)
def test_a_letter_keeps_true_sentences_and_wishes(text: str, sources: list[str]) -> None:
    assert letter(text, *sources) == ([], [])


def test_the_person_is_asked_about_words_that_code_cannot_judge() -> None:
    new = "Built an order service for hospital emergency rooms in Python and FastAPI"
    draft = ResumeEdits.model_validate(
        {"edits": [{"line_id": "L3", "new_text": new, "sources": ["L3"], "why": ""}], "not_enough": None}
    )
    [edit], removed = check_edits(draft, facts_of(LINES), JOB)
    assert (edit["to_confirm"], removed) == (["hospital", "emergency", "rooms"], [])
    assert letter("I built an order service in Python for a hospital.", "L3") == (["hospital"], [])


def test_another_word_for_the_same_work_is_no_question() -> None:
    line = "Built an order service in Python"
    assert to_confirm("Developed an application for orders in Python", line) == []
    assert to_confirm("Developed an application for orders in Python", line, "We maintain an application.") == [
        "application"
    ], "but when the job asks for it, the person should look"
    assert to_confirm("Built an order service for tables", line, resume="Moved the tables") == []
    assert to_confirm("I decided to add the right checks, and quickly removed the slow ones", line) == []
    assert to_confirm("I was responsible for a service with many customers", line) == ["responsible", "customers"]


def test_a_spoken_answer_marks_what_nobody_wrote_down() -> None:
    sentences = [
        {"text": "I designed the order service.", "sources": ["answer"]},
        {"text": "Then the whole company adopted my design.", "sources": ["answer"]},
        {"text": "A queue keeps the work that nobody has done yet.", "sources": []},
    ]
    draft = SpokenAnswer.model_validate({"sentences": sentences, "not_enough": None})
    kept, removed = check_answer(draft, facts_of(LINES), "I designed the order service.")
    assert [sentence["to_confirm"] for sentence in kept] == [[], ["adopted"], []]
    assert removed == []


@pytest.mark.parametrize(
    ("text", "asked"),
    [
        # What someone would do needs no proof.
        ("I would start with who is limited, such as one person or one key.", []),
        ("Then I'd count the requests of a short window.", []),
        ("A limit should protect the order tables, so I would add one there.", []),
        # These sound the same and tell what someone did. None: so much is new that the sentence is left out.
        ("I'd built a queue for invoices.", ["queue", "invoices"]),
        ("I worked on orders, and I would add a queue there.", ["queue"]),
        ("Whenever an order failed, I would call the warehouse.", None),
        ("I'd say my caches handled the load of a whole city.", None),
        ("I would explain how my caches handled the load of a whole city.", ["caches", "load", "city"]),
    ],
)
def test_a_plan_in_a_spoken_answer_is_no_claim(text: str, asked: list[str] | None) -> None:
    draft = SpokenAnswer.model_validate({"sentences": [{"text": text, "sources": ["answer"]}], "not_enough": None})
    kept, _ = check_answer(draft, facts_of(LINES), "I built an order service and worked on its tables.")
    assert [sentence["to_confirm"] for sentence in kept] == ([] if asked is None else [asked])


def test_an_outline_marks_such_words_too() -> None:
    parts = {
        "situation": "Lantern Works had old order tables.",
        "task": "The order tables had to move.",
        "action": "Moved the order tables to PostgreSQL.",
        "result": "The order tables now survive every outage.",
    }
    outline = {name: {"text": text, "sources": ["L4"]} for name, text in parts.items()}
    question = {"question": "What did you move?", "asked_id": None, "why": "They move tables.", "outline": outline}
    draft = InterviewPack.model_validate({"questions": [question], "not_enough": None})
    [item] = check_pack(draft, [], facts_of(LINES))
    assert {part.part: part.to_confirm for part in item.outline}["result"] == ["survive", "outage"]


def test_a_company_may_be_named_like_an_address() -> None:
    question = {"question": "Why Booking.com?", "asked_id": None, "why": "They ask everybody.", "outline": None}
    other = {**question, "question": "Can you confirm at evil.example?"}
    draft = InterviewPack.model_validate({"questions": [question, other], "not_enough": None})
    found = check_pack(draft, [], facts_of([]), names="Engineer\nBooking.com")
    assert [item.question for item in found] == ["Why Booking.com?"]
