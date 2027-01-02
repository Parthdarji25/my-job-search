"""Reads the text of one PDF or Word file. Runs as its own process, started by app.core.documents.

A damaged or hostile file can make a parser hang or use all memory. Here it can only stop this process, which has no
settings, no keys and no database. The file comes in on standard input; one line of JSON goes out.
"""

import io
import json
import logging
import sys
import zipfile
from collections.abc import Iterator

# region: limits
# A usual resume needs 33 MB. A hostile file fills every limit, and the server itself needs room too in its 512 MB.
MEMORY = 192 * 1024 * 1024
MAX_UNPACKED = 30_000_000
MAX_PARTS = 2_000


def limit_resources(seconds: int) -> None:
    """Not on Windows, where only the time limit of the parent process applies."""
    if sys.platform == "win32":
        return
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))


# endregion: limits


class UnreadableError(Exception):
    """Carries the name of the problem, which the parent turns into a message."""


def pdf_lines(data: bytes, max_pages: int) -> Iterator[dict[str, object]]:
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise UnreadableError("encrypted")
        pages = len(reader.pages)
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
        raise UnreadableError("corrupt") from error
    if pages > max_pages:
        raise UnreadableError("too_long")
    for page in reader.pages:
        try:
            text = page.extract_text()
        except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
            raise UnreadableError("corrupt") from error
        for line in text.splitlines():
            yield {"text": line}
        yield {"text": ""}


def docx_lines(data: bytes) -> Iterator[dict[str, object]]:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            parts = package.infolist()
            # A small file can unpack to gigabytes, so look at the sizes before unpacking anything.
            if len(parts) > MAX_PARTS or sum(part.file_size for part in parts) > MAX_UNPACKED:
                raise UnreadableError("too_long")
        document = Document(io.BytesIO(data))
    except UnreadableError:
        raise
    except Exception as error:
        raise UnreadableError("corrupt") from error

    def is_bullet(paragraph: Paragraph) -> bool:
        style = (paragraph.style.name or "") if paragraph.style is not None else ""
        numbered = paragraph._p.pPr is not None and paragraph._p.pPr.numPr is not None
        return numbered or style.startswith("List")

    def block_lines(block: Paragraph | Table) -> Iterator[dict[str, object]]:
        if isinstance(block, Paragraph):
            for number, text in enumerate(block.text.split("\n")):
                yield {"text": text, "bullet": is_bullet(block) and not number}
            return
        for row in block.rows:
            # A merged cell is listed once per column it covers.
            cells = list({cell._tc: cell for cell in row.cells}.values())
            inside = [[line for inner in cell.iter_inner_content() for line in block_lines(inner)] for cell in cells]
            filled = [[line for line in lines if str(line["text"]).strip()] for lines in inside]
            if all(len(lines) <= 1 for lines in filled):
                # "Languages" next to "Python, SQL" is one line of a resume, not a heading with a line under it.
                yield {"text": " | ".join(str(line["text"]).strip() for lines in filled for line in lines)}
            else:
                for lines in inside:
                    yield from lines

    for block in document.iter_inner_content():
        yield from block_lines(block)


def main() -> None:
    kind, max_pages, max_characters, seconds = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    limit_resources(seconds)
    logging.disable(logging.CRITICAL)
    data = sys.stdin.buffer.read()
    lines: list[dict[str, object]] = []
    size = 0
    try:
        for line in pdf_lines(data, max_pages) if kind == "pdf" else docx_lines(data):
            size += len(str(line["text"]))
            if size > max_characters:
                raise UnreadableError("too_long")
            lines.append(line)
        answer: dict[str, object] = {"lines": lines}
    except UnreadableError as error:
        answer = {"problem": str(error)}
    except (MemoryError, RecursionError):
        answer = {"problem": "corrupt"}
    sys.stdout.buffer.write(json.dumps(answer).encode())


if __name__ == "__main__":
    main()
