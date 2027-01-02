import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query

from app.api.deps import CurrentUser, DbDep, PageCursor, PageLimit
from app.models import Application
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationFilters,
    ApplicationOut,
    ApplicationPage,
    ApplicationSaved,
    ApplicationUpdate,
    EventOut,
    EventPage,
    StageChange,
    VersionOnly,
)
from app.schemas.interviews import Deleted
from app.services.applications import ApplicationService

router = APIRouter(prefix="/applications", tags=["applications"])


def get_service(db: DbDep) -> ApplicationService:
    return ApplicationService(db)


Service = Annotated[ApplicationService, Depends(get_service)]


async def with_notices(service: ApplicationService, user_id: uuid.UUID, saved: Application) -> ApplicationOut:
    shown = ApplicationOut.model_validate(saved)
    shown.notices = await service.notices(user_id, saved)
    return shown


IdempotencyHeader = Annotated[str | None, Header(alias="Idempotency-Key", min_length=8, max_length=100)]


@router.post("", status_code=201)
async def create_application(
    body: ApplicationCreate, user: CurrentUser, service: Service, idempotency_key: IdempotencyHeader = None
) -> ApplicationSaved:
    made = await service.create(user.id, body, idempotency_key=idempotency_key)
    return ApplicationSaved(application=await with_notices(service, user.id, made))


@router.get("")
async def list_applications(
    filters: Annotated[ApplicationFilters, Query()], user: CurrentUser, service: Service
) -> ApplicationPage:
    items, following = await service.list_page(user.id, filters)
    return ApplicationPage(items=items, next_cursor=following)


@router.get("/counts")
async def stage_counts(user: CurrentUser, service: Service) -> dict[str, int]:
    return await service.stage_counts(user.id)


@router.get("/{application_id}")
async def get_application(application_id: uuid.UUID, user: CurrentUser, service: Service) -> ApplicationOut:
    application = await service.get(user.id, application_id)
    shown = ApplicationOut.model_validate(application)
    shown.listing_closed = await service.listing_closed(application)
    return shown


@router.patch("/{application_id}")
async def update_application(
    application_id: uuid.UUID, body: ApplicationUpdate, user: CurrentUser, service: Service
) -> ApplicationOut:
    saved = await service.update(user.id, application_id, body)
    return await with_notices(service, user.id, saved)


@router.post("/{application_id}/stage")
async def change_stage(
    application_id: uuid.UUID, body: StageChange, user: CurrentUser, service: Service
) -> ApplicationOut:
    saved = await service.change_stage(user.id, application_id, body)
    return await with_notices(service, user.id, saved)


@router.post("/{application_id}/stage/undo")
async def undo_stage(
    application_id: uuid.UUID, body: VersionOnly, user: CurrentUser, service: Service
) -> ApplicationOut:
    return ApplicationOut.model_validate(await service.undo_stage(user.id, application_id, body.version))


@router.delete("/{application_id}")
async def delete_application(application_id: uuid.UUID, user: CurrentUser, service: Service) -> Deleted:
    return Deleted(questions_affected=await service.delete(user.id, application_id))


@router.post("/{application_id}/restore")
async def restore_application(application_id: uuid.UUID, user: CurrentUser, service: Service) -> ApplicationOut:
    return ApplicationOut.model_validate(await service.restore(user.id, application_id))


@router.get("/{application_id}/events")
async def application_history(
    application_id: uuid.UUID, user: CurrentUser, service: Service, cursor: PageCursor = None, limit: PageLimit = 30
) -> EventPage:
    rows, following = await service.history(user.id, application_id, cursor, limit)
    return EventPage(items=[EventOut.model_validate(r) for r in rows], next_cursor=following)
