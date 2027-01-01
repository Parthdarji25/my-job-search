from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class UtcModel(BaseModel):
    """Every time with a timezone is converted to UTC, in requests and in responses."""

    @field_validator("*", mode="after")
    @classmethod
    def to_utc(cls, value: Any) -> Any:
        return value.astimezone(UTC) if isinstance(value, datetime) and value.tzinfo else value


class RequestModel(UtcModel):
    """Base for request bodies. Unknown fields are refused, so a client cannot send user_id."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("*", mode="before")
    @classmethod
    def refuse_nul(cls, value: Any) -> Any:
        if isinstance(value, str) and "\x00" in value:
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
