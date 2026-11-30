"""Authentication service: Argon2id password hashing, JWT access tokens, rotating refresh sessions."""

from __future__ import annotations

import datetime as dt
import hashlib
import secrets
import uuid

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.modules.auth.models import User
from app.modules.auth.repository import AuthRepository

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(user_id: uuid.UUID) -> str:
    now = dt.datetime.now(dt.UTC)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + dt.timedelta(minutes=settings.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> uuid.UUID:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired access token") from exc
    if payload.get("type") != "access" or not payload.get("sub"):
        raise UnauthorizedError("Invalid access token payload")
    try:
        return uuid.UUID(str(payload["sub"]))
    except ValueError as exc:
        raise UnauthorizedError("Invalid subject in token") from exc


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AuthRepository(db)

    def register(self, email: str, password: str, full_name: str = "") -> tuple[User, str, str]:
        if self.repo.get_user_by_email(email) is not None:
            raise ConflictError("Email is already registered")
        user = self.repo.create_user(email=email, password_hash=hash_password(password), full_name=full_name)
        access, refresh = self._issue_tokens(user)
        self.db.commit()
        self.db.refresh(user)
        return user, access, refresh

    def login(self, email: str, password: str) -> tuple[User, str, str]:
        user = self.repo.get_user_by_email(email)
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            raise UnauthorizedError("Invalid email or password")
        access, refresh = self._issue_tokens(user)
        self.db.commit()
        return user, access, refresh

    def refresh(self, raw_refresh_token: str) -> tuple[User, str, str]:
        if not raw_refresh_token:
            raise UnauthorizedError("Missing refresh token")
        session = self.repo.get_refresh_session_by_hash(_hash_token(raw_refresh_token))
        if session is None or session.revoked_at is not None:
            raise UnauthorizedError("Invalid or revoked refresh session")
        expires_at = session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=dt.UTC)
        if expires_at < dt.datetime.now(dt.UTC):
            raise UnauthorizedError("Refresh session has expired")
        user = self.repo.get_user_by_id(session.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User account inactive or missing")
        session.revoked_at = dt.datetime.now(dt.UTC)
        access, new_refresh = self._issue_tokens(user)
        self.db.commit()
        return user, access, new_refresh

    def logout(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        session = self.repo.get_refresh_session_by_hash(_hash_token(raw_refresh_token))
        if session is not None and session.revoked_at is None:
            session.revoked_at = dt.datetime.now(dt.UTC)
            self.db.commit()

    def _issue_tokens(self, user: User) -> tuple[str, str]:
        access = create_access_token(user.id)
        raw_refresh = secrets.token_urlsafe(48)
        expires_at = dt.datetime.now(dt.UTC) + dt.timedelta(days=settings.refresh_token_expire_days)
        self.repo.create_refresh_session(user.id, _hash_token(raw_refresh), expires_at)
        return access, raw_refresh
