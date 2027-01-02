from datetime import UTC, date, datetime, time

import pytest

from app.core.when import at, find_days, find_minutes, find_times, find_zone

TODAY = date(2027, 1, 2)  # a Saturday


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("on 2027-01-12 at 15:00", [date(2027, 1, 12)]),
        ("on Tuesday, 12 January at 3 pm", [date(2027, 1, 12)]),
        ("January 12th, 2027", [date(2027, 1, 12)]),
        ("Jan 12 at 10am", [date(2027, 1, 12)]),
        ("the 5th of March", [date(2027, 3, 5)]),
        ("am 12. Januar 2027 um 15 Uhr", [date(2027, 1, 12)]),
        ("12 जनवरी 2027 को", [date(2027, 1, 12)]),
        ("am 12.01.2027", [date(2027, 1, 12)]),
        ("on 25/01/2027", [date(2027, 1, 25)]),
        ("on 01/25/27", [date(2027, 1, 25)]),
        ("between 11 January and 14 January", [date(2027, 1, 11), date(2027, 1, 14)]),
        ("You may 5 times ask", []),
        ("31 February", []),
        ("version 3.10.2027 of 45 things, call 12-34-56-78", [date(2027, 10, 3)]),
        ("May 5 at 10:30", [date(2027, 5, 5)]),
        ("no date here", []),
    ],
)
def test_dates_are_found(text: str, found: list[date]) -> None:
    assert [day.value for day in find_days(text, TODAY)] == found


def test_a_date_without_a_year_is_the_next_one() -> None:
    assert [day.value for day in find_days("12 December", TODAY)] == [date(2026, 12, 12)], "within the last 30 days"
    assert [day.value for day in find_days("1 December", TODAY)] == [date(2027, 12, 1)]


def test_an_unclear_date_gives_both_readings_with_a_doubt() -> None:
    days = find_days("on 01/02/2027", TODAY)
    assert [day.value for day in days] == [date(2027, 2, 1), date(2027, 1, 2)]
    assert all("two ways" in day.doubt for day in days)


def test_a_wrong_weekday_is_noticed() -> None:
    (day,) = find_days("on Monday, 12 January 2027", TODAY)
    assert "is a Tuesday" in day.doubt


def test_relative_days_count_from_today_and_are_marked() -> None:
    (day,) = find_days("Can you talk tomorrow at 10:00?", TODAY)
    assert day.value == date(2027, 1, 3) and "counted from today" in day.doubt
    (day,) = find_days("next Tuesday works", TODAY)
    assert day.value == date(2027, 1, 5)
    (day,) = find_days("See you on Saturday", TODAY)
    assert day.value == date(2027, 1, 9), "the day itself has begun, so the next one is meant"


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("at 3 pm", [time(15)]),
        ("at 3:30 p.m. IST", [time(15, 30)]),
        ("15:00 - 16:00 CET", [time(15), time(16)]),
        ("3-4 pm", [time(15), time(16)]),
        ("11-12 pm", [time(11), time(12)]),
        ("10:30 to 11:15 am", [time(10, 30), time(11, 15)]),
        ("um 15.30 Uhr", [time(15, 30)]),
        ("at 12 am and 12 pm", [time(0), time(12)]),
        ("at noon", [time(12)]),
        ("on 12 January at 15.00 CET", [time(15)]),
        ("9.30 IST, or at 10.15 if that suits you", [time(9, 30), time(10, 15)]),
        ("at 15.00 EUR, at 15.00 per hour, at 12.50/h and at 2.50 lakh", []),
        ("version 3.10 and 1.30 hours", []),
        ("pay of 12.50 and 25:99 or 14 pm", []),
    ],
)
def test_times_are_found(text: str, found: list[time]) -> None:
    assert [clock.value for clock in find_times(text)] == found


def test_zones() -> None:
    home = "Asia/Kolkata"
    for text, name in {
        "3 pm IST": "Asia/Kolkata",
        "15:00 CET": "Europe/Berlin",
        "10 am Eastern time": "America/New_York",
        "9:00 (Europe/Madrid)": "Europe/Madrid",
    }.items():
        found = find_zone(text, home)
        assert found and found.name == name, text
    irish = find_zone("3 pm IST", "Europe/Dublin")
    assert irish and irish.name == "Europe/Dublin"
    assert find_zone("das ist gut", home) is None
    shifted = find_zone("10:00 GMT+5:30", home)
    assert shifted and at(date(2027, 1, 12), time(10), shifted.info) == datetime(2027, 1, 12, 4, 30, tzinfo=UTC)


def test_lengths() -> None:
    assert find_minutes("a 45-minute call, then 1 hour, half an hour and two hours") == [45, 60, 30, 120]
    assert find_minutes("in 3 minutes, soon") == []
