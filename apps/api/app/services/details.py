import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.paging import cut_page, decode_cursor
from app.models import Contact, Note
from app.repositories.applications import ApplicationRepository
from app.repositories.details import DetailRepository
from app.schemas.details import ContactIn, NoteIn


class DetailService[T: (Note, Contact)]:
    """Owns the notes or the contacts of an application. ApplicationService's rules apply to the parent."""

    def __init__(self, db: AsyncSession, model: type[T]) -> None:
        self.db, self.applications = db, ApplicationRepository(db)
        self.repo: DetailRepository[T] = DetailRepository(db, model)
        self.label = model.__name__.lower()

    async def _own_application(self, user_id: uuid.UUID, application_id: uuid.UUID) -> None:
        if await self.applications.get(user_id, application_id) is None:
            raise NotFoundError("That application was not found.")

    async def add(self, user_id: uuid.UUID, application_id: uuid.UUID, data: NoteIn | ContactIn) -> T:
        """Add an entry to the user's application. Raises NotFoundError."""
        await self._own_application(user_id, application_id)
        row = await self.repo.create(user_id, application_id, data.model_dump())
        await self.db.commit()
        return row

    async def list_page(
        self, user_id: uuid.UUID, application_id: uuid.UUID, cursor: str | None, limit: int
    ) -> tuple[list[T], str | None]:
        """List an application's entries, newest first, with the cursor of the next page.

        Raises NotFoundError, and InvalidInputError for a damaged cursor.
        """
        await self._own_application(user_id, application_id)
        rows = await self.repo.page(user_id, application_id, decode_cursor(cursor), limit + 1)
        return cut_page(rows, limit)

    async def update(self, user_id: uuid.UUID, row_id: uuid.UUID, data: NoteIn | ContactIn) -> T:
        """Replace an entry's content. Raises NotFoundError."""
        row = await self.repo.update(user_id, row_id, data.model_dump())
        if row is None:
            raise NotFoundError(f"That {self.label} was not found.")
        await self.db.commit()
        return row

    async def delete(self, user_id: uuid.UUID, row_id: uuid.UUID) -> None:
        """Delete an entry. Raises NotFoundError."""
        if not await self.repo.delete(user_id, row_id):
            raise NotFoundError(f"That {self.label} was not found.")
        await self.db.commit()
