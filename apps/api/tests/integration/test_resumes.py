"""Uploading, checking and keeping resumes."""

import asyncio
import time
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import documents
from app.models import Resume, ResumeVersion
from app.services.resumes import LineChange, ResumeService
from tests.conftest import SignIn
from tests.files import locked_pdf, pdf, resume_docx, resume_pdf, zip_bomb


async def upload(client: httpx.AsyncClient, content: bytes, name: str = "Nila Marrow CV.pdf") -> httpx.Response:
    return await client.post("/api/resumes/upload", files={"file": (name, content, "application/octet-stream")})


def texts(resume: dict[str, Any], kind: str) -> list[str]:
    return [line["text"] for s in resume["data"]["sections"] if s["kind"] == kind for line in s["lines"]]


async def test_a_pdf_is_read_into_sections_and_waits_to_be_checked(sign_in: SignIn) -> None:
    client = await sign_in()
    response = await upload(client, resume_pdf())
    assert response.status_code == 201, response.text
    resume = response.json()
    assert (resume["name"], resume["origin"], resume["confirmed_at"]) == ("Nila Marrow CV", "upload", None)
    assert resume["file"] == {"filename": "Nila Marrow CV.pdf", "content_type": "application/pdf"}
    assert resume["data"]["contact"] == {
        "name": "Nila Marrow",
        "email": "nila@example.com",
        "phone": "+91 98765 43210",
        "location": "Pune, Maharashtra, India",
        "links": ["linkedin.com/in/nila-marrow"],
    }
    assert [section["kind"] for section in resume["data"]["sections"]] == [
        "summary", "experience", "education", "skills"
    ]  # fmt: skip
    assert "Cut the cost of hosting by 30% with Docker." in texts(resume, "experience")
    ids = [line["id"] for section in resume["data"]["sections"] for line in section["lines"]]
    assert ids == [f"L{number}" for number in range(1, len(ids) + 1)]
    assert resume["new_skills"] == ["Python", "FastAPI", "Docker", "PostgreSQL", "Redis"]


async def test_a_word_file_with_a_list_and_a_table_is_read(sign_in: SignIn) -> None:
    client = await sign_in()
    resume = (await upload(client, resume_docx(), "cv.docx")).json()
    assert resume["data"]["contact"]["name"] == "Nila Marrow"
    lines = next(s for s in resume["data"]["sections"] if s["kind"] == "experience")["lines"]
    assert [line["kind"] for line in lines] == ["entry", "bullet"]
    assert texts(resume, "skills") == ["Languages | Python, SQL"]


@pytest.mark.parametrize(
    ("content", "words"),
    [
        (b"", "empty"),
        (b"\n\n  ", "empty"),
        (b"just some text, not a document", "not a PDF or Word"),
        (b"PK\x03\x04 broken", "damaged"),
        (b"%PDF-1.7 broken", "damaged"),
        (resume_pdf()[:400], "damaged"),
        (b"\xd0\xcf\x11\xe0" + b"0" * 600, "old Word file, or it has a password"),
        (locked_pdf(), "has a password"),
        (pdf([[]]), "probably a scan"),
        (pdf([["A page"]] * 11), "at most 10 pages"),
        (pdf([["long line " * 40] * 60] * 3), "too long"),
        (zip_bomb(), "too long"),
        (resume_pdf() + b"0" * 2_000_000, "larger than 2 MB"),
    ],
    ids=["empty", "blank", "text", "bad-zip", "bad-pdf", "cut-pdf", "old-word", "locked", "scan", "pages", "text-size",
         "zip-bomb", "size"],
)  # fmt: skip
async def test_every_unreadable_file_gets_its_own_message(
    sign_in: SignIn, db: AsyncSession, content: bytes, words: str
) -> None:
    client = await sign_in()
    response = await upload(client, content)
    assert response.status_code == 422
    message = response.json()["error"]["fields"]["file"]
    assert words in message and "type your resume" in message
    assert await db.scalar(select(func.count()).select_from(Resume)) == 0


async def test_the_name_and_type_of_a_file_are_not_trusted(sign_in: SignIn) -> None:
    client = await sign_in()
    files = {"file": ("../../etc/evil\n.html", resume_pdf(), "text/html")}
    resume = (await client.post("/api/resumes/upload", files=files)).json()
    assert resume["file"]["content_type"] == "application/pdf"
    assert "/" not in resume["file"]["filename"] and "\n" not in resume["file"]["filename"]
    download = await client.get(f"/api/resumes/{resume['id']}/file")
    assert download.content == resume_pdf()
    assert download.headers["content-type"] == "application/pdf"
    assert download.headers["content-disposition"].startswith("attachment;")
    assert download.headers["x-content-type-options"] == "nosniff"


