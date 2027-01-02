import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header, Query, Request

from app.api.deps import CurrentUser, DbDep, person_limit
from app.schemas.agents import (
    AIUsageOut,
    Approval,
    ProposalFilters,
    ProposalOut,
    ProposalPage,
    RunFilters,
    RunIn,
    RunOut,
    RunPage,
)
from app.services.agents import AgentService

router = APIRouter(tags=["ai"])


def get_service(request: Request, db: DbDep) -> AgentService:
    return AgentService(db, request.app.state.ai, request.app.state.runner)


Service = Annotated[AgentService, Depends(get_service)]
IdempotencyHeader = Annotated[str | None, Header(alias="Idempotency-Key", min_length=8, max_length=100)]


@router.post("/agents/runs", status_code=202, dependencies=[person_limit("ai", limit=10, seconds=60)])
async def start_run(
    body: Annotated[RunIn, Body()], user: CurrentUser, service: Service, idempotency_key: IdempotencyHeader = None
) -> RunOut:
    """Start an agent. It works in the background, so ask for the run again until its status says that it ended."""
    return await service.start(user.id, body, idempotency_key=idempotency_key)


@router.get("/agents/runs")
async def list_runs(filters: Annotated[RunFilters, Query()], user: CurrentUser, service: Service) -> RunPage:
    items, following = await service.list_page(user.id, filters)
    return RunPage(items=items, next_cursor=following)


@router.get("/agents/usage")
async def ai_usage(user: CurrentUser, service: Service) -> AIUsageOut:
    return await service.usage(user.id)


@router.get("/agents/runs/{run_id}")
async def get_run(run_id: uuid.UUID, user: CurrentUser, service: Service) -> RunOut:
    return await service.get(user.id, run_id)


@router.post("/agents/runs/{run_id}/cancel")
async def cancel_run(run_id: uuid.UUID, user: CurrentUser, service: Service) -> RunOut:
    return await service.cancel(user.id, run_id)


@router.get("/proposals")
async def list_proposals(
    filters: Annotated[ProposalFilters, Query()], user: CurrentUser, service: Service
) -> ProposalPage:
    items, following = await service.list_proposals(user.id, filters)
    return ProposalPage(items=items, next_cursor=following)


@router.post("/proposals/{proposal_id}/approve")
async def approve_proposal(
    proposal_id: uuid.UUID, body: Annotated[Approval, Body()], user: CurrentUser, service: Service
) -> ProposalOut:
    """Apply a suggestion, as the person changed it. A second approval changes nothing and answers the same."""
    return await service.approve(user.id, proposal_id, body)


@router.post("/proposals/{proposal_id}/reject")
async def reject_proposal(proposal_id: uuid.UUID, user: CurrentUser, service: Service) -> ProposalOut:
    return await service.reject(user.id, proposal_id)
