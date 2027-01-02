import hashlib
import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import PurePosixPath, PureWindowsPath

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.documents import read_document
from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.core.redact import put_back, redact, take_out
from app.core.skills import find_skills, own_spelling
from app.core.when import MONTH
from app.models import ResumeVersion
from app.repositories.account import ProfileRepository
from app.repositories.resumes import ResumeRepository
from app.repositories.users import UserRepository
from app.schemas.resumes import (
    ResumeData,
    ResumeFile,
    ResumeIn,
    ResumeLine,
    ResumeOut,
    ResumeSection,
    ResumeSummary,
    SectionKind,
)
from app.services.resume_text import number_lines, structure

MAX_FILES = 5
MAX_VERSIONS = 60


class TooManyResumesError(ConflictError):
    code = "limit_reached"


@dataclass(frozen=True)
class SafeLine:
    """A resume line as an AI provider may see it: without name, email, phone, address and links."""

    id: str
    section: SectionKind
    kind: str
    text: str


@dataclass(frozen=True)
class LineChange:
    """One approved change. An empty `text` removes the line."""

    line_id: str
    text: str


def resume_text(data: ResumeData) -> str:
    return "\n".join(line.text for section in data.sections for line in section.lines)


class ResumeService:
    """Owns resumes: upload, reading, versions, and the copy without contact details that AI may see."""

    def __init__(self, db: AsyncSession) -> None:
        self.db, self.repo = db, ResumeRepository(db)
        self.profiles, self.users = ProfileRepository(db), UserRepository(db)

    async def upload(self, user_id: uuid.UUID, filename: str, content: bytes) -> ResumeOut:
        """Read a PDF or Word file and keep it with a first version that the person still has to confirm.

        Rules: the type is decided by the content; at most 2 MB, 10 pages and 5 files; the same file twice gives the
        first version. Raises UnreadableFileError with the reason, and TooManyResumesError.
        """
        content_hash = hashlib.sha256(content).hexdigest()
        known = await self.repo.by_hash(user_id, content_hash)
        if known is not None:
            return await self._out(known)
        await self._check_files(user_id)
        # Reading takes seconds, so it happens before the lock and outside any open transaction.
        await self.db.rollback()
        lines, content_type = await read_document(content)
        await self.repo.lock(user_id)
        if (known := await self.repo.by_hash(user_id, content_hash)) is not None:
            return await self._out(known)
        # Another upload of the same person may have been faster.
        await self._check_files(user_id)
        name = clean_name(filename)
        file = await self.repo.add_file(user_id, name, content_type, content, content_hash)
        version = await self.repo.add(
            user_id,
            {
                "resume_id": file.id,
                "origin": "upload",
                "name": name.rsplit(".", 1)[0][:120] or "Resume",
                "data": structure(lines).model_dump(mode="json"),
            },
        )
        await self.db.commit()
        return await self._out(version)

    async def create(self, user_id: uuid.UUID, body: ResumeIn) -> ResumeOut:
        """Keep a resume that was typed in, for people without a readable file. Raises TooManyResumesError."""
        await self.repo.lock(user_id)
        await self._check_versions(user_id)
        data = number_lines(body.data)
        values = {"origin": "typed", "name": body.name, "data": data.model_dump(mode="json"), "confirmed_at": _now()}
        version = await self.repo.add(user_id, values)
        await self.db.commit()
        return await self._out(version)

    async def _check_files(self, user_id: uuid.UUID) -> None:
        if await self.repo.file_count(user_id) >= MAX_FILES:
            raise TooManyResumesError(f"You can keep {MAX_FILES} resume files. Delete one to add this one.")
        await self._check_versions(user_id)

    async def _check_versions(self, user_id: uuid.UUID) -> None:
        if await self.repo.version_count(user_id) >= MAX_VERSIONS:
            raise TooManyResumesError(f"You can keep {MAX_VERSIONS} resume versions. Delete one to add another.")

    async def list_all(self, user_id: uuid.UUID) -> list[ResumeSummary]:
        """List the user's resumes, newest first, with the number of applications that use each one."""
        found = []
        for version, filename, content_type, applications in await self.repo.all(user_id):
            item = ResumeSummary.model_validate(version)
            item.applications = applications
            if filename and content_type:
                item.file = ResumeFile(filename=filename, content_type=content_type)
            found.append(item)
        return found

    async def get(self, user_id: uuid.UUID, version_id: uuid.UUID) -> ResumeOut:
        """Return one resume with its lines. Raises NotFoundError."""
        return await self._out(await self._version(user_id, version_id))

    async def update(self, user_id: uuid.UUID, version_id: uuid.UUID, body: ResumeIn) -> ResumeOut:
        """Save what the person checked, which also confirms it.

        Rules: a line keeps its ID when its text changes; a new line gets a number that was never used before, so an
        old AI claim can never point to different words. Raises NotFoundError, and InvalidInputError for an ID that
        this resume never had.
        """
        version = await self._version(user_id, version_id)
        used = int(version.data.get("last_line", 0))
        before = ResumeData.model_validate({key: version.data[key] for key in ("contact", "sections")})
        known = {line.id for section in before.sections for line in section.lines}
        given = {line.id for section in body.data.sections for line in section.lines if line.id}
        if given - known:
            raise InvalidInputError("Some fields need attention.", fields={"data": "A line has an unknown ID."})
        highest = max([used, *(int(line_id[1:]) for line_id in known if line_id)])
        data = number_lines(body.data, used=highest)
        values = {"name": body.name, "data": _stored(data, highest), "confirmed_at": version.confirmed_at or _now()}
        saved = await self.repo.update(user_id, version_id, values)
        if saved is None:
            raise NotFoundError("That resume was not found.")
        await self.db.commit()
        return await self._out(saved)

    async def delete(self, user_id: uuid.UUID, version_id: uuid.UUID) -> None:
        """Delete a resume, and its file when no other version came from it. Applications keep everything else.

        Raises NotFoundError.
        """
        await self.repo.delete(user_id, await self._version(user_id, version_id))
        await self.db.commit()

    async def file(self, user_id: uuid.UUID, version_id: uuid.UUID) -> tuple[str, str, bytes]:
        """Return the name, type and bytes of the uploaded file. Raises NotFoundError when there is none."""
        version = await self._version(user_id, version_id)
        file = await self.repo.file(user_id, version.resume_id, content=True) if version.resume_id else None
        if file is None:
            raise NotFoundError("This resume has no file.")
        return file.filename, file.content_type, file.content

    async def choose(self, user_id: uuid.UUID, version_id: uuid.UUID | None) -> ResumeVersion:
        """The resume to work with: the named one, or the newest confirmed one.

        Raises NotFoundError for an unknown one, and InvalidInputError when nothing is confirmed yet.
        """
        if version_id is not None:
            version = await self._version(user_id, version_id)
            if version.confirmed_at is None:
                raise InvalidInputError("Check this resume first. AI uses only what you confirmed.")
            return version
        latest = await self.repo.latest_confirmed(user_id)
        if latest is None:
            raise InvalidInputError("Add a resume first. AI uses only facts from your own resume.")
        return latest

    async def safe_lines(self, user_id: uuid.UUID, version: ResumeVersion) -> list[SafeLine]:
        """The lines that an AI provider may see. The contact block is left out, and the rest is cleaned."""
        data = ResumeData.model_validate({key: version.data[key] for key in ("contact", "sections")})
        user = await self.users.by_id(user_id)
        names = _names(data.contact.name, user.name if user else "")
        return [
            SafeLine(line.id or "", section.kind, line.kind, redact(line.text, names))
            for section in data.sections
            for line in section.lines
        ]

    async def safe_texts(self, user_id: uuid.UUID, texts: Sequence[str]) -> list[str]:
        """Other texts of the person, such as an email or an answer, without contact details and without their name.

        The name can be the one of the account or the one on any of their resumes.
        """
        user = await self.users.by_id(user_id)
        names = _names(user.name if user else "", *await self.repo.contact_names(user_id))
        return [redact(text, names) for text in texts]

    async def restored(
        self, user_id: uuid.UUID, version: ResumeVersion, texts: dict[str, str]
    ) -> dict[str, tuple[str, str]]:
        """For each line ID, the line as it is and its new wording with the hidden details put back.

        A wording that names a detail which the line never had is left out.
        """
        data = ResumeData.model_validate({key: version.data[key] for key in ("contact", "sections")})
        user = await self.users.by_id(user_id)
        names = _names(data.contact.name, user.name if user else "")
        found = {}
        for line in (line for section in data.sections for line in section.lines):
            if line.id in texts:
                after = put_back(texts[line.id], take_out(line.text, names)[1])
                if after is not None:
                    found[line.id] = (line.text, after)
        return found

    async def signature(self, user_id: uuid.UUID, version: ResumeVersion) -> str:
        """The name to sign a letter with: the one on the resume, or the one of the account."""
        user = await self.users.by_id(user_id)
        return str(version.data["contact"].get("name") or (user.name if user else ""))

    async def add_tailored(
        self, user_id: uuid.UUID, base: ResumeVersion, name: str, changes: list[LineChange]
    ) -> ResumeVersion:
        """Make a copy of a resume with approved changes. The base stays as it is. The caller commits.

        Raises TooManyResumesError, and InvalidInputError when a changed line is no longer in the base.
        """
        await self.repo.lock(user_id)
        await self._check_versions(user_id)
        data = ResumeData.model_validate({key: base.data[key] for key in ("contact", "sections")})
        wanted = {change.line_id: change.text for change in changes}
        sections = []
        for section in data.sections:
            lines = [
                ResumeLine(id=line.id, kind=line.kind, text=wanted.pop(line.id, line.text) if line.id else line.text)
                for line in section.lines
                if line.id not in wanted or wanted[line.id]
            ]
            sections.append(ResumeSection(kind=section.kind, title=section.title, lines=lines))
        missing = {line_id for line_id, text in wanted.items() if text}
        if missing:
            raise InvalidInputError("This resume was changed after the AI read it. Please start again.")
        values = {
            "resume_id": base.resume_id,
            "based_on_id": base.id,
            "origin": "tailored",
            "name": name[:120],
            "data": _stored(ResumeData(contact=data.contact, sections=sections), int(base.data.get("last_line", 0))),
            "confirmed_at": _now(),
        }
        return await self.repo.add(user_id, values)

    async def _version(self, user_id: uuid.UUID, version_id: uuid.UUID) -> ResumeVersion:
        version = await self.repo.get(user_id, version_id)
        if version is None:
            raise NotFoundError("That resume was not found.")
        return version

    async def _out(self, version: ResumeVersion) -> ResumeOut:
        data = ResumeData.model_validate({key: version.data[key] for key in ("contact", "sections")})
        profile = await self.profiles.get(version.user_id)
        known = {own_spelling(skill).casefold() for skill in profile.skills} if profile else set()
        file = await self.repo.file(version.user_id, version.resume_id) if version.resume_id else None
        summary = ResumeSummary.model_validate(version).model_dump(exclude={"file"})
        return ResumeOut(
            **summary,
            file=ResumeFile(filename=file.filename, content_type=file.content_type) if file else None,
            data=data,
            new_skills=[skill for skill in find_skills(resume_text(data), 60) if skill.casefold() not in known],
        )


def clean_name(filename: str) -> str:
    """Only the last part of a path, without control characters, and never empty."""
    last = PureWindowsPath(PurePosixPath(filename).name).name
    return re.sub(r"[\x00-\x1f\x7f\"\\/]+", "", last).strip()[:255] or "resume"


def _names(*names: str) -> set[str]:
    """Full names and their parts, because a text may also say only the first or last name.

    "Jan" and "Ruby" stay when they stand alone, or "12 Jan" would lose its month and "Ruby" would be no skill.
    """
    found = set()
    for name in names:
        parts = (part for part in name.split() if len(part) > 2)
        found |= {name, *(part for part in parts if part.casefold() not in MONTH and not find_skills(part))}
    return {name for name in found if name}


def _stored(data: ResumeData, used: int) -> dict[str, object]:
    """The lines, and the highest number ever given, so a deleted line's number is never used again."""
    numbers = [int(line.id[1:]) for section in data.sections for line in section.lines if line.id]
    return {**data.model_dump(mode="json"), "last_line": max([used, *numbers])}


def _now() -> datetime:
    return datetime.now(UTC)