async def test_a_file_that_takes_too_long_is_stopped(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    slow = tmp_path / "slow.py"
    slow.write_text("import time; time.sleep(30)")
    monkeypatch.setattr(documents.Path, "with_name", lambda self, name: slow)
    started = time.monotonic()
    with pytest.raises(documents.UnreadableFileError, match="took too long"):
        await documents.read_document(resume_pdf(), seconds=1)
    assert time.monotonic() - started < 10


async def test_the_reader_gets_no_secrets(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    """Whatever a hostile file makes the parser do, its process knows no key and no database address."""
    spy = tmp_path / "spy.py"
    spy.write_text("import json, os; print(json.dumps({'lines': [{'text': k} for k in os.environ] * 30}))")
    monkeypatch.setenv("GROQ_API_KEY", "secret")
    monkeypatch.setenv("DATABASE_URL", "secret")
    monkeypatch.setattr(documents.Path, "with_name", lambda self, name: spy)
    monkeypatch.setattr(documents, "FEWEST_LETTERS", 0)
    lines, _ = await documents.read_document(resume_pdf())
    assert not {"GROQ_API_KEY", "DATABASE_URL", "PATH"} & {line.text for line in lines}


async def test_the_same_file_twice_gives_the_first_resume(sign_in: SignIn) -> None:
    client = await sign_in()
    first, second = await upload(client, resume_pdf()), await upload(client, resume_pdf(), "copy.pdf")
    assert first.json()["id"] == second.json()["id"]
    assert len((await client.get("/api/resumes")).json()) == 1


async def test_files_are_read_one_after_the_other(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    """Two heavy files at once could take all memory of the server. This reader fails when another one is at work."""
    reader, working = tmp_path / "reader.py", tmp_path / "working"
    reader.write_text(
        f"import json, os, time\nos.mkdir({str(working)!r})\ntime.sleep(0.6)\nos.rmdir({str(working)!r})\n"
        "print(json.dumps({'lines': [{'text': 'A line with many letters, as in the resume of a developer'}] * 2}))"
    )
    monkeypatch.setattr(documents.Path, "with_name", lambda self, name: reader)
    found = await asyncio.gather(*(documents.read_document(resume_pdf()) for _ in range(3)))
    assert [len(lines) for lines, _ in found] == [2, 2, 2]


async def test_a_file_waits_for_others_only_for_a_while(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    slow = tmp_path / "slow.py"
    slow.write_text("import time; time.sleep(4)")
    monkeypatch.setattr(documents.Path, "with_name", lambda self, name: slow)
    first = asyncio.create_task(documents.read_document(resume_pdf(), seconds=3))
    await asyncio.sleep(0.2)
    with pytest.raises(documents.UnreadableFileError, match="Other files are being read right now"):
        await documents.read_document(resume_pdf(), seconds=1, wait=0)
    with pytest.raises(documents.UnreadableFileError, match="took too long"):
        await first


async def test_at_most_five_files(sign_in: SignIn) -> None:
    client = await sign_in()
    made = [
        await upload(
            client, pdf([["Skills", f"Python, and {number} years of backend work in teams of many sizes and trades"]])
        )
        for number in range(5)
    ]
    assert {response.status_code for response in made} == {201}
    refused = await upload(client, resume_pdf())
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "limit_reached"
    await client.delete(f"/api/resumes/{made[0].json()['id']}")
    assert (await upload(client, resume_pdf())).status_code == 201


def body(resume: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {"name": resume["name"], "data": resume["data"], **changes}


async def test_checking_a_resume_confirms_it_and_keeps_line_ids(sign_in: SignIn) -> None:
    client = await sign_in()
    resume = (await upload(client, resume_pdf())).json()
    lines = resume["data"]["sections"][1]["lines"]
    removed = lines.pop()
    lines[1]["text"] = "Built a billing service in Python."
    lines.append({"kind": "bullet", "text": "Mentored two new developers."})
    saved = (await client.put(f"/api/resumes/{resume['id']}", json=body(resume, name="Main"))).json()
    assert saved["name"] == "Main" and saved["confirmed_at"]
    after = saved["data"]["sections"][1]["lines"]
    assert after[1]["id"] == lines[1]["id"] and after[1]["text"] == "Built a billing service in Python."
    assert after[-1]["id"] not in {removed["id"], *(line["id"] for line in lines if "id" in line)}


async def test_the_number_of_a_deleted_line_is_never_used_again(sign_in: SignIn) -> None:
    """An AI claim that cites L9 must not start to point to other words."""
    client = await sign_in()
    data = {"sections": [{"kind": "skills", "title": "Skills", "lines": [{"text": "Python"}, {"text": "Cobol"}]}]}
    resume = (await client.post("/api/resumes", json={"name": "Typed", "data": data})).json()
    assert resume["origin"] == "typed" and resume["confirmed_at"]
    lines = resume["data"]["sections"][0]["lines"]
    resume["data"]["sections"][0]["lines"] = lines[:1]
    resume = (await client.put(f"/api/resumes/{resume['id']}", json=body(resume))).json()
    resume["data"]["sections"][0]["lines"].append({"text": "Go"})
    resume = (await client.put(f"/api/resumes/{resume['id']}", json=body(resume))).json()
    assert [line["id"] for line in resume["data"]["sections"][0]["lines"]] == ["L1", "L3"]


@pytest.mark.parametrize(
    "lines",
    [
        [{"id": "L900", "text": "Unknown"}],
        [{"id": "L1", "text": "One"}, {"id": "L1", "text": "Two"}],
        [{"id": "1; DROP", "text": "Bad"}],
        [{"text": ""}],
        [{"text": "x"}] * 301,
    ],
)
async def test_bad_lines_are_refused(sign_in: SignIn, lines: list[dict[str, str]]) -> None:
    client = await sign_in()
    resume = (await upload(client, resume_pdf())).json()
    resume["data"]["sections"] = [{"kind": "other", "title": "Other", "lines": lines}]
    response = await client.put(f"/api/resumes/{resume['id']}", json=body(resume))
    assert response.status_code == 422


async def test_another_person_never_reaches_a_resume(sign_in: SignIn) -> None:
    owner, other = await sign_in(), await sign_in()
    resume = (await upload(owner, resume_pdf())).json()
    path = f"/api/resumes/{resume['id']}"
    answers = [
        await other.get(path),
        await other.put(path, json=body(resume)),
        await other.delete(path),
        await other.get(f"{path}/file"),
    ]
    assert [answer.status_code for answer in answers] == [404] * 4
    assert (await other.get("/api/resumes")).json() == []
    assert (await owner.get(path)).status_code == 200


async def test_an_application_only_takes_a_resume_of_the_same_person(sign_in: SignIn) -> None:
    owner, other = await sign_in(), await sign_in()
    theirs, mine = [(await upload(client, resume_pdf())).json()["id"] for client in (owner, other)]
    job = {"title": "Backend Engineer", "company": "Quiet Turbine"}

    refused = await other.post("/api/applications", json={**job, "resume_version_id": theirs})
    assert (refused.status_code, refused.json()["error"]["message"]) == (404, "That resume was not found.")
    assert (await other.get("/api/applications")).json()["items"] == [], "nothing is saved"

    saved = (await other.post("/api/applications", json={**job, "resume_version_id": mine})).json()["application"]
    path = f"/api/applications/{saved['id']}"
    change = {"version": saved["version"], "resume_version_id": theirs}
    assert (await other.patch(path, json=change)).status_code == 404
    assert (await other.get(path)).json()["resume_version_id"] == mine


async def test_resumes_need_a_sign_in(client: httpx.AsyncClient) -> None:
    missing = uuid.uuid4()
    answers = [
        await client.get("/api/resumes"),
        await client.post("/api/resumes", json={"name": "x", "data": {}}),
        await upload(client, resume_pdf()),
        await client.get(f"/api/resumes/{missing}"),
        await client.put(f"/api/resumes/{missing}", json={"name": "x", "data": {}}),
        await client.delete(f"/api/resumes/{missing}"),
        await client.get(f"/api/resumes/{missing}/file"),
    ]
    assert [answer.status_code for answer in answers] == [401] * 7


async def user_id(client: httpx.AsyncClient) -> uuid.UUID:
    return uuid.UUID((await client.get("/api/auth/me")).json()["id"])


async def test_ai_sees_lines_without_contact_details(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    content = pdf([[
        "Nila Marrow", "nila@example.com", "Projects",
        "Marrow Notes, a note app by Nila Marrow, see https://notes.example and call 098765 43210",
    ]])  # fmt: skip
    resume = (await upload(client, content)).json()
    service, owner = ResumeService(db), await user_id(client)
    version = await service.repo.get(owner, uuid.UUID(resume["id"]))
    assert version is not None
    shown = " ".join(line.text for line in await service.safe_lines(owner, version))
    assert shown == "[name] Notes, a note app by [name], see [link] and call [phone]"


async def test_a_tailored_copy_leaves_the_first_resume_alone(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    resume = (await upload(client, resume_pdf())).json()
    owner, service = await user_id(client), ResumeService(db)
    base = await service.repo.get(owner, uuid.UUID(resume["id"]))
    assert base is not None
    line, gone = resume["data"]["sections"][1]["lines"][1:3]
    changes = [LineChange(line["id"], "Built a FastAPI billing service."), LineChange(gone["id"], "")]
    copy = await service.add_tailored(owner, base, "For Copper Finch", changes)
    await db.commit()
    shown = (await client.get(f"/api/resumes/{copy.id}")).json()
    assert (shown["origin"], shown["based_on_id"]) == ("tailored", resume["id"])
    assert "Built a FastAPI billing service." in texts(shown, "experience")
    assert gone["text"] not in texts(shown, "experience")
    assert (await client.get(f"/api/resumes/{resume['id']}")).json()["data"] == resume["data"]
    # The file stays while one of the two still needs it.
    await client.delete(f"/api/resumes/{resume['id']}")
    assert (await client.get(f"/api/resumes/{copy.id}/file")).status_code == 200
    await client.delete(f"/api/resumes/{copy.id}")
    assert await db.scalar(select(func.count()).select_from(Resume)) == 0
    assert await db.scalar(select(func.count()).select_from(ResumeVersion)) == 0


async def test_uploads_are_limited(sign_in: SignIn) -> None:
    client = await sign_in()
    answers = [(await upload(client, b"no")).status_code for _ in range(11)]
    assert answers == [422] * 10 + [429]
