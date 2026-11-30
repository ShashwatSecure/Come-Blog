"""Application domain exceptions mapped to consistent HTTP responses."""

from fastapi import HTTPException


class ComeBlogError(Exception):
    """Base error for domain and infrastructure failures."""

    status_code: int = 400
    detail: str = "Bad request"

    def __init__(self, detail: str | None = None, status_code: int | None = None) -> None:
        self.detail = detail or self.detail
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.detail)

    def to_http(self) -> HTTPException:
        return HTTPException(status_code=self.status_code, detail=self.detail)


class UnauthorizedError(ComeBlogError):
    status_code = 401
    detail = "Authentication required"


class ForbiddenError(ComeBlogError):
    status_code = 403
    detail = "You do not have permission to perform this action"


class NotFoundError(ComeBlogError):
    status_code = 404
    detail = "Resource not found"


class ConflictError(ComeBlogError):
    status_code = 409
    detail = "Resource conflict"


class ValidationError(ComeBlogError):
    status_code = 422
    detail = "Validation failed"


class ProviderError(ComeBlogError):
    status_code = 502
    detail = "AI provider request failed"
