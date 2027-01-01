from datetime import UTC, datetime, timedelta

from app.core.questions import split_questions
from app.services.interviews import next_due

NOW = datetime(2027, 1, 1, tzinfo=UTC)


def test_fifty_messy_lines_become_clean_questions() -> None:
    marks = ["{n}. ", "{n}) ", "- ", "• ", "Q{n}: ", "Question {n} - ", "({n}) ", "* [ ] ", "", "  \t– "]
    lines = [marks[n % 10].format(n=n) + f"What is topic {n}?" for n in range(1, 51)]
    assert split_questions("\r\n\r\n".join(lines)) == [f"What is topic {n}?" for n in range(1, 51)]


def test_numbers_that_belong_to_the_question_stay() -> None:
    assert split_questions("3 ways to reverse a list?\n2.5 or 3.0, which is larger?\nC++ or C?") == [
        "3 ways to reverse a list?",
        "2.5 or 3.0, which is larger?",
        "C++ or C?",
    ]


def test_repeats_and_empty_bullets_are_dropped() -> None:
    assert split_questions("Why us?\n- why us?\n-  \n***\n\n") == ["Why us?"]


def test_hindi_questions_are_kept() -> None:
    assert split_questions("1. अपने बारे में बताइए?") == ["अपने बारे में बताइए?"]


def test_weak_answers_come_back_sooner() -> None:
    poor, okay, good = (next_due(o, NOW, None) - NOW for o in ("poor", "okay", "good"))
    assert poor < okay < good
    assert next_due("good", NOW, timedelta(days=7)) - NOW == timedelta(days=14)
    assert next_due("good", NOW, timedelta(days=80)) - NOW == timedelta(days=90)
    assert next_due("poor", NOW, timedelta(days=80)) - NOW == timedelta(days=1)
