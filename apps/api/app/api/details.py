import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import CurrentUser, DbDep
from app.models import Contact, Note
from app.schemas.details import ContactIn, ContactOut, NoteIn, NoteOut
from app.services.details import DetailService

router = APIRouter(tags=["notes and contacts"])


def note_service(db: DbDep) -> DetailService[Note]:
    return DetailService(db, Note)


def contact_service(db: DbDep) -> DetailService[Contact]:
    return DetailService(db, Contact)


Notes = Annotated[DetailService[Note], Depends(note_service)]
Contacts = Annotated[DetailService[Contact], Depends(contact_service)]


@router.post("/applications/{application_id}/notes", status_code=201)
async def add_note(application_id: uuid.UUID, body: NoteIn, user: CurrentUser, notes: Notes) -> NoteOut:
    return NoteOut.model_validate(await notes.add(user.id, application_id, body))


@router.get("/applications/{application_id}/notes")
async def list_notes(application_id: uuid.UUID, user: CurrentUser, notes: Notes) -> list[NoteOut]:
    return [NoteOut.model_validate(n) for n in await notes.list_all(user.id, application_id)]


@router.put("/notes/{note_id}")
async def update_note(note_id: uuid.UUID, body: NoteIn, user: CurrentUser, notes: Notes) -> NoteOut:
    return NoteOut.model_validate(await notes.update(user.id, note_id, body))


@router.delete("/notes/{note_id}", status_code=204)
async def delete_note(note_id: uuid.UUID, user: CurrentUser, notes: Notes) -> Response:
    await notes.delete(user.id, note_id)
    return Response(status_code=204)


@router.post("/applications/{application_id}/contacts", status_code=201)
async def add_contact(application_id: uuid.UUID, body: ContactIn, user: CurrentUser, contacts: Contacts) -> ContactOut:
    return ContactOut.model_validate(await contacts.add(user.id, application_id, body))


@router.get("/applications/{application_id}/contacts")
async def list_contacts(application_id: uuid.UUID, user: CurrentUser, contacts: Contacts) -> list[ContactOut]:
    return [ContactOut.model_validate(c) for c in await contacts.list_all(user.id, application_id)]


@router.put("/contacts/{contact_id}")
async def update_contact(contact_id: uuid.UUID, body: ContactIn, user: CurrentUser, contacts: Contacts) -> ContactOut:
    return ContactOut.model_validate(await contacts.update(user.id, contact_id, body))


@router.delete("/contacts/{contact_id}", status_code=204)
async def delete_contact(contact_id: uuid.UUID, user: CurrentUser, contacts: Contacts) -> Response:
    await contacts.delete(user.id, contact_id)
    return Response(status_code=204)
