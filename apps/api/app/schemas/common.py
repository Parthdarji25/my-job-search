from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, field_validator


def _currency(value: str) -> str:
    code = value.strip().upper()
    if not (len(code) == 3 and code.isascii() and code.isalpha()):
        raise ValueError("Use the three letters of the currency, such as INR or EUR.")
    return code


Currency = Annotated[str, AfterValidator(_currency)]


# region: utc
class UtcModel(BaseModel):
    """Every time with a timezone is converted to UTC, in requests and in responses."""

    @field_validator("*", mode="after")
    @classmethod
    def to_utc(cls, value: Any) -> Any:
        return value.astimezone(UTC) if isinstance(value, datetime) and value.tzinfo else value


# endregion: utc


# region: request
class RequestModel(UtcModel):
    """Base for request bodies. Unknown fields are refused, so a client cannot send user_id."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    # endregion: request

    @field_validator("*", mode="after")
    @classmethod
    def refuse_nul(cls, value: Any) -> Any:
        """Postgres cannot store this character. It is checked after parsing, as unions by `agent` or `kind` need."""
        texts = value if isinstance(value, list) else [value]
        if any(isinstance(text, str) and "\x00" in text for text in texts):
            raise ValueError("Remove the invisible NUL character from this text.")
        return value


class ResponseModel(UtcModel):
    model_config = ConfigDict(from_attributes=True, json_schema_serialization_defaults_required=True)


class ErrorBody(BaseModel):
    code: str
    message: str
    fields: dict[str, str] = {}
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody
