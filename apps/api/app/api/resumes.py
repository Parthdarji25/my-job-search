import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Response, UploadFile

from app.api.deps import CurrentUser, DbDep, person_limit
from app.schemas.resumes import ResumeIn, ResumeOut, ResumeSummary
from app.services.resumes import ResumeService

router = APIRouter(prefix="/resumes", tags=["resumes"])


def resume_service(db: DbDep) -> ResumeService:
    return ResumeService(db)


Resumes = Annotated[ResumeService, Depends(resume_service)]


@router.get("")
async def list_resumes(user: CurrentUser, service: Resumes) -> list[ResumeSummary]:
    return await service.list_all(user.id)


@router.post("/upload", status_code=201, dependencies=[person_limit("upload", limit=10, seconds=600)])
async def upload_resume(user: CurrentUser, service: Resumes, file: Annotated[UploadFile, File()]) -> ResumeOut:
    """Read a PDF or Word file. The result waits until the person has checked it."""
    return await service.upload(user.id, file.filename or "", await file.read())


@router.post("", status_code=201)
async def create_resume(body: ResumeIn, user: CurrentUser, service: Resumes) -> ResumeOut:
    """Keep a resume that was typed in."""
    return await service.create(user.id, body)


@router.get("/{resume_id}")
async def get_resume(resume_id: uuid.UUID, user: CurrentUser, service: Resumes) -> ResumeOut:
    return await service.get(user.id, resume_id)


@router.put("/{resume_id}")
async def update_resume(resume_id: uuid.UUID, body: ResumeIn, user: CurrentUser, service: Resumes) -> ResumeOut:
    """Save the checked lines, which also confirms them."""
    return await service.update(user.id, resume_id, body)


@router.delete("/{resume_id}", status_code=204)
async def delete_resume(resume_id: uuid.UUID, user: CurrentUser, service: Resumes) -> Response:
    await service.delete(user.id, resume_id)
    return Response(status_code=204)


@router.get("/{resume_id}/file")
async def download_resume(resume_id: uuid.UUID, user: CurrentUser, service: Resumes) -> Response:
    """The uploaded file, always as a download, so a browser never opens it as a page of this site."""
    name, content_type, content = await service.file(user.id, resume_id)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"}
    return Response(content, media_type=content_type, headers=headers)
