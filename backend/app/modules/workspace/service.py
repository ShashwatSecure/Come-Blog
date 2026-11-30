"""Workspace service and RBAC authorization helpers."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.modules.auth.repository import AuthRepository
from app.modules.workspace.models import ROLE_RANK, Workspace, WorkspaceMember, WorkspaceRole
from app.modules.workspace.repository import WorkspaceRepository
from app.utils.text import make_slug


class WorkspaceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = WorkspaceRepository(db)
        self.auth_repo = AuthRepository(db)

    def require_role(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, min_role: str = WorkspaceRole.VIEWER
    ) -> tuple[Workspace, WorkspaceMember]:
        workspace = self.repo.get_by_id(workspace_id)
        if workspace is None:
            raise NotFoundError("Workspace not found")
        member = self.repo.get_membership(workspace_id, user_id)
        if member is None:
            raise ForbiddenError("You do not have access to this workspace")
        if ROLE_RANK.get(member.role, 0) < ROLE_RANK.get(min_role, 0):
            raise ForbiddenError(f"Role '{member.role}' cannot perform this action; requires '{min_role}'")
        return workspace, member

    def create_workspace(self, user_id: uuid.UUID, name: str, description: str = "") -> tuple[Workspace, str]:
        base_slug = make_slug(name, 80)
        slug = base_slug
        n = 2
        while self.repo.get_by_slug(slug) is not None:
            slug = f"{base_slug}-{n}"
            n += 1
        ws = self.repo.create(name=name.strip(), slug=slug, description=description.strip(), owner_id=user_id)
        self.repo.add_member(ws.id, user_id, WorkspaceRole.OWNER)
        self.db.commit()
        self.db.refresh(ws)
        return ws, WorkspaceRole.OWNER

    def list_workspaces(self, user_id: uuid.UUID) -> list[tuple[Workspace, str]]:
        return self.repo.list_for_user(user_id)

    def get_workspace(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> tuple[Workspace, str]:
        ws, member = self.require_role(workspace_id, user_id, WorkspaceRole.VIEWER)
        return ws, member.role

    def update_workspace(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, name: str | None = None, description: str | None = None
    ) -> tuple[Workspace, str]:
        ws, member = self.require_role(workspace_id, user_id, WorkspaceRole.ADMIN)
        if name is not None:
            ws.name = name.strip()
        if description is not None:
            ws.description = description.strip()
        self.db.commit()
        self.db.refresh(ws)
        return ws, member.role

    def invite_member(self, workspace_id: uuid.UUID, actor_id: uuid.UUID, email: str, role: str) -> WorkspaceMember:
        _, actor = self.require_role(workspace_id, actor_id, WorkspaceRole.ADMIN)
        if role == WorkspaceRole.ADMIN and actor.role != WorkspaceRole.OWNER:
            raise ForbiddenError("Only workspace owners can assign ADMIN role")
        target = self.auth_repo.get_user_by_email(email)
        if target is None:
            raise NotFoundError("No user found with that email")
        existing = self.repo.get_membership(workspace_id, target.id)
        if existing is not None:
            if existing.role == WorkspaceRole.OWNER:
                raise ConflictError("Cannot change role of workspace owner")
            existing.role = role
            self.db.commit()
            self.db.refresh(existing)
            return existing
        member = self.repo.add_member(workspace_id, target.id, role)
        self.db.commit()
        self.db.refresh(member)
        return member

    def list_members(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> list[WorkspaceMember]:
        self.require_role(workspace_id, user_id, WorkspaceRole.VIEWER)
        return self.repo.list_members(workspace_id)

    def remove_member(self, workspace_id: uuid.UUID, actor_id: uuid.UUID, target_user_id: uuid.UUID) -> None:
        _, actor = self.require_role(workspace_id, actor_id, WorkspaceRole.ADMIN)
        target = self.repo.get_membership(workspace_id, target_user_id)
        if target is None:
            raise NotFoundError("Member not found in workspace")
        if target.role == WorkspaceRole.OWNER:
            raise ValidationError("Workspace owner cannot be removed")
        if target.role == WorkspaceRole.ADMIN and actor.role != WorkspaceRole.OWNER:
            raise ForbiddenError("Only workspace owners can remove admins")
        self.db.delete(target)
        self.db.commit()
