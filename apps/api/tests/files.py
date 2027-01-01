"""Builds small PDF and Word files for tests, so no real resume is stored in the repository."""

import io
import zipfile
from collections.abc import Sequence

from docx import Document
from pypdf import PdfReader, PdfWriter

RESUME = """NILA MARROW
Senior Backend Developer
Pune, Maharashtra, India | nila@example.com | +91 98765 43210 | linkedin.com/in/nila-marrow
SUMMARY
Backend developer with 6 years of experience in Python.
WORK EXPERIENCE
Senior Developer, Copper Finch Labs Jan 2022 - Present
\u2022 Built a billing service in Python and FastAPI for 2 million requests a day.
\u2022 Cut the cost of hosting by 30% with Docker.
Developer, Juniper Kettle Jul 2019 - Dec 2021
\u2022 Moved 14 reports from spreadsheets to PostgreSQL.
EDUCATION
B.E. Computer Engineering, Fictional Institute of Technology, 2015 - 2019
TECHNICAL SKILLS
Python, FastAPI, PostgreSQL, Redis, Docker
"""


def pdf(pages: Sequence[Sequence[str]]) -> bytes:
    """A plain PDF with one text line per string."""
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    font = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    objects.append(font)
    kids = []
    for lines in pages:
        text = b"BT /F1 10 Tf 40 800 Td 14 TL "
        for line in lines:
            safe = line.encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
            text += b"(" + safe + b") Tj T* "
        text += b"ET"
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(text), text))
        content = len(objects)
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R "
            b"/Resources << /Font << /F1 3 0 R >> >> >>" % content
        )
        kids.append(b"%d 0 R" % len(objects))
    objects[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(kids))
    out, places = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, 1):
        places.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for place in places:
        out += b"%010d 00000 n \n" % place
    out += b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, start)
    return bytes(out)


def resume_pdf() -> bytes:
    return pdf([RESUME.splitlines()])


def locked_pdf() -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(resume_pdf())))
    writer.encrypt("secret", algorithm="RC4-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def resume_docx() -> bytes:
    """With real headings, a list and a table, which is how many people write their skills."""
    document = Document()
    document.add_paragraph("Nila Marrow")
    document.add_paragraph("nila@example.com, Pune")
    document.add_heading("Work Experience", level=1)
    document.add_paragraph("Senior Developer, Copper Finch Labs, Jan 2022 - Present")
    document.add_paragraph("Built a billing service in Python and FastAPI.", style="List Bullet")
    document.add_heading("Skills", level=1)
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Languages"
    table.rows[0].cells[1].text = "Python, SQL"
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def zip_bomb() -> bytes:
    """A Word file of a few kilobytes that unpacks to 60 MB."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", "<Types/>")
        package.writestr("word/document.xml", b"\0" * 60_000_000)
    return out.getvalue()
