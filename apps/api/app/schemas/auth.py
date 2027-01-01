import uuid

from pydantic import EmailStr, Field

from app.schemas.common import RequestModel, ResponseModel


class Me(ResponseModel):
    id: uuid.UUID
    email: str
    name: str
    providers: list[str]


class Visitor(ResponseModel):
    signed_in: bool


class SignInOptions(ResponseModel):
    providers: list[str]


class LinkStart(ResponseModel):
    url: str


class TestSignIn(RequestModel):
    email: EmailStr
    name: str = Field(default="Test User", max_length=200)
