from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, DbDep
from app.schemas.insights import Insights
from app.services.insights import InsightsService

router = APIRouter(prefix="/insights", tags=["insights"])


def get_service(db: DbDep) -> InsightsService:
    return InsightsService(db)


@router.get("")
async def get_insights(user: CurrentUser, service: Annotated[InsightsService, Depends(get_service)]) -> Insights:
    return await service.overview(user.id)
