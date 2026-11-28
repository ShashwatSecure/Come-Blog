"""Shared API dependencies."""

from app.core.security import rate_limit, require_api_key

__all__ = ["require_api_key", "rate_limit"]
