"""Workspace database repository."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.modules.workspace.models import Workspace, WorkspaceMember


class WorkspaceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, workspace_id: uuid.UUID) -> Workspace | None:
        return self.db.get(Workspace, workspace_id)

    def get_by_slug(self, slug: str) -> Workspace | None:
        return self.db.scalar(select(Workspace).where(Workspace.slug == slug))

    def get_membership(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> WorkspaceMember | None:
        return self.db.get(WorkspaceMember, (workspace_id, user_id))

    def list_for_user(self, user_id: uuid.UUID) -> list[tuple[Workspace, str]]:
        stmt = (
            select(Workspace, WorkspaceMember.role)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
            .where(WorkspaceMember.user_id == user_id)
            .order_by(Workspace.created_at.desc())
        )
        return list(self.db.execute(stmt).all())

    def list_members(self, workspace_id: uuid.UUID) -> list[WorkspaceMember]:
        stmt = (
            select(WorkspaceMember)
            .options(joinedload(WorkspaceMember.user))
            .where(WorkspaceMember.workspace_id == workspace_id)
            .order_by(WorkspaceMember.joined_at.asc())
        )
        return list(self.db.scalars(stmt).all())

    def create(self, name: str, slug: str, description: str, owner_id: uuid.UUID) -> Workspace:
        ws = Workspace(name=name, slug=slug, description=description, owner_id=owner_id)
        self.db.add(ws)
        self.db.flush()
        return ws

    def add_member(self, workspace_id: uuid.UUID, user_id: uuid.UUID, role: str) -> WorkspaceMember:
        member = WorkspaceMember(workspace_id=workspace_id, user_id=user_id, role=role)
        self.db.add(member)
        self.db.flush()
        return member
