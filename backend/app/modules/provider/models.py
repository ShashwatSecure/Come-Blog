"""AI provider configuration, encrypted credentials, and token usage ORM models."""

from __future__ import annotations

import uuid

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ProviderConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "provider_configs"
    __table_args__ = (Index("idx_provider_configs_workspace", "workspace_id"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)  # ollama | groq | huggingface | local
    model: Mapped[str] = mapped_column(String(150), nullable=False)
    endpoint: Mapped[str] = mapped_column(Text, default="", nullable=False)
    purpose: Mapped[str] = mapped_column(String(40), default="generation", nullable=False)  # generation|research|review|embedding
    is_local: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    config_json: Mapped[dict] = mapped_column("config", JSON, default=dict, nullable=False)

    workspace = relationship("Workspace", back_populates="provider_configs")
    credential = relationship("ProviderCredential", back_populates="provider_config", uselist=False, cascade="all, delete-orphan")


class ProviderCredential(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "provider_credentials"

    provider_config_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("provider_configs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    encrypted_secret: Mapped[str] = mapped_column(Text, nullable=False)

    provider_config = relationship("ProviderConfig", back_populates="credential")


class ModelUsage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "model_usage"
    __table_args__ = (Index("idx_model_usage_run", "generation_run_id"),)

    generation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("generation_runs.id", ondelete="CASCADE"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(150), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    generation_run = relationship("GenerationRun", back_populates="usages")
