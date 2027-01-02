"""Finds the dates and times that a text states, so code can confirm what a model says it has read."""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo

MONTHS = (
    "january jan januar जनवरी", "february feb februar फरवरी फ़रवरी", "march mar märz मार्च", "april apr अप्रैल",
    "may mai मई", "june jun juni जून", "july jul juli जुलाई", "august aug अगस्त", "september sept sep सितंबर सितम्बर",
    "october oct oktober अक्टूबर अक्तूबर", "november nov नवंबर नवम्बर", "december dec dezember दिसंबर दिसम्बर",
)  # fmt: skip
MONTH = {name: number for number, names in enumerate(MONTHS, 1) for name in names.split()}
DAYS = ("monday mon", "tuesday tue tues", "wednesday wed", "thursday thu thur thurs", "friday fri", "saturday sat",
        "sunday sun")  # fmt: skip
WEEKDAY = {name: number for number, names in enumerate(DAYS) for name in names.split()}

_month = "|".join(sorted(MONTH, key=len, reverse=True))
_weekday = "|".join(sorted(WEEKDAY, key=len, reverse=True))
_year = r"(?:,?\s+(20\d\d)|,?\s*'(\d\d))?"
ISO = re.compile(r"(?<!\d)(20\d\d)-(\d\d?)-(\d\d?)(?!\d)")
DAY_MONTH = re.compile(rf"(?<!\d)(\d\d?)(?:st|nd|rd|th)?\.?(?:\s+of)?\s+({_month})(?!\w)\.?{_year}", re.I)
MONTH_DAY = re.compile(rf"(?<!\w)({_month})\.?\s+(\d\d?)(?:st|nd|rd|th)?(?![\d:])(?!\s*(?:am|pm)\b){_year}", re.I)
DIGITS = re.compile(r"(?<![\d/.-])(\d\d?)([/.-])(\d\d?)\2(20\d\d|\d\d)(?![\d/-])")
RELATIVE = re.compile(
    rf"\b(day after tomorrow|tomorrow|today|(?:next|this|on|coming)\s+(?:{_weekday})"
    rf"|(?:{_weekday})(?=[,\s]+(?:at\s+)?\d))\b",
    re.I,
)
NAMED_DAY = re.compile(rf"(?<!\w)({_weekday})(?!\w)", re.I)

CLOCK = re.compile(r"(?<![\d:.,/-])(\d\d?):(\d\d)(?![\d:])\s*([ap]\.?m\b\.?)?", re.I)
SHORT_CLOCK = re.compile(r"(?<![\d:.,/])(\d\d?)(?:\.(\d\d))?\s*([ap]\.?m\b\.?|uhr\b)", re.I)
# "15.00 CET" and "at 15.00" are times. "At 15.00 per hour" and "at 15.00 EUR" are pay.
ZONE_CLOCK = re.compile(r"(?<![\d:.,/-])(\d\d?)\.([0-5]\d)()(?=\s*(?:GMT|UTC|[A-Z]{1,4}T)\b)")
AT_CLOCK = re.compile(
    r"\b(?:at|um) (\d\d?)\.([0-5]\d)()(?![\d.,]*\d)"
    r"(?!\s*(?:[$\u20ac\u00a3\u20b9%/]|(?:per|an?|eur|usd|gbp|inr|euros?|dollars?|pounds?|rupees|lakhs?|lpa|million|k)\b))",
    re.I,
)
HOURS_TO = re.compile(r"(?<![\d:.,/-])(\d\d?)(?::(\d\d))?\s*(?:-|\u2013|to)\s*(\d\d?)(?::(\d\d))?\s*([ap])\.?m\b", re.I)
MINUTES = re.compile(r"(?<![\d.,])(\d{1,3})[\s-]*(min(?:ute)?s?|h(?:ou)?rs?)\b|\b(an|one|two|half an) hours?\b", re.I)

