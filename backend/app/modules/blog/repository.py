"""Blog database repository."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.blog.models import Blog


class BlogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, blog_id: uuid.UUID) -> Blog | None:
        return self.db.get(Blog, blog_id)

    def get_by_slug(self, workspace_id: uuid.UUID, slug: str) -> Blog | None:
        return self.db.scalar(select(Blog).where(Blog.workspace_id == workspace_id, Blog.slug == slug))

    def list_by_workspace(self, workspace_id: uuid.UUID) -> list[Blog]:
        stmt = select(Blog).where(Blog.workspace_id == workspace_id).order_by(Blog.created_at.desc())
        return list(self.db.scalars(stmt).all())

    def create(self, workspace_id: uuid.UUID, name: str, slug: str, description: str, settings: dict) -> Blog:
        blog = Blog(workspace_id=workspace_id, name=name, slug=slug, description=description, settings_json=settings)
        self.db.add(blog)
        self.db.flush()
        return blog
