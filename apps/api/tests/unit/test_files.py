import csv
import io
from datetime import UTC, date, datetime

import pytest

from app.core.calendar import CalendarEntry, write_calendar
from app.core.tables import parse_date, read_csv, safe_cell, write_csv
from app.services.import_export import guess_mapping

NOW = datetime(2027, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize("cell", ["=1+1", "+1", "-1", "@SUM(A1)", "  =1", "\t=1", "\r=1"])
def test_formula_cells_become_text(cell: str) -> None:
    assert safe_cell(cell) == f"'{cell}"


def test_normal_cells_survive_a_round_trip() -> None:
    text = write_csv(["a", "b"], [['say "hi", ok', "line\nbreak"], [None, "नमस्ते"]])
    assert list(csv.reader(io.StringIO(text.removeprefix("\ufeff"))))[1:] == [
        ['say "hi", ok', "line\nbreak"],
        ["", "नमस्ते"],
    ]


def test_semicolons_and_blank_rows() -> None:
    assert read_csv("\ufeffRole;Company\n\nDev;Acorn\n;\n") == (["Role", "Company"], [["Dev", "Acorn"]])
    with pytest.raises(ValueError, match="header"):
        read_csv("\n\n")


@pytest.mark.parametrize(
    ("text", "day_first", "expected"),
    [
        ("2026-11-03", True, date(2026, 11, 3)),
        ("2026-11-03T10:15:00Z", True, date(2026, 11, 3)),
        ("03/11/2026", True, date(2026, 11, 3)),
        ("11/03/2026", False, date(2026, 11, 3)),
        ("3 Nov 2026", True, date(2026, 11, 3)),
        ("November 3, 2026", False, date(2026, 11, 3)),
    ],
)
def test_mixed_date_styles(text: str, day_first: bool, expected: date) -> None:
    assert parse_date(text, day_first=day_first) == expected


def test_impossible_dates_are_refused() -> None:
    with pytest.raises(ValueError, match="not a date"):
        parse_date("31/31/2026", day_first=True)


def test_columns_are_matched_by_common_names() -> None:
    assert guess_mapping(["Company Name", "Job_Title", "Date Applied", "Mood"]) == {
        "title": 1,
        "company": 0,
        "applied_at": 2,
    }


def test_calendar_lines_are_escaped_and_folded() -> None:
    entry = CalendarEntry("1", "Tech, round; " + "é" * 60 + "\r\nEND:VCALENDAR", NOW, None)
    text = write_calendar("My tracker; 2030", [entry], NOW)
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    unfolded = text.replace("\r\n ", "")
    assert "SUMMARY:Tech\\, round\\; " in unfolded and "\\nEND:VCALENDAR" in unfolded
    assert unfolded.count("\r\nEND:VCALENDAR") == 1
    assert "DTEND:20270101T003000Z" in text
    assert "X-WR-CALNAME:My tracker\\; 2030\r\n" in text and "JobPilot" not in text