ZONES = {
    "IST": "Asia/Kolkata", "CET": "Europe/Berlin", "CEST": "Europe/Berlin", "GMT": "UTC", "UTC": "UTC",
    "BST": "Europe/London", "WET": "Europe/Lisbon", "WEST": "Europe/Lisbon", "EET": "Europe/Helsinki",
    "EEST": "Europe/Helsinki", "EST": "America/New_York", "EDT": "America/New_York", "ET": "America/New_York",
    "CST": "America/Chicago", "CDT": "America/Chicago", "CT": "America/Chicago", "MST": "America/Denver",
    "MDT": "America/Denver", "MT": "America/Denver", "PST": "America/Los_Angeles", "PDT": "America/Los_Angeles",
    "PT": "America/Los_Angeles", "SGT": "Asia/Singapore", "HKT": "Asia/Hong_Kong", "JST": "Asia/Tokyo",
    "AEST": "Australia/Sydney", "AEDT": "Australia/Sydney", "GST": "Asia/Dubai",
}  # fmt: skip
ZONE_WORDS = {
    "india": "Asia/Kolkata", "indian standard": "Asia/Kolkata", "berlin": "Europe/Berlin", "german": "Europe/Berlin",
    "central european": "Europe/Berlin", "london": "Europe/London", "uk": "Europe/London",
    "eastern": "America/New_York", "new york": "America/New_York", "central": "America/Chicago",
    "pacific": "America/Los_Angeles", "san francisco": "America/Los_Angeles",
    "singapore": "Asia/Singapore", "dubai": "Asia/Dubai",
}  # fmt: skip
# Capital letters only, because "ist" and "et" are words in other languages.
ZONE = re.compile(rf"(?<![A-Za-z])({'|'.join(ZONES)})(?![A-Za-z+-])")
OFFSET = re.compile(r"\b(?:GMT|UTC)\s*([+\u2212-])\s*(\d\d?)(?::?(\d\d))?\b")
ZONE_NAME = re.compile(rf"\b({'|'.join(ZONE_WORDS)}) time\b", re.I)
IANA = re.compile(r"\b(?:Africa|America|Asia|Atlantic|Australia|Europe|Pacific)/[A-Z][A-Za-z_]+\b")


@dataclass(frozen=True)
class Day:
    """A date in a text. `doubt` says why a person should look at it again."""

    value: date
    place: int
    doubt: str = ""


@dataclass(frozen=True)
class Clock:
    value: time
    place: int


@dataclass(frozen=True)
class Zone:
    """An IANA name, or only a distance from UTC such as "GMT+2"."""

    info: tzinfo
    name: str | None


def _near(month: int, day: int, today: date) -> date | None:
    """A date without a year is the next one, or one of the last 30 days."""
    for year in (today.year - 1, today.year, today.year + 1):
        found = _date(year, month, day)
        if found and found >= today - timedelta(days=30):
            return found
    return None


def _date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _year_of(*parts: str | None) -> int | None:
    year = next((part for part in parts if part), None)
    return (int(year) + 2000 if len(year) == 2 else int(year)) if year else None


def find_days(text: str, today: date) -> list[Day]:
    """Every date the text names, in order. A date that can be read in two ways gives both."""
    found: list[Day] = []

    def add(value: date | None, match: re.Match[str], doubt: str = "") -> None:
        if value is None:
            return
        # "Tuesday, 12 January": the two must agree, or one of them is a mistake.
        around = text[max(0, match.start() - 14) : match.start()]
        named = NAMED_DAY.search(around)
        if named and WEEKDAY[named[1].lower()] != value.weekday() and not doubt:
            doubt = f"The text says {named[1]}, but {value:%d %B %Y} is a {value:%A}."
        found.append(Day(value, match.start(), doubt))

    def by_name(match: re.Match[str], day: str, month: str, *year: str | None) -> None:
        # "may" in the middle of a sentence is a verb.
        if month != "may":
            number, known = MONTH[month.lower()], _year_of(*year)
            add(_date(known, number, int(day)) if known else _near(number, int(day), today), match)

    for match in ISO.finditer(text):
        add(_date(int(match[1]), int(match[2]), int(match[3])), match)
    for match in DAY_MONTH.finditer(text):
        by_name(match, match[1], match[2], match[3], match[4])
    places = {day.place for day in found}
    for match in MONTH_DAY.finditer(text):
        # In "12 March 14:00" the 14 is no day, and "12 March" was found already.
        if places.isdisjoint(range(match.start() - 11, match.start() + 1)):
            by_name(match, match[2], match[1], match[3], match[4])
    for match in DIGITS.finditer(text):
        first, second, year = int(match[1]), int(match[3]), _year_of(match[4])
        day_first, month_first = _date(year or 0, second, first), _date(year or 0, first, second)
        twice = match[2] == "/" and day_first and month_first and day_first != month_first
        doubt = f"{match[0]} can be read in two ways. Check the day and the month." if twice else ""
        add(day_first, match, doubt)
        if twice or day_first is None:
            add(month_first, match, doubt)
    if not found:
        for match in RELATIVE.finditer(text):
            words = match[1].lower()
            steps = {"today": 0, "tomorrow": 1, "day after tomorrow": 2}.get(words)
            if steps is None:
                steps = (WEEKDAY[words.split()[-1]] - today.weekday() - 1) % 7 + 1
            doubt = f"The text says \u201c{match[1]}\u201d, which was counted from today. Check the date."
            found.append(Day(today + timedelta(days=steps), match.start(), doubt))
    return sorted(found, key=lambda day: day.place)


