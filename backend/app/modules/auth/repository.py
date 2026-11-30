"""Authentication database repository."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import RefreshSession, User


class AuthRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_user_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower()))

    def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.get(User, user_id)

    def create_user(self, email: str, password_hash: str, full_name: str = "") -> User:
        user = User(email=email.lower(), password_hash=password_hash, full_name=full_name.strip())
        self.db.add(user)
        self.db.flush()
        return user

    def create_refresh_session(self, user_id: uuid.UUID, token_hash: str, expires_at: dt.datetime) -> RefreshSession:
        session = RefreshSession(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        self.db.add(session)
        self.db.flush()
        return session

    def get_refresh_session_by_hash(self, token_hash: str) -> RefreshSession | None:
        return self.db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
