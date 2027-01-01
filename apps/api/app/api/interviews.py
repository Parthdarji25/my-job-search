import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import CurrentUser, DbDep, PageCursor, PageLimit
from app.schemas.interviews import (
    BankFilters,
    BankPage,
    BankQuestion,
    InterviewDeleted,
    InterviewFields,
    InterviewOut,
    InterviewPage,
    PracticeAnswer,
    PracticeNext,
    PracticeSaved,
    QuestionOut,
    QuestionsAdd,
    QuestionsPreview,
    QuestionsText,
    QuestionUpdate,
)
from app.services.interviews import InterviewService

router = APIRouter(tags=["interviews"])


def get_service(db: DbDep) -> InterviewService:
    return InterviewService(db)


Service = Annotated[InterviewService, Depends(get_service)]


@router.post("/applications/{application_id}/interviews", status_code=201)
async def add_round(
    application_id: uuid.UUID, body: InterviewFields, user: CurrentUser, service: Service
) -> InterviewOut:
    return await service.add_round(user.id, application_id, body)


@router.get("/applications/{application_id}/interviews")
async def list_rounds(
    application_id: uuid.UUID, user: CurrentUser, service: Service, cursor: PageCursor = None, limit: PageLimit = 30
) -> InterviewPage:
    items, following = await service.rounds(user.id, application_id, cursor, limit)
    return InterviewPage(items=items, next_cursor=following)


@router.post("/applications/{application_id}/questions", status_code=201)
async def add_questions_without_round(
    application_id: uuid.UUID, body: QuestionsAdd, user: CurrentUser, service: Service
) -> list[QuestionOut]:
    rows = await service.add_questions_without_round(user.id, application_id, body.questions)
    return [QuestionOut.model_validate(r) for r in rows]


@router.patch("/interviews/{interview_id}")
async def update_round(
    interview_id: uuid.UUID, body: InterviewFields, user: CurrentUser, service: Service
) -> InterviewOut:
    return await service.update_round(user.id, interview_id, body)


@router.delete("/interviews/{interview_id}")
async def delete_round(interview_id: uuid.UUID, user: CurrentUser, service: Service) -> InterviewDeleted:
    return InterviewDeleted(questions_affected=await service.delete_round(user.id, interview_id))


@router.post("/interviews/{interview_id}/restore", status_code=204)
async def restore_round(interview_id: uuid.UUID, user: CurrentUser, service: Service) -> Response:
    await service.restore_round(user.id, interview_id)
    return Response(status_code=204)


@router.post("/interviews/{interview_id}/questions", status_code=201)
async def add_questions(
    interview_id: uuid.UUID, body: QuestionsAdd, user: CurrentUser, service: Service
) -> list[QuestionOut]:
    return [QuestionOut.model_validate(r) for r in await service.add_questions(user.id, interview_id, body.questions)]


@router.post("/questions/preview")
async def preview_questions(body: QuestionsText, _user: CurrentUser, service: Service) -> QuestionsPreview:
    return QuestionsPreview(questions=service.preview_questions(body.text))


@router.get("/questions")
async def question_bank(filters: Annotated[BankFilters, Query()], user: CurrentUser, service: Service) -> BankPage:
    items, following = await service.bank(user.id, filters)
    return BankPage(items=items, next_cursor=following)


@router.get("/questions/topics")
async def question_topics(user: CurrentUser, service: Service) -> list[str]:
    return await service.topics(user.id)


@router.get("/questions/practice")
async def practice_next(user: CurrentUser, service: Service) -> PracticeNext:
    return await service.practice_next(user.id)


@router.patch("/questions/{question_id}")
async def update_question(
    question_id: uuid.UUID, body: QuestionUpdate, user: CurrentUser, service: Service
) -> QuestionOut:
    return QuestionOut.model_validate(await service.update_question(user.id, question_id, body))


@router.delete("/questions/{question_id}", status_code=204)
async def delete_question(question_id: uuid.UUID, user: CurrentUser, service: Service) -> Response:
    await service.delete_question(user.id, question_id)
    return Response(status_code=204)


@router.post("/questions/{question_id}/restore", status_code=204)
async def restore_question(question_id: uuid.UUID, user: CurrentUser, service: Service) -> Response:
    await service.restore_question(user.id, question_id)
    return Response(status_code=204)


@router.get("/questions/{question_id}/similar")
async def similar_questions(question_id: uuid.UUID, user: CurrentUser, service: Service) -> list[BankQuestion]:
    return await service.similar(user.id, question_id)


@router.post("/questions/{question_id}/practice")
async def practise(question_id: uuid.UUID, body: PracticeAnswer, user: CurrentUser, service: Service) -> PracticeSaved:
    return PracticeSaved(due_at=await service.practise(user.id, question_id, body.outcome))
