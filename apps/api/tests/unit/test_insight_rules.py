"""The rules behind the numbers of the Insights page."""

import uuid
from collections import Counter
from datetime import UTC, date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from app.schemas.insights import TopicResults
from app.services.insights import MAX_ROWS, Stay, days_between, largest, middle, resume_group, stays, weakness

APPLIED = date(2026, 11, 3)


def line(kind: str, to_stage: str | None, day: int, hour: int = 12) -> SimpleNamespace:
    return SimpleNamespace(kind=kind, to_stage=to_stage, created_at=datetime(2026, 11, day, hour, tzinfo=UTC))


def moved(to_stage: str, day: int) -> SimpleNamespace:
    return line("stage_changed", to_stage, day)


def undone(day: int) -> SimpleNamespace:
    return line("stage_undone", None, day)


def walk(stage: str, *events: SimpleNamespace, applied: date | None = APPLIED) -> list[tuple[str, int | None]]:
    """The stages with the day of November on which each began."""
    return [(s, since.day if since else None) for s, since in stays(events, stage, applied, UTC)]


def test_every_move_starts_a_stage_and_applied_starts_on_the_day_the_person_gave() -> None:
    history = [line("created", "saved", 1), moved("applied", 5), moved("screening", 9), moved("rejected", 20)]
    assert walk("rejected", *history) == [("saved", 1), ("applied", 3), ("screening", 9), ("rejected", 20)]


def test_an_undone_move_never_happened() -> None:
    history = [line("created", "saved", 1), moved("applied", 3), moved("interview", 8), undone(8)]
    assert walk("applied", *history) == [("saved", 1), ("applied", 3)]
    assert walk("offer", *history, moved("offer", 12)) == [("saved", 1), ("applied", 3), ("offer", 12)]


def test_an_undone_correction_brings_the_old_stage_back_with_its_first_day() -> None:
    history = [line("created", "applied", 3), moved("interview", 8), moved("applied", 9), undone(9)]
    assert walk("interview", *history) == [("applied", 3), ("interview", 8)]


def test_a_move_backwards_corrects_an_earlier_one() -> None:
    history = [line("created", "applied", 3), moved("screening", 6), moved("offer", 8), moved("screening", 9)]
    assert walk("screening", *history) == [("applied", 3), ("screening", 6)]
    assert walk("saved", *history, moved("saved", 10), applied=None) == [("saved", 10)]


def test_a_company_that_changes_its_mind_takes_the_rejection_back() -> None:
    history = [line("created", "applied", 3), moved("interview", 8), moved("rejected", 10), moved("offer", 15)]
    assert walk("offer", *history) == [("applied", 3), ("interview", 8), ("offer", 15)]
    assert walk("withdrawn", *history[:3], moved("withdrawn", 15)) == [
        ("applied", 3), ("interview", 8), ("withdrawn", 15),
    ]  # fmt: skip


@pytest.mark.parametrize("kind", ["created", "imported"])
def test_a_job_added_in_a_later_stage_has_no_known_first_day_there(kind: str) -> None:
    assert walk("interview", line(kind, "interview", 20)) == [("applied", 3), ("interview", None)]
    assert walk("applied", line(kind, "applied", 20)) == [("applied", 3)]
    assert walk("rejected", line(kind, "rejected", 20)) == [("applied", 3), ("rejected", None)]


def test_a_skipped_applied_stage_lasted_from_the_given_day_to_the_move() -> None:
    history = [line("created", "saved", 1), moved("interview", 20)]
    assert walk("interview", *history) == [("saved", 1), ("applied", 3), ("interview", 20)]


def test_an_application_without_history_still_has_a_stage() -> None:
    assert walk("offer") == [("applied", 3), ("offer", None)]
    assert walk("saved", applied=None) == [("saved", None)]


def test_days_are_those_of_the_persons_timezone() -> None:
    late = [line("created", "saved", 1, 20)]
    assert stays(late, "saved", None, ZoneInfo("Asia/Kolkata")) == [Stay("saved", date(2026, 11, 2))]
    assert stays(late, "saved", None, ZoneInfo("America/New_York")) == [Stay("saved", date(2026, 11, 1))]


def test_days_need_two_known_dates_in_the_right_order() -> None:
    assert days_between(date(2026, 11, 3), date(2026, 11, 3)) == 0
    assert days_between(date(2026, 10, 30), date(2026, 11, 3)) == 4
    assert days_between(None, APPLIED) is None and days_between(APPLIED, None) is None
    # The job was applied to first and added here later.
    assert days_between(date(2026, 11, 5), APPLIED) is None


def test_the_middle_value_ignores_what_is_unknown() -> None:
    assert middle([3, None, 90, 5]) == (3, 5.0)
    assert middle([2, 5]) == (2, 3.5)
    assert middle([None]) == (0, None) and middle([]) == (0, None)


def test_small_groups_are_added_up_only_when_there_are_several() -> None:
    def groups(size: int) -> dict[int, Counter[str]]:
        return {n: Counter(applied=100 - n, answered=1) for n in range(size)}

    top, _, combined = largest(groups(MAX_ROWS + 1))
    assert len(top) == MAX_ROWS + 1 and combined == 0
    top, rest, combined = largest(groups(MAX_ROWS + 2))
    assert [key for key, _ in top] == list(range(MAX_ROWS)) and combined == 2
    assert rest == Counter(applied=100 - MAX_ROWS + 100 - MAX_ROWS - 1, answered=2)


def test_a_tailored_resume_belongs_to_the_one_it_was_made_from() -> None:
    main, first, second, orphan = (uuid.uuid4() for _ in range(4))
    versions = {
        main: SimpleNamespace(origin="upload", based_on_id=None),
        first: SimpleNamespace(origin="tailored", based_on_id=main),
        second: SimpleNamespace(origin="tailored", based_on_id=first),
        orphan: SimpleNamespace(origin="tailored", based_on_id=None),
    }
    assert resume_group(main, versions) == (main, False)
    assert resume_group(first, versions) == resume_group(second, versions) == (main, True)
    assert resume_group(orphan, versions) == (None, True)
    assert resume_group(None, versions) == (None, False)


def test_a_topic_is_weak_by_the_share_of_answers_that_went_badly() -> None:
    def topic(good: int, okay: int, poor: int) -> float:
        return weakness(TopicResults(topic="SQL", asked=20, good=good, okay=okay, poor=poor))

    assert topic(0, 0, 3) == 1 and topic(1, 0, 1) == 0.5 and topic(0, 2, 0) == 0.5
    assert topic(5, 0, 0) == 0 and topic(0, 0, 0) == 0
