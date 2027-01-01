import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import CurrentUser, DbDep
from app.schemas.tasks import TaskCreate, TaskOut, TaskPage, TaskUpdate
from app.services.reminders import ReminderService

router = APIRouter(prefix="/tasks", tags=["tasks"])


def get_service(db: DbDep) -> ReminderService:
    return ReminderService(db)


Service = Annotated[ReminderService, Depends(get_service)]


@router.post("", status_code=201)
async def create_task(body: TaskCreate, user: CurrentUser, service: Service) -> TaskOut:
    return TaskOut.model_validate(await service.create_task(user.id, body))


@router.get("")
async def list_tasks(
    user: CurrentUser,
    service: Service,
    done: bool | None = None,
    application_id: uuid.UUID | None = None,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> TaskPage:
    rows, following = await service.list_tasks(
        user.id, done=done, application_id=application_id, cursor=cursor, limit=limit
    )
    return TaskPage(items=[TaskOut.model_validate(r) for r in rows], next_cursor=following)


@router.get("/{task_id}")
async def get_task(task_id: uuid.UUID, user: CurrentUser, service: Service) -> TaskOut:
    return TaskOut.model_validate(await service.get_task(user.id, task_id))


# region: route
@router.patch("/{task_id}")
async def update_task(task_id: uuid.UUID, body: TaskUpdate, user: CurrentUser, service: Service) -> TaskOut:
    return TaskOut.model_validate(await service.update_task(user.id, task_id, body))


# endregion: route


@router.delete("/{task_id}", status_code=204)
async def delete_task(task_id: uuid.UUID, user: CurrentUser, service: Service) -> Response:
    await service.delete_task(user.id, task_id)
    return Response(status_code=204)
