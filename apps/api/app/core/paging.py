"""Opaque cursors for lists ordered by (time, id)."""

import base64
import binascii
import json
import uuid
from datetime import date, datetime
from typing import Any, Protocol

from app.core.errors import InvalidInputError


def encode_cursor(at: datetime, row_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{at.isoformat()}|{row_id}".encode()).decode()


def decode_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    try:
        at, row_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        moment = datetime.fromisoformat(at)
        if moment.tzinfo is None:
            raise ValueError
        return moment, uuid.UUID(row_id)
    except (ValueError, binascii.Error) as error:
        raise InvalidInputError("This list position is no longer valid. Reload the list.") from error


class Dated(Protocol):
    @property
    def id(self) -> uuid.UUID: ...

    @property
    def created_at(self) -> datetime: ...


# region: cut
def cut_page[T: Dated](rows: list[T], limit: int) -> tuple[list[T], str | None]:
    """Split limit + 1 rows, newest first, into one page and the cursor of the next."""
    page = rows[:limit]
    return page, encode_cursor(page[-1].created_at, page[-1].id) if len(rows) > limit else None


# endregion: cut


def encode_rank_cursor(rank: int, at: datetime, row_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(json.dumps([rank, at.isoformat(), str(row_id)]).encode()).decode()


def decode_rank_cursor(cursor: str | None) -> tuple[int, datetime, uuid.UUID] | None:
    """Read a cursor of a list ordered by (rank, time, id). Raises InvalidInputError when it is damaged."""
    if not cursor:
        return None
    try:
        rank, at, row_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        moment = datetime.fromisoformat(at)
        if not isinstance(rank, int) or moment.tzinfo is None:
            raise ValueError
        return rank, moment, uuid.UUID(row_id)
    except (ValueError, TypeError, AttributeError) as error:
        raise InvalidInputError("This list position is no longer valid. Reload the list.") from error


TIME_SORTS = {"updated_at", "stage_changed_at", "next_step"}
NUMBER_SORTS = {"stage", "rounds", "questions"}


def encode_sort_cursor(sort: str, value: Any, row_id: uuid.UUID) -> str:
    plain = value.isoformat() if isinstance(value, date) else value
    return base64.urlsafe_b64encode(json.dumps([sort, plain, str(row_id)]).encode()).decode()


def decode_sort_cursor(cursor: str | None, sort: str) -> tuple[Any, uuid.UUID] | None:
    """Read a cursor made for the same sort order. Raises InvalidInputError for any other."""
    if not cursor:
        return None
    try:
        made_for, value, row_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        if made_for != sort:
            raise ValueError
        if sort in TIME_SORTS:
            value = datetime.fromisoformat(value)
        elif sort == "applied_at":
            value = date.fromisoformat(value)
        elif sort in NUMBER_SORTS:
            value = int(value)
        elif sort == "position":
            value = float(value)
        elif not isinstance(value, str):
            raise ValueError
        return value, uuid.UUID(row_id)
    except (ValueError, TypeError, AttributeError) as error:
        raise InvalidInputError("This list position is no longer valid. Reload the list.") from error
