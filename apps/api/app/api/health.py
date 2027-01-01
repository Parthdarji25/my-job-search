from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbDep
from app.core.errors import UnavailableError

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live() -> dict[str, str]:
    """The process is up. Does not touch the database, so it never wakes Neon."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(db: DbDep) -> dict[str, str]:
    """The database answers."""
    try:
        await db.execute(text("SELECT 1"))
    except Exception as error:
        raise UnavailableError("The database is not answering yet. Please try again in a moment.") from error
    return {"status": "ok"}
