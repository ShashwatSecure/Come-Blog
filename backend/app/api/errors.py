"""Shared OpenAPI error response definitions."""

from app.models.api import ErrorResponse

AUTH: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse, "description": "Missing or invalid X-API-Key."}
}
LIMITED: dict[int | str, dict[str, object]] = {
    429: {"model": ErrorResponse, "description": "Rate or queue limit hit; see Retry-After."}
}
NOT_FOUND: dict[int | str, dict[str, object]] = {
    404: {"model": ErrorResponse, "description": "No such resource."}
}
