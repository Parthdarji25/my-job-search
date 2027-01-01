"""Typed domain errors. Services raise them; one handler in app.api.errors maps them to HTTP."""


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


class NoAnswerError(DomainError):
    """Another site did not answer or could not be read, while this server is fine."""

    code = "no_answer"