def _clock(hour: str, minute: str | None, half: str | None) -> time | None:
    number = int(hour)
    if half and half[0].lower() in "ap":
        if not 1 <= number <= 12:
            return None
        number = number % 12 + (12 if half[0].lower() == "p" else 0)
    try:
        return time(number, int(minute or 0))
    except ValueError:
        return None


def find_times(text: str) -> list[Clock]:
    """Every time of day the text names, in order. "3-4 pm" starts at 3 pm."""
    found: dict[int, time] = {}
    for match in HOURS_TO.finditer(text):
        # "11-12 pm" starts in the morning, because a meeting does not last thirteen hours.
        first, last = (_clock(match[part], match[part + 1], match[5]) for part in (1, 3))
        if first and last and first >= last:
            first = _clock(match[1], match[2], "a" if match[5].lower() == "p" else "p")
        if first is not None:
            found[match.start()] = first
    for pattern in (CLOCK, SHORT_CLOCK, ZONE_CLOCK, AT_CLOCK):
        for match in pattern.finditer(text):
            value = _clock(match[1], match[2], match[3])
            if value is not None:
                found.setdefault(match.start(1), value)
    for match in re.finditer(r"\b(?:12 )?noon\b", text, re.I):
        found.setdefault(match.start(), time(12))
    return [Clock(value, place) for place, value in sorted(found.items())]


def find_zone(text: str, home: str) -> Zone | None:
    """The timezone a text names. `home` is the person's own, which decides what "IST" means."""
    if match := IANA.search(text):
        try:
            return Zone(ZoneInfo(match[0]), match[0])
        except (KeyError, ValueError, OSError):
            return None
    if match := OFFSET.search(text):
        size = timedelta(hours=int(match[2]), minutes=int(match[3] or 0))
        return Zone(timezone(size if match[1] == "+" else -size), None) if size < timedelta(hours=15) else None
    name = ""
    if match := ZONE.search(text):
        name = ZONES[match[1]]
        if match[1] == "IST" and home in {"Europe/Dublin", "Asia/Jerusalem"}:
            name = home
    elif match := ZONE_NAME.search(text):
        name = ZONE_WORDS[match[1].lower()]
    return Zone(ZoneInfo(name), name) if name else None


def find_minutes(text: str) -> list[int]:
    """Every length the text names, in minutes, from 5 minutes to 10 hours."""
    found = []
    for match in MINUTES.finditer(text):
        if match[3]:
            found.append({"an": 60, "one": 60, "two": 120, "half an": 30}[match[3].lower()])
        else:
            found.append(int(match[1]) * (60 if match[2][0].lower() == "h" else 1))
    return [minutes for minutes in found if 5 <= minutes <= 600]


def at(day: date, clock: time, zone: tzinfo) -> datetime:
    """This day and time in a timezone, as UTC."""
    return datetime.combine(day, clock, zone).astimezone(UTC)
