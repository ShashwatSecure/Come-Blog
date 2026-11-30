"""FastAPI dependencies for authenticated user extraction."""

from __future__ import annotations

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.infrastructure.database import get_db
from app.modules.auth.models import User
from app.modules.auth.repository import AuthRepository
from app.modules.auth.service import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing bearer token").to_http()
    try:
        user_id = decode_access_token(credentials.credentials)
    except UnauthorizedError as exc:
        raise exc.to_http() from exc
    user = AuthRepository(db).get_user_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Authenticated user not found or inactive").to_http()
    return user
