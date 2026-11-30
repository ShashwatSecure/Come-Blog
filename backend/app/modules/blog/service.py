"""Blog application service."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.modules.blog.models import Blog
from app.modules.blog.repository import BlogRepository
from app.modules.workspace.models import WorkspaceRole
from app.modules.workspace.service import WorkspaceService
from app.utils.text import make_slug


class BlogService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = BlogRepository(db)
        self.ws_service = WorkspaceService(db)

    def create_blog(
        self,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        name: str,
        description: str = "",
        settings: dict | None = None,
    ) -> Blog:
        self.ws_service.require_role(workspace_id, user_id, WorkspaceRole.EDITOR)
        base_slug = make_slug(name, 80)
        slug = base_slug
        n = 2
        while self.repo.get_by_slug(workspace_id, slug) is not None:
            slug = f"{base_slug}-{n}"
            n += 1
        blog = self.repo.create(workspace_id, name.strip(), slug, description.strip(), settings or {})
        self.db.commit()
        self.db.refresh(blog)
        return blog

    def list_blogs(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> list[Blog]:
        self.ws_service.require_role(workspace_id, user_id, WorkspaceRole.VIEWER)
        return self.repo.list_by_workspace(workspace_id)

    def get_blog(self, blog_id: uuid.UUID, user_id: uuid.UUID, min_role: str = WorkspaceRole.VIEWER) -> Blog:
        blog = self.repo.get_by_id(blog_id)
        if blog is None:
            raise NotFoundError("Blog not found")
        self.ws_service.require_role(blog.workspace_id, user_id, min_role)
        return blog

    def update_blog(
        self,
        blog_id: uuid.UUID,
        user_id: uuid.UUID,
        name: str | None = None,
        description: str | None = None,
        settings: dict | None = None,
    ) -> Blog:
        blog = self.get_blog(blog_id, user_id, min_role=WorkspaceRole.EDITOR)
        if name is not None:
            blog.name = name.strip()
        if description is not None:
            blog.description = description.strip()
        if settings is not None:
            blog.settings_json = settings
        self.db.commit()
        self.db.refresh(blog)
        return blog

    def delete_blog(self, blog_id: uuid.UUID, user_id: uuid.UUID) -> None:
        blog = self.get_blog(blog_id, user_id, min_role=WorkspaceRole.ADMIN)
        self.db.delete(blog)
        self.db.commit()
