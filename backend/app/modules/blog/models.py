"""Blog ORM model."""

from __future__ import annotations

import uuid

from sqlalchemy import JSON, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Blog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "blogs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "slug", name="uq_blogs_workspace_slug"),
        Index("idx_blogs_workspace", "workspace_id"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    settings_json: Mapped[dict] = mapped_column("settings", JSON, default=dict, nullable=False)

    workspace = relationship("Workspace", back_populates="blogs")
    articles = relationship("ArticleRecord", back_populates="blog", cascade="all, delete-orphan")
