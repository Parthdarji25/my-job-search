import uuid
from datetime import datetime

from pydantic import AwareDatetime, Field

from app.schemas.common import RequestModel, ResponseModel


class TaskCreate(RequestModel):
    title: str = Field(min_length=1, max_length=300)
    due_at: AwareDatetime | None = None
    application_id: uuid.UUID | None = None


class TaskUpdate(RequestModel):
    title: str = Field(default="", min_length=1, max_length=300)
    due_at: AwareDatetime | None = None
    done: bool = False


class TaskOut(ResponseModel):
    id: uuid.UUID
    application_id: uuid.UUID | None
    title: str
    due_at: datetime | None
    done_at: datetime | None
    created_at: datetime


class TaskPage(ResponseModel):
    items: list[TaskOut]
    next_cursor: str | None
