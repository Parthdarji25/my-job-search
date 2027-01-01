"""Reads a pasted job link through the official API of Greenhouse, Lever or Ashby."""

import re
from urllib.parse import parse_qs, urlsplit

import httpx

from app.core.errors import NoAnswerError, NotFoundError
from app.schemas.jobs import LinkFields
from app.sources.base import JobIn
from app.sources.http import SourceClient, SourceError
from app.sources.registry import BOARDS, HOSTS, PAUSE, companies

GREENHOUSE_HOSTS = {
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "boards.eu.greenhouse.io",
    "job-boards.eu.greenhouse.io",
}
BOARD = re.compile(r"[A-Za-z0-9][\w.%-]{0,99}")
JOB_ID = re.compile(r"[A-Za-z0-9-]{1,64}")


def parse_job_link(url: str) -> tuple[str, str, str] | None:
    """Return source, board and job ID for a supported link, or None. Only these parts ever reach a request."""
    parts = urlsplit(url)
    host, path = (parts.hostname or "").removeprefix("www."), [p for p in parts.path.split("/") if p]
    found: tuple[str, str, str] | None = None
    if host in GREENHOUSE_HOSTS:
        query = parse_qs(parts.query)
        if len(path) >= 3 and path[1] == "jobs":
            found = ("greenhouse", path[0], path[2])
        elif path[:2] == ["embed", "job_app"] and query.get("for") and query.get("token"):
            found = ("greenhouse", query["for"][0], query["token"][0])
    elif host == "jobs.lever.co" and len(path) >= 2:
        found = ("lever", path[0], path[1])
    elif host == "jobs.ashbyhq.com" and len(path) >= 2:
        found = ("ashby", path[0], path[1])
    if found is None or not BOARD.fullmatch(found[1]) or ".." in found[1] or not JOB_ID.fullmatch(found[2]):
        return None
    return found


class JobLinkService:
    """Fills the Add form from a link. It saves nothing."""

    def __init__(self, http: httpx.AsyncClient) -> None:
        # A person is waiting, so one quick try. They can press the button again.
        self.client = SourceClient(http, HOSTS, pause=PAUSE, attempts=1, timeout=10.0)

    async def read(self, url: str) -> LinkFields:
        """Read a Greenhouse, Lever or Ashby link. Any other link is returned as not supported and never fetched.

        Raises NotFoundError when the job is gone, and NoAnswerError when the source does not answer.
        """
        parsed = parse_job_link(url)
        if parsed is None:
            return LinkFields(supported=False, url=url)
        source, board, job_id = parsed
        names = {str(c["token"]).lower(): str(c["name"]) for c in companies()[source]}
        adapter = BOARDS[source](self.client, board, company=names.get(board.lower(), ""))
        try:
            job = adapter.normalize(await adapter.one(job_id))
        except SourceError as error:
            if "404" in str(error):
                raise NotFoundError("This job is no longer listed. Paste the job text instead.") from error
            raise NoAnswerError(f"{adapter.info.label} did not answer. Try again, or type the details.") from error
        except (KeyError, TypeError, AttributeError, ValueError) as error:
            raise NoAnswerError("This link could not be read. Type the details instead.") from error
        return _fields(job, url, adapter.info.label)


def _fields(job: JobIn, url: str, label: str) -> LinkFields:
    return LinkFields(
        supported=True,
        url=url,
        title=job.title,
        company=job.company,
        location=job.location,
        work_mode="remote" if job.remote else None,
        employment_type=job.employment_type,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        salary_period=job.salary_period,
        source=label,
        description=job.text[:50_000] or None,
    )
