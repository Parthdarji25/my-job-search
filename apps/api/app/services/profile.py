import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models import Profile
from app.repositories.account import ProfileRepository
from app.schemas.account import ProfileUpdate


def unique(values: list[str]) -> list[str]:
    return list({" ".join(v.split()).casefold(): " ".join(v.split()) for v in reversed(values)}.values())[::-1]


class ProfileService:
    """Owns skills, target roles, preferences and timezone."""

    def __init__(self, db: AsyncSession) -> None:
        self.db, self.repo = db, ProfileRepository(db)

    async def get(self, user_id: uuid.UUID) -> Profile:
        """Return the user's profile. Raises NotFoundError when the account is gone."""
        profile = await self.repo.get(user_id)
        if profile is None:
            raise NotFoundError("This account no longer exists.")
        return profile

    async def update(self, user_id: uuid.UUID, data: ProfileUpdate) -> Profile:
        """Change only the fields that were sent. Lists lose repeated entries. Raises NotFoundError."""
        values = data.model_dump(exclude_unset=True)
        for name in ("target_roles", "target_locations", "skills"):
            if name in values:
                values[name] = unique(values[name])
        if "setup_done" in values:
            values["setup_done_at"] = datetime.now(UTC) if values.pop("setup_done") else None
        profile = await self.repo.update(user_id, values)
        if profile is None:
            raise NotFoundError("This account no longer exists.")
        await self.db.commit()
        return profile
