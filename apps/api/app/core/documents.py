"""Checks an uploaded file by its content and reads its text in a separate process."""

import asyncio
import io
import json
import os
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from app.core.errors import InvalidInputError

MAX_BYTES = 2_000_000
MAX_PAGES = 10
MAX_CHARACTERS = 40_000
SECONDS = 15
FEWEST_LETTERS = 60
WORD_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
BY_HAND = "You can also type your resume in."

MESSAGES = {
    "too_large": f"This file is larger than {MAX_BYTES // 1_000_000} MB. Save a smaller copy. {BY_HAND}",
    "empty": f"This file is empty. Choose another file. {BY_HAND}",
    "type": f"This is not a PDF or Word (.docx) file. {BY_HAND}",
    "old_word": f"This is an old Word file, or it has a password. Save it as .docx without a password. {BY_HAND}",
    "encrypted": f"This PDF has a password. Save a copy without one. {BY_HAND}",
    "corrupt": f"This file is damaged and could not be read. Save it again or choose another file. {BY_HAND}",
    "scan": f"This file has no text in it, so it is probably a scan or a picture. Save it from Word as PDF. {BY_HAND}",
    "too_long": f"This file is too long for a resume. Use at most {MAX_PAGES} pages. {BY_HAND}",
    "slow": f"Reading this file took too long. Save it again as a simple PDF. {BY_HAND}",
}


@dataclass(frozen=True)
class Line:
    """One line of a document. Word files also say whether it is a list entry."""

    text: str
    bullet: bool = False


class UnreadableFileError(InvalidInputError):
    """A file we cannot use. The message says why and names the way by hand."""

    def __init__(self, problem: str) -> None:
        super().__init__(MESSAGES[problem], fields={"file": MESSAGES[problem]})
        self.problem = problem


def file_type(data: bytes) -> tuple[Literal["pdf", "docx"], str]:
    """Look at the content, because a file name can say anything. Raises UnreadableFileError."""
    if not data.strip(b"\x00\r\n\t "):
        raise UnreadableFileError("empty")
    if b"%PDF-" in data[:1024]:
        return "pdf", "application/pdf"
    if data.startswith(b"\xd0\xcf\x11\xe0"):
        raise UnreadableFileError("old_word")
    if data.startswith(b"PK"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as package:
                if "word/document.xml" in package.namelist():
                    return "docx", WORD_TYPE
        except zipfile.BadZipFile:
            raise UnreadableFileError("corrupt") from None
    raise UnreadableFileError("type")


async def read_document(data: bytes, *, seconds: int = SECONDS) -> tuple[list[Line], str]:
    """Return the lines of a PDF or Word file and its content type. Raises UnreadableFileError."""
    if len(data) > MAX_BYTES:
        raise UnreadableFileError("too_large")
    kind, content_type = file_type(data)
    answer = await asyncio.to_thread(_run, kind, data, seconds)
    if problem := answer.get("problem"):
        raise UnreadableFileError(problem)
    lines = [
        Line(" ".join(line["text"].replace("\x00", "").split()), bool(line.get("bullet"))) for line in answer["lines"]
    ]
    if sum(character.isalpha() for line in lines for character in line.text) < FEWEST_LETTERS:
        raise UnreadableFileError("scan" if kind == "pdf" else "empty")
    return lines, content_type


# region: separate-process
def _run(kind: str, data: bytes, seconds: int) -> dict[str, Any]:
    """Start the reader with an empty environment, so a parser that is tricked finds no key to steal."""
    needed = {name: os.environ[name] for name in ("SYSTEMROOT",) if name in os.environ}
    script = str(Path(__file__).with_name("read_document.py"))
    command = [sys.executable, "-I", "-X", "utf8", script, kind, str(MAX_PAGES), str(MAX_CHARACTERS), str(seconds)]
    try:
        done = subprocess.run(command, input=data, capture_output=True, env=needed, timeout=seconds, check=False)  # noqa: S603
    except subprocess.TimeoutExpired:
        return {"problem": "slow"}
    if done.returncode != 0:
        return {"problem": "corrupt"}
    answer: dict[str, Any] = json.loads(done.stdout)
    return answer


# endregion: separate-process
