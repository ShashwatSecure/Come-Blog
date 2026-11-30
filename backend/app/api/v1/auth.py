"""Authentication API v1 routes."""

from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import rate_limit
from app.core.config import settings
from app.core.exceptions import ComeBlogError
from app.infrastructure.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.auth.schemas import AuthTokenResponse, LoginRequest, RefreshRequest, RegisterRequest, UserResponse
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])
REFRESH_COOKIE = "comeblog_refresh"


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1/auth",
    )


def _token_payload(user: User, access: str, refresh: str) -> AuthTokenResponse:
    return AuthTokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


@router.post("/register", status_code=201, summary="Register a new user", dependencies=[Depends(rate_limit)])
def register(req: RegisterRequest, response: Response, db: Session = Depends(get_db)) -> AuthTokenResponse:
    try:
        user, access, refresh = AuthService(db).register(req.email, req.password, req.full_name)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    _set_refresh_cookie(response, refresh)
    return _token_payload(user, access, refresh)


@router.post("/login", summary="Authenticate with email and password", dependencies=[Depends(rate_limit)])
def login(req: LoginRequest, response: Response, db: Session = Depends(get_db)) -> AuthTokenResponse:
    try:
        user, access, refresh = AuthService(db).login(req.email, req.password)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    _set_refresh_cookie(response, refresh)
    return _token_payload(user, access, refresh)


@router.post("/refresh", summary="Rotate refresh session and issue new access token")
def refresh_tokens(
    response: Response,
    req: RefreshRequest | None = None,
    cookie_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    raw = (req.refresh_token if req else None) or cookie_token or ""
    try:
        user, access, new_refresh = AuthService(db).refresh(raw)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    _set_refresh_cookie(response, new_refresh)
    return _token_payload(user, access, new_refresh)


@router.post("/logout", status_code=204, summary="Revoke refresh session and clear cookie")
def logout(
    response: Response,
    req: RefreshRequest | None = None,
    cookie_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    db: Session = Depends(get_db),
) -> None:
    raw = (req.refresh_token if req else None) or cookie_token
    AuthService(db).logout(raw)
    response.delete_cookie(key=REFRESH_COOKIE, path="/api/v1/auth")


@router.get("/me", summary="Get current authenticated user")
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
