from pydantic import BaseModel, ConfigDict


class RequestModel(BaseModel):
    """Base for request bodies. Unknown fields are refused, so a client cannot send user_id."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ErrorBody(BaseModel):
    code: str
    message: str
    fields: dict[str, str] = {}
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody
