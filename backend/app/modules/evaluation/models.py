"""RAG and generation evaluation run ORM model."""

from __future__ import annotations

import uuid

from sqlalchemy import JSON, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class EvaluationRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "evaluation_runs"
    __table_args__ = (
        Index("idx_evaluation_runs_workspace", "workspace_id"),
        Index("idx_evaluation_runs_gen_run", "generation_run_id"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    generation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("generation_runs.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(150), default="RAG Evaluation", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="COMPLETED", nullable=False)
    metrics_json: Mapped[dict] = mapped_column("metrics", JSON, default=dict, nullable=False)
    results_json: Mapped[dict] = mapped_column("results", JSON, default=dict, nullable=False)

    generation_run = relationship("GenerationRun", back_populates="evaluations")
