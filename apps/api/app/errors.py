"""Application errors returned to clients as problem details."""


class AppError(Exception):
    """Base error. The message is safe to show to the user."""

    def __init__(self, message: str, *, code: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class RateLimitedError(AppError):
    def __init__(self, message: str, *, retry_after: int = 60) -> None:
        super().__init__(message, code="RATE_LIMITED", status_code=429)
        self.retry_after = retry_after


class ServiceUnavailableError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="SERVICE_UNAVAILABLE", status_code=503)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Sign in to continue.") -> None:
        super().__init__(message, code="UNAUTHORIZED", status_code=401)


class LoginDenied(UnauthorizedError):
    """Wrong password. The route records the attempt after this leaves the request transaction."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.failed_password = True


class ForbiddenError(AppError):
    def __init__(self, message: str = "This endpoint is only available on this machine.") -> None:
        super().__init__(message, code="FORBIDDEN", status_code=403)


class NotFoundError(AppError):
    def __init__(self, message: str = "Not found.") -> None:
        super().__init__(message, code="NOT_FOUND", status_code=404)


class ConflictError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="CONFLICT", status_code=409)


class ValidationFailed(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="VALIDATION_ERROR", status_code=422)
