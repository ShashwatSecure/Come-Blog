"""Document upload, status, re-indexing, and deletion API v1 routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ComeBlogError
from app.infrastructure.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.document.schemas import DocumentResponse, DocumentStatusResponse, DocumentUploadResponse
from app.modules.document.service import DocumentService, ingest_document_version

router = APIRouter(tags=["Documents"])


def _doc_response(doc) -> DocumentResponse:
    active = next((v for v in doc.versions if v.id == doc.active_version_id), None)
    latest = max(doc.versions, key=lambda v: v.version_number, default=None)
    ver = active or latest
    return DocumentResponse(
        id=doc.id,
        knowledge_base_id=doc.knowledge_base_id,
        filename=doc.filename,
        mime_type=doc.mime_type,
        checksum=doc.checksum,
        status=doc.status,
        error_message=doc.error_message,
        active_version_id=doc.active_version_id,
        chunk_count=ver.chunk_count if ver else 0,
        version_number=ver.version_number if ver else 1,
        created_at=doc.created_at,
    )


def _dispatch_ingestion(version_id: uuid.UUID, background_tasks: BackgroundTasks) -> None:
    if settings.worker_mode == "celery":
        try:
            from app.workers.ingestion_tasks import ingest_document_task

            ingest_document_task.delay(str(version_id))
            return
        except Exception:  # noqa: BLE001 - fall back to background task if Celery not running
            pass
    background_tasks.add_task(ingest_document_version, version_id)


@router.post("/knowledge-bases/{kb_id}/documents", status_code=202, summary="Upload a document for ingestion")
async def upload_document(
    kb_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    data = await file.read()
    try:
        doc, version, deduplicated = DocumentService(db).queue_upload(
            kb_id=kb_id,
            user_id=current_user.id,
            filename=file.filename or "document.txt",
            content_type=file.content_type,
            data=data,
        )
    except ComeBlogError as exc:
        raise exc.to_http() from exc

    if deduplicated:
        return DocumentUploadResponse(
            document_id=doc.id,
            version_id=version.id,
            status=doc.status,
            deduplicated=True,
            message="Unchanged checksum; skipped duplicate ingestion",
        )
    _dispatch_ingestion(version.id, background_tasks)
    return DocumentUploadResponse(
        document_id=doc.id,
        version_id=version.id,
        status=version.status,
        deduplicated=False,
        message="Document queued for ingestion",
    )


@router.get("/knowledge-bases/{kb_id}/documents", summary="List documents in a knowledge base")
def list_documents(
    kb_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    try:
        docs = DocumentService(db).list_documents(kb_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return [_doc_response(d) for d in docs]


@router.get("/documents/{doc_id}", summary="Get document details")
def get_document(
    doc_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    try:
        doc = DocumentService(db).get_document(doc_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return _doc_response(doc)


@router.get("/documents/{doc_id}/status", summary="Get document ingestion status")
def get_document_status(
    doc_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentStatusResponse:
    try:
        doc = DocumentService(db).get_document(doc_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    latest = max(doc.versions, key=lambda v: v.version_number, default=None)
    active = next((v for v in doc.versions if v.id == doc.active_version_id), None)
    return DocumentStatusResponse(
        document_id=doc.id,
        status=doc.status,
        active_version_id=doc.active_version_id,
        latest_version_id=latest.id if latest else None,
        latest_version_status=latest.status if latest else None,
        chunk_count=active.chunk_count if active else 0,
        error_message=doc.error_message,
    )


@router.post("/documents/{doc_id}/reindex", status_code=202, summary="Re-index document safely with versioning")
def reindex_document(
    doc_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    try:
        doc, version = DocumentService(db).queue_reindex(doc_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    _dispatch_ingestion(version.id, background_tasks)
    return DocumentUploadResponse(
        document_id=doc.id,
        version_id=version.id,
        status=version.status,
        deduplicated=False,
        message="Document queued for versioned re-indexing",
    )


@router.delete("/documents/{doc_id}", status_code=204, summary="Delete document and stored versions")
def delete_document(
    doc_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        DocumentService(db).delete_document(doc_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
