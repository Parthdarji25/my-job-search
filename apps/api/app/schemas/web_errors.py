"""What the web app may tell us about a crash. Every field has a narrow shape, so no text of a person fits in."""

from pydantic import Field

from app.schemas.common import RequestModel


class WebFrame(RequestModel):
    file: str = Field(max_length=300, pattern=r"^/(_next/static|\.next/server)/[\w\-./\[\]()~@%+]+\.js$")
    function: str = Field(default="", max_length=100, pattern=r"^[\w$.<>]*$")
    line: int = Field(ge=1, le=10_000_000)
    column: int = Field(ge=1, le=100_000_000)


class WebError(RequestModel):
    type: str = Field(max_length=60, pattern=r"^[A-Za-z]+$")
    # The pattern of the address, such as /applications/[id].
    page: str = Field(max_length=200, pattern=r"^/$|^(/[a-z-]+|/\[[a-z]+\])+$")
    # The place that failed comes first.
    frames: list[WebFrame] = Field(min_length=1, max_length=30)
    # The number that Next.js shows instead of the details of an error on the web server.
    digest: str = Field(default="", max_length=40, pattern=r"^[\w@]*$")
