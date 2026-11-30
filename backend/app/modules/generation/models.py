"""Generation job, stage run, and citation ORM models."""

from __future__ import annotations

import datetime as dt
import uuid
from enum import StrEnum

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class JobLifecycleStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    RETRYING = "RETRYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"


class GenerationJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "generation_jobs"
    __table_args__ = (
        Index("idx_jobs_status", "status"),
        Index("idx_jobs_article", "article_id"),
    )

    article_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("articles.id", ondelete="CASCADE"), nullable=True
    )
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default=JobLifecycleStatus.QUEUED, nullable=False)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stage: Mapped[str] = mapped_column(String(50), default="queued", nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    events_json: Mapped[list] = mapped_column("events", JSON, default=list, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    article = relationship("ArticleRecord", back_populates="generation_jobs")
    runs = relationship("GenerationRun", back_populates="job", cascade="all, delete-orphan")


class GenerationRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "generation_runs"
    __table_args__ = (Index("idx_generation_runs_job", "job_id"),)

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("generation_jobs.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="COMPLETED", nullable=False)
    output_json: Mapped[dict] = mapped_column("output", JSON, default=dict, nullable=False)
    metrics_json: Mapped[dict] = mapped_column("metrics", JSON, default=dict, nullable=False)

    job = relationship("GenerationJob", back_populates="runs")
    citations = relationship("Citation", back_populates="generation_run", cascade="all, delete-orphan")
    usages = relationship("ModelUsage", back_populates="generation_run", cascade="all, delete-orphan")
    evaluations = relationship("EvaluationRun", back_populates="generation_run", cascade="all, delete-orphan")


class Citation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "citations"
    __table_args__ = (
        Index("idx_citations_run", "generation_run_id"),
        Index("idx_citations_chunk", "chunk_id"),
    )

    generation_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("generation_runs.id", ondelete="CASCADE"), nullable=False
    )
    chunk_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_chunks.id", ondelete="CASCADE"), nullable=False
    )
    article_section: Mapped[str] = mapped_column(String(255), nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verified: Mapped[bool] = mapped_column(default=True, nullable=False)

    generation_run = relationship("GenerationRun", back_populates="citations")
    chunk = relationship("DocumentChunk", back_populates="citations")
