"""Knowledge base schemas, repository, and service."""

from __future__ import annotations

import datetime as dt
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.modules.document.models import Document, DocumentChunk, DocumentStatus, DocumentVersion
from app.modules.knowledge.models import KnowledgeBase
from app.modules.workspace.models import WorkspaceRole
from app.modules.workspace.service import WorkspaceService


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field("", max_length=1000)
    embedding_model: str | None = Field(None, max_length=120)


class KnowledgeBaseResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    description: str
    embedding_model: str
    embedding_dimension: int
    created_at: dt.datetime

    model_config = {"from_attributes": True}


class KnowledgeBaseStatsResponse(BaseModel):
    knowledge_base_id: uuid.UUID
    documents_total: int
    documents_ready: int
    documents_processing: int
    documents_failed: int
    chunks_total: int
    embedding_model: str
    embedding_dimension: int


class KnowledgeBaseRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, kb_id: uuid.UUID) -> KnowledgeBase | None:
        return self.db.get(KnowledgeBase, kb_id)

    def list_by_workspace(self, workspace_id: uuid.UUID) -> list[KnowledgeBase]:
        stmt = (
            select(KnowledgeBase)
            .where(KnowledgeBase.workspace_id == workspace_id)
            .order_by(KnowledgeBase.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def create(
        self,
        *,
        workspace_id: uuid.UUID,
        name: str,
        description: str,
        embedding_model: str,
        embedding_dimension: int,
    ) -> KnowledgeBase:
        kb = KnowledgeBase(
            workspace_id=workspace_id,
            name=name,
            description=description,
            embedding_model=embedding_model,
            embedding_dimension=embedding_dimension,
        )
        self.db.add(kb)
        self.db.flush()
        return kb


class KnowledgeBaseService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = KnowledgeBaseRepository(db)
        self.ws_service = WorkspaceService(db)

    def create(
        self,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        name: str,
        description: str = "",
        embedding_model: str | None = None,
    ) -> KnowledgeBase:
        self.ws_service.require_role(workspace_id, user_id, WorkspaceRole.EDITOR)
        kb = self.repo.create(
            workspace_id=workspace_id,
            name=name.strip(),
            description=description.strip(),
            embedding_model=(embedding_model or settings.embedding_model).strip(),
            embedding_dimension=settings.embedding_dimension,
        )
        self.db.commit()
        self.db.refresh(kb)
        return kb

    def list_for_workspace(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> list[KnowledgeBase]:
        self.ws_service.require_role(workspace_id, user_id, WorkspaceRole.VIEWER)
        return self.repo.list_by_workspace(workspace_id)

    def get(self, kb_id: uuid.UUID, user_id: uuid.UUID, min_role: str = WorkspaceRole.VIEWER) -> KnowledgeBase:
        kb = self.repo.get_by_id(kb_id)
        if kb is None:
            raise NotFoundError("Knowledge base not found")
        self.ws_service.require_role(kb.workspace_id, user_id, min_role)
        return kb

    def delete(self, kb_id: uuid.UUID, user_id: uuid.UUID) -> None:
        kb = self.get(kb_id, user_id, min_role=WorkspaceRole.ADMIN)
        self.db.delete(kb)
        self.db.commit()

    def stats(self, kb_id: uuid.UUID, user_id: uuid.UUID) -> KnowledgeBaseStatsResponse:
        kb = self.get(kb_id, user_id, min_role=WorkspaceRole.VIEWER)
        docs = list(self.db.scalars(select(Document).where(Document.knowledge_base_id == kb.id)).all())
        chunks_total = self.db.scalar(
            select(func.count(DocumentChunk.id))
            .join(DocumentVersion, DocumentChunk.document_version_id == DocumentVersion.id)
            .join(Document, Document.active_version_id == DocumentVersion.id)
            .where(Document.knowledge_base_id == kb.id)
        )
        return KnowledgeBaseStatsResponse(
            knowledge_base_id=kb.id,
            documents_total=len(docs),
            documents_ready=sum(1 for d in docs if d.status == DocumentStatus.READY),
            documents_processing=sum(1 for d in docs if d.status == DocumentStatus.PROCESSING),
            documents_failed=sum(1 for d in docs if d.status == DocumentStatus.FAILED),
            chunks_total=int(chunks_total or 0),
            embedding_model=kb.embedding_model,
            embedding_dimension=kb.embedding_dimension,
        )
