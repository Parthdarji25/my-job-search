"""Opaque cursors for lists ordered by (time, id)."""

import base64
import binascii
import uuid
from datetime import datetime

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
