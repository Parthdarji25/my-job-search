"""Typed domain errors. Services raise them; one handler in app.api.errors maps them to HTTP."""

from datetime import datetime


class DomainError(Exception):
    code = "error"

    def __init__(self, message: str, *, fields: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.fields = fields or {}


class NotFoundError(DomainError):
    code = "not_found"


class NotSignedInError(DomainError):
    code = "not_signed_in"


class ForbiddenOriginError(DomainError):
    code = "forbidden_origin"


class InvalidInputError(DomainError):
    code = "invalid_input"


class ConflictError(DomainError):
    code = "conflict"


class RateLimitedError(DomainError):
    code = "rate_limited"

    def __init__(self, message: str, *, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class UnavailableError(DomainError):
    code = "unavailable"


class AIUnavailableError(UnavailableError):
    """No AI provider can answer now. Every screen that shows it also offers the way by hand."""

    code = "ai_unavailable"

    def __init__(self, message: str, *, again_at: datetime | None = None) -> None:
        super().__init__(message, fields={"again_at": again_at.isoformat()} if again_at else None)
        self.again_at = again_at


class AIAnswerError(DomainError):
    """The AI answered, but twice in a form that cannot be used."""

    code = "ai_answer"


class AILimitError(DomainError):
    """A run reached one of its fixed limits: steps, calls or time."""

    code = "ai_limit"


class NoAnswerError(DomainError):
    """Another site did not answer or could not be read, while this server is fine."""

    code = "no_answer"
