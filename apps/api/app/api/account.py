from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.api.deps import SESSION_COOKIE, CurrentUser, DbDep, SettingsDep, person_limit, rate_limit
from app.schemas.account import (
    AccountDelete,
    CalendarLink,
    CalendarStatus,
    Home,
    ImportDone,
    ImportPreview,
    ImportText,
    ProfileOut,
    ProfileUpdate,
)
from app.services.account import AccountService
from app.services.import_export import ImportExportService
from app.services.profile import ProfileService
from app.services.reminders import ReminderService

router = APIRouter(tags=["account"])


def profile_service(db: DbDep) -> ProfileService:
    return ProfileService(db)


def reminder_service(db: DbDep) -> ReminderService:
    return ReminderService(db)


def import_export_service(db: DbDep) -> ImportExportService:
    return ImportExportService(db)


def account_service(request: Request, db: DbDep) -> AccountService:
    return AccountService(db, request.app.state.runner)


Profiles = Annotated[ProfileService, Depends(profile_service)]
Reminders = Annotated[ReminderService, Depends(reminder_service)]
ImportExport = Annotated[ImportExportService, Depends(import_export_service)]
Accounts = Annotated[AccountService, Depends(account_service)]


@router.get("/home")
async def home(user: CurrentUser, service: Reminders) -> Home:
    return await service.home(user.id)


@router.get("/profile")
async def get_profile(user: CurrentUser, service: Profiles) -> ProfileOut:
    return ProfileOut.model_validate(await service.get(user.id))


@router.patch("/profile")
async def update_profile(body: ProfileUpdate, user: CurrentUser, service: Profiles) -> ProfileOut:
    return ProfileOut.model_validate(await service.update(user.id, body))


@router.get("/calendar")
async def calendar_status(user: CurrentUser, service: Reminders) -> CalendarStatus:
    return CalendarStatus(enabled=await service.calendar_enabled(user.id))


@router.post("/calendar", status_code=201)
async def create_calendar(user: CurrentUser, service: Reminders, settings: SettingsDep) -> CalendarLink:
    """Return the private link once. Only its hash is kept, so it cannot be shown again."""
    return CalendarLink(url=f"{settings.web_origin}/api/calendar/{await service.new_calendar_token(user.id)}.ics")


@router.delete("/calendar", status_code=204)
async def revoke_calendar(user: CurrentUser, service: Reminders) -> Response:
    await service.revoke_calendar(user.id)
    return Response(status_code=204)


@router.get("/calendar/{token}.ics", dependencies=[rate_limit("calendar", limit=60, seconds=60)])
async def calendar_feed(
    token: Annotated[str, Path(min_length=20, max_length=100)], service: Reminders, settings: SettingsDep
) -> Response:
    """Calendar apps cannot sign in, so the secret in the address is the key."""
    return Response(await service.calendar(token, settings.app_name), media_type="text/calendar; charset=utf-8")


@router.post("/import/preview", dependencies=[person_limit("import", limit=20, seconds=60)])
async def preview_import(body: ImportText, user: CurrentUser, service: ImportExport) -> ImportPreview:
    return await service.preview(user.id, body)


@router.post("/import", dependencies=[person_limit("import-run", limit=20, seconds=3600)])
async def run_import(body: ImportText, user: CurrentUser, service: ImportExport) -> ImportDone:
    return await service.run(user.id, body)


@router.get("/export.csv")
async def export_csv(user: CurrentUser, service: ImportExport) -> Response:
    headers = {"Content-Disposition": 'attachment; filename="jobpilot-applications.csv"'}
    return Response(await service.export_csv(user.id), media_type="text/csv; charset=utf-8", headers=headers)


@router.get("/export.json")
async def export_json(user: CurrentUser, service: ImportExport) -> JSONResponse:
    content: Any = jsonable_encoder(await service.export_all(user.id))
    return JSONResponse(content, headers={"Content-Disposition": 'attachment; filename="jobpilot-data.json"'})


@router.delete("/account", status_code=204)
async def delete_account(body: AccountDelete, user: CurrentUser, service: Accounts, settings: SettingsDep) -> Response:
    await service.delete(user.id, body.confirm_email)
    response = Response(status_code=204)
    response.delete_cookie(settings.cookie_name(SESSION_COOKIE), path="/", secure=settings.is_production, httponly=True)
    return response
