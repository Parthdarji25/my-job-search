from fastapi import APIRouter

from app.api.deps import SettingsDep, rate_limit
from app.core.monitoring import report_web
from app.schemas.web_errors import WebError

router = APIRouter(prefix="/errors", tags=["health"])


@router.post("", status_code=204, dependencies=[rate_limit("web-errors", limit=10, seconds=60)])
async def report_error(data: WebError, settings: SettingsDep) -> None:
    """The web app says where it broke: the kind of error and the places in our code, without any text."""
    report_web(settings.web_origin, **data.model_dump())
