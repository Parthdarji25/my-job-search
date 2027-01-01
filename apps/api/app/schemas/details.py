import uuid
from datetime import datetime

from pydantic import EmailStr, Field

from app.schemas.common import RequestModel, ResponseModel


class NoteIn(RequestModel):
    body: str = Field(min_length=1, max_length=20_000)


class NoteOut(ResponseModel):
    id: uuid.UUID
    application_id: uuid.UUID
    body: str
    created_at: datetime
    updated_at: datetime


class NotePage(ResponseModel):
    items: list[NoteOut]
    next_cursor: str | None


class ContactIn(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    role: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)


class ContactOut(ResponseModel):
    id: uuid.UUID
    application_id: uuid.UUID
    name: str
    role: str | None
    email: str | None
    phone: str | None


class ContactPage(ResponseModel):
    items: list[ContactOut]
    next_cursor: str | None
