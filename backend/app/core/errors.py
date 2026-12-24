from __future__ import annotations


class AppError(Exception):
    """Base domain/application error with explicit HTTP status and error code."""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int = 400,
        headers: dict[str, str] | None = None,
        details: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.headers = headers or {}
        self.details = details or {}


class ValidationDomainError(AppError):
    def __init__(
        self, message: str, code: str = "VALIDATION_ERROR", details: dict[str, object] | None = None
    ) -> None:
        super().__init__(message=message, code=code, status_code=422, details=details)


class ConflictError(AppError):
    def __init__(self, message: str, code: str = "CONFLICT") -> None:
        super().__init__(message=message, code=code, status_code=409)


class UnauthorizedError(AppError):
    def __init__(self, message: str, code: str = "UNAUTHORIZED") -> None:
        super().__init__(message=message, code=code, status_code=401)


class ForbiddenError(AppError):
    def __init__(self, message: str, code: str = "FORBIDDEN") -> None:
        super().__init__(message=message, code=code, status_code=403)


class AccountLockedError(AppError):
    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(
            message=message,
            code="ACCOUNT_LOCKED",
            status_code=423,
            headers={"Retry-After": str(max(1, retry_after))},
            details={"retry_after_seconds": max(1, retry_after)},
        )


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", code: str = "NOT_FOUND") -> None:
        super().__init__(message=message, code=code, status_code=404)
