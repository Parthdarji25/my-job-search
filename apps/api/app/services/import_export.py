import re
import uuid
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InvalidInputError
from app.core.tables import parse_date, read_csv, write_csv
from app.core.text import digest, normalize, normalize_company
from app.models import Note
from app.models.tracker import STAGES
from app.repositories.account import AccountRepository
from app.repositories.applications import ApplicationRepository
from app.repositories.details import DetailRepository
from app.schemas.account import ImportDone, ImportPreview, ImportRow, ImportRowError, ImportText
from app.schemas.applications import ApplicationCreate
from app.services.applications import MAX_APPLICATIONS, TooManyApplicationsError

MAX_ROWS = 5000
NAMES: dict[str, tuple[str, ...]] = {
    "title": ("title", "job title", "position", "role", "job"),
    "company": ("company", "company name", "employer", "organisation", "organization"),
    "url": ("url", "link", "job link", "job url"),
    "location": ("location", "city", "place"),
    "stage": ("stage", "status"),
    "applied_at": ("applied at", "applied date", "date applied", "applied on", "applied", "date"),
    "applied_via": ("applied via", "where applied", "applied through"),
    "source": ("source", "found on", "platform"),
    "notes": ("notes", "note", "comments", "remarks"),
}
STAGE_WORDS = {
    **{s: s for s in STAGES},
    "wishlist": "saved",
    "to apply": "saved",
    "bookmarked": "saved",
    "phone screen": "screening",
    "interviewing": "interview",
    "interviewed": "interview",
    "offered": "offer",
    "hired": "accepted",
    "declined": "rejected",
    "no": "rejected",
}
EXPORT = (
    "title", "company", "stage", "applied_at", "applied_via", "source", "url", "location", "work_mode",
    "employment_type", "salary_min", "salary_max", "salary_currency", "salary_period", "next_follow_up_at",
    "created_at",
)  # fmt: skip


def guess_mapping(headers: list[str]) -> dict[str, int]:
    plain = [normalize(re.sub(r"[_\-]", " ", h)) for h in headers]
    found: dict[str, int] = {}
    for field, names in NAMES.items():
        for name in names:
            if name in plain and plain.index(name) not in found.values():
                found[field] = plain.index(name)
                break
    return found


class ImportExportService:
    """Owns CSV import and export, and the full data export."""

    def __init__(self, db: AsyncSession) -> None:
        self.db, self.applications, self.account = db, ApplicationRepository(db), AccountRepository(db)
        self.notes: DetailRepository[Note] = DetailRepository(db, Note)

    async def _read(
        self, user_id: uuid.UUID, data: ImportText
    ) -> tuple[list[str], dict[str, int], list[tuple[int, ApplicationCreate, str, bool]], list[ImportRowError], int]:
        try:
            headers, rows = read_csv(data.text)
        except ValueError as error:
            raise InvalidInputError(str(error), fields={"text": str(error)}) from error
        if len(rows) > MAX_ROWS:
            message = f"This file has {len(rows)} rows. Import at most {MAX_ROWS} at a time by splitting the file."
            raise InvalidInputError(message, fields={"text": message})
        mapping: dict[str, int] = (
            {str(k): v for k, v in data.mapping.items()} if data.mapping is not None else guess_mapping(headers)
        )
        if any(not 0 <= i < len(headers) for i in mapping.values()):
            raise InvalidInputError("Choose columns that exist in this file.", fields={"mapping": "Unknown column."})
        today = datetime.now(ZoneInfo(await self.applications.timezone(user_id))).date()
        known = await self.applications.duplicate_keys(user_id)
        valid, errors = [], []
        for number, row in enumerate(rows, 2):
            try:
                item, note = self._row(row, mapping, today, day_first=data.day_first)
            except ValidationError as error:
                first = error.errors()[0]
                name = str(first["loc"][0]) if first["loc"] else "row"
                reason = (
                    "is missing." if first["type"] == "string_too_short" else first["msg"].removeprefix("Value error, ")
                )
                errors.append(ImportRowError(row=number, message=f"{name}: {reason}"))
                continue
            except ValueError as error:
                errors.append(ImportRowError(row=number, message=str(error)))
                continue
            key = digest(normalize_company(item.company), normalize(item.title))
            valid.append((number, item, note, key in known))
            known.add(key)
        return headers, mapping, valid, errors, len(rows)

    @staticmethod
    def _row(row: list[str], mapping: dict[str, int], today: date, *, day_first: bool) -> tuple[ApplicationCreate, str]:
        cells = {f: row[i] if i < len(row) else "" for f, i in mapping.items()}
        applied = parse_date(cells["applied_at"], day_first=day_first) if cells.get("applied_at") else None
        if applied and applied > today:
            raise ValueError("applied_at: The applied date cannot be in the future.")
        word = normalize(cells.get("stage", ""))
        stage = STAGE_WORDS.get(word) if word else ("applied" if applied else "saved")
        if stage is None:
            raise ValueError(f"stage: '{cells['stage'][:40]}' is not a stage we know.")
        values: dict[str, Any] = {k: cells[k] for k in ("url", "location", "applied_via", "source") if cells.get(k)}
        item = ApplicationCreate(
            title=cells.get("title", ""),
            company=cells.get("company", ""),
            stage=stage,
            applied_at=applied or (today if stage != "saved" else None),
            **values,
        )
        return item, cells.get("notes", "")[:20_000]

    async def preview(self, user_id: uuid.UUID, data: ImportText) -> ImportPreview:
        """Show what an import would do without saving.

        Raises InvalidInputError for an unreadable file, a wrong column or more than 5,000 rows.
        """
        headers, mapping, valid, errors, total = await self._read(user_id, data)
        sample = [
            ImportRow(row=n, title=i.title, company=i.company, stage=i.stage, applied_at=i.applied_at, duplicate=d)
            for n, i, _, d in valid[:20]
        ]
        return ImportPreview(
            headers=headers,
            mapping=mapping,
            total_rows=total,
            valid_rows=len(valid),
            duplicates=sum(d for *_, d in valid),
            sample=sample,
            errors=errors[:100],
        )

    async def run(self, user_id: uuid.UUID, data: ImportText) -> ImportDone:
        """Import the valid rows in one transaction. Rows already tracked are skipped, so importing twice is safe.

        Raises the same errors as `preview`, and TooManyApplicationsError at the storage limit.
        """
        _, _, valid, errors, _ = await self._read(user_id, data)
        fresh = [(item, note) for _, item, note, duplicate in valid if not duplicate]
        if fresh and await self.applications.total(user_id) + len(fresh) > MAX_APPLICATIONS:
            raise TooManyApplicationsError
        made: list[dict[str, Any]] = []
        for position, (item, _) in enumerate(fresh):
            values = item.model_dump(exclude={"allow_duplicate"})
            key = digest(normalize_company(item.company), normalize(item.title))
            made.append({**values, "duplicate_key": key, "position": float(position)})
        await self.applications.add_imported(user_id, made, [note for _, note in fresh])
        await self.db.commit()
        return ImportDone(imported=len(made), skipped_duplicates=len(valid) - len(fresh), errors=errors[:100])

    async def export_csv(self, user_id: uuid.UUID) -> str:
        """Write the user's applications as CSV. Cells that a spreadsheet could run are made harmless."""
        rows = await self.applications.all(user_id)
        return write_csv(EXPORT, ([getattr(a, name) for name in EXPORT] for a in rows))

    async def export_all(self, user_id: uuid.UUID) -> dict[str, list[dict[str, Any]]]:
        """Return every record the user owns, by table. Resume files are listed without their bytes."""
        return await self.account.export(user_id)
