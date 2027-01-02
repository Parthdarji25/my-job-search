"""Reads and writes CSV safely."""

import csv
import io
import re
from collections.abc import Iterable, Sequence
from datetime import date, datetime

DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d-%b-%Y", "%d-%b-%y")


# region: safe-cell
def safe_cell(value: object) -> str:
    """Stop spreadsheets from running a cell as a formula."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.lstrip()[:1] in ("=", "+", "-", "@") or text[:1] in ("\t", "\r") else text


# endregion: safe-cell


def write_csv(header: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows([safe_cell(c) for c in row] for row in rows)
    # The mark tells Excel that the file is UTF-8.
    return "\ufeff" + out.getvalue()


def read_csv(text: str) -> tuple[list[str], list[list[str]]]:
    """Return the header and the rows that are not blank. Raises ValueError when there is no usable header."""
    text = text.removeprefix("\ufeff")
    first = text.lstrip().split("\n", 1)[0]
    separator = max(",;\t", key=first.count)
    try:
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=separator) if any(c.strip() for c in r)]
    except csv.Error as error:
        raise ValueError("This file is not a readable CSV.") from error
    if not rows or not any(h.strip() for h in rows[0]):
        raise ValueError("This file has no header row.")
    return [h.strip() for h in rows[0]], [[c.strip() for c in r] for r in rows[1:]]


def parse_date(value: str, *, day_first: bool) -> date:
    """Read common date styles. 03/04/2026 is ambiguous, so the caller says which part is the day."""
    text = re.sub(r"[T ]\d{1,2}:\d{2}.*$", "", value.strip())
    slashed = ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y") if day_first else ("%m/%d/%Y", "%m-%d-%Y", "%m.%d.%Y")
    for style in (*DATE_FORMATS, *slashed):
        try:
            return datetime.strptime(text, style).date()
        except ValueError:
            continue
    raise ValueError(f"'{value[:40]}' is not a date we can read. Use 2026-11-03.")
