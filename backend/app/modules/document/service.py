"""Document repository and versioned ingestion service."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.ai.providers.registry import provider_registry
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import log_event
from app.infrastructure.database import get_session_factory
from app.infrastructure.storage import sanitize_filename, sha256_bytes, storage
from app.modules.document.models import Document, DocumentChunk, DocumentStatus, DocumentVersion
from app.modules.document.processor import chunk_segments, extract_segments, validate_upload
from app.modules.knowledge.models import KnowledgeBase
from app.modules.knowledge.service import KnowledgeBaseService
from app.modules.workspace.models import WorkspaceRole


class DocumentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, doc_id: uuid.UUID) -> Document | None:
        stmt = select(Document).options(joinedload(Document.versions)).where(Document.id == doc_id)
        return self.db.scalar(stmt)

    def get_by_filename(self, kb_id: uuid.UUID, filename: str) -> Document | None:
        stmt = (
            select(Document)
            .options(joinedload(Document.versions))
            .where(Document.knowledge_base_id == kb_id, Document.filename == filename)
        )
        return self.db.scalar(stmt)

    def list_by_kb(self, kb_id: uuid.UUID) -> list[Document]:
        stmt = (
            select(Document)
            .options(joinedload(Document.versions))
            .where(Document.knowledge_base_id == kb_id)
            .order_by(Document.created_at.desc())
        )
        return list(self.db.scalars(stmt).unique().all())


def ingest_document_version(version_id: uuid.UUID, db: Session | None = None) -> None:
    """Process one DocumentVersion into normalized chunks + embeddings and switch active pointer."""
    own_session = db is None
    session = db or get_session_factory()()
    try:
        version = session.get(DocumentVersion, version_id)
        if version is None:
            return
        doc = session.get(Document, version.document_id)
        kb = session.get(KnowledgeBase, doc.knowledge_base_id) if doc else None
        if doc is None or kb is None:
            return

        try:
            raw_bytes = storage.get_bytes(version.storage_key)
            segments = extract_segments(doc.filename, doc.mime_type, raw_bytes)
            chunks = chunk_segments(segments, embedding_model=kb.embedding_model)
            if not chunks:
                raise ValidationError("No extractable text found in document")

            embedder = provider_registry.get_embedding_provider(model=kb.embedding_model, dimension=kb.embedding_dimension)
            vectors = embedder.embed_documents([c.content for c in chunks])

            for c, vec in zip(chunks, vectors, strict=True):
                session.add(
                    DocumentChunk(
                        document_version_id=version.id,
                        chunk_index=c.chunk_index,
                        content=c.content,
                        metadata_json=c.metadata,
                        embedding=vec,
                    )
                )

            version.status = DocumentStatus.READY
            version.chunk_count = len(chunks)
            version.error_message = None

            # Atomically switch active version only after all chunks & embeddings succeed.
            doc.active_version_id = version.id
            doc.checksum = version.checksum
            doc.status = DocumentStatus.READY
            doc.error_message = None
            session.commit()
            log_event(logging.INFO, "document_ingested", document_id=str(doc.id), version=version.version_number, chunks=len(chunks))
        except Exception as exc:  # noqa: BLE001
            session.rollback()
            version = session.get(DocumentVersion, version_id)
            doc = session.get(Document, version.document_id) if version else None
            err = f"{type(exc).__name__}: {str(exc)[:300]}"
            if version is not None:
                version.status = DocumentStatus.FAILED
                version.error_message = err
            if doc is not None:
                if doc.active_version_id is None:
                    doc.status = DocumentStatus.FAILED
                doc.error_message = err
            session.commit()
            log_event(logging.ERROR, "document_ingestion_failed", version_id=str(version_id), error=err)
    finally:
        if own_session:
            session.close()


class DocumentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = DocumentRepository(db)
        self.kb_service = KnowledgeBaseService(db)

    def queue_upload(
        self,
        kb_id: uuid.UUID,
        user_id: uuid.UUID,
        filename: str,
        content_type: str | None,
        data: bytes,
    ) -> tuple[Document, DocumentVersion, bool]:
        kb = self.kb_service.get(kb_id, user_id, min_role=WorkspaceRole.EDITOR)
        safe_name = sanitize_filename(filename)
        mime_type = validate_upload(safe_name, content_type, data)
        checksum = sha256_bytes(data)

        existing = self.repo.get_by_filename(kb.id, safe_name)
        if existing is not None and existing.checksum == checksum and existing.status == DocumentStatus.READY:
            active = next((v for v in existing.versions if v.id == existing.active_version_id), None)
            if active is not None:
                return existing, active, True

        if existing is None:
            doc = Document(
                knowledge_base_id=kb.id,
                filename=safe_name,
                mime_type=mime_type,
                checksum=checksum,
                status=DocumentStatus.PROCESSING,
            )
            self.db.add(doc)
            self.db.flush()
            next_version = 1
        else:
            doc = existing
            doc.mime_type = mime_type
            if doc.active_version_id is None:
                doc.status = DocumentStatus.PROCESSING
            next_version = max((v.version_number for v in doc.versions), default=0) + 1

        version_id = uuid.uuid4()
        storage_key = f"kb/{kb.id}/{doc.id}/v{next_version}_{safe_name}"
        storage.put_bytes(storage_key, data)

        version = DocumentVersion(
            id=version_id,
            document_id=doc.id,
            version_number=next_version,
            checksum=checksum,
            storage_key=storage_key,
            status=DocumentStatus.PROCESSING,
        )
        self.db.add(version)
        self.db.commit()
        self.db.refresh(doc)
        self.db.refresh(version)
        return doc, version, False

    def queue_reindex(self, doc_id: uuid.UUID, user_id: uuid.UUID) -> tuple[Document, DocumentVersion]:
        doc = self.get_document(doc_id, user_id, min_role=WorkspaceRole.EDITOR)
        latest = max(doc.versions, key=lambda v: v.version_number, default=None)
        if latest is None:
            raise NotFoundError("No stored document version available to reindex")
        data = storage.get_bytes(latest.storage_key)
        next_version = latest.version_number + 1
        storage_key = f"kb/{doc.knowledge_base_id}/{doc.id}/v{next_version}_{doc.filename}"
        storage.put_bytes(storage_key, data)
        version = DocumentVersion(
            document_id=doc.id,
            version_number=next_version,
            checksum=latest.checksum,
            storage_key=storage_key,
            status=DocumentStatus.PROCESSING,
        )
        self.db.add(version)
        if doc.active_version_id is None:
            doc.status = DocumentStatus.PROCESSING
        self.db.commit()
        self.db.refresh(version)
        return doc, version

    def list_documents(self, kb_id: uuid.UUID, user_id: uuid.UUID) -> list[Document]:
        self.kb_service.get(kb_id, user_id, min_role=WorkspaceRole.VIEWER)
        return self.repo.list_by_kb(kb_id)

    def get_document(self, doc_id: uuid.UUID, user_id: uuid.UUID, min_role: str = WorkspaceRole.VIEWER) -> Document:
        doc = self.repo.get_by_id(doc_id)
        if doc is None:
            raise NotFoundError("Document not found")
        self.kb_service.get(doc.knowledge_base_id, user_id, min_role=min_role)
        return doc

    def delete_document(self, doc_id: uuid.UUID, user_id: uuid.UUID) -> None:
        doc = self.get_document(doc_id, user_id, min_role=WorkspaceRole.EDITOR)
        for ver in doc.versions:
            storage.delete(ver.storage_key)
        self.db.delete(doc)
        self.db.commit()
