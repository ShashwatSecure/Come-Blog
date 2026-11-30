"""Document Pydantic schemas."""

from __future__ import annotations

import datetime as dt
import uuid

from pydantic import BaseModel


class DocumentUploadResponse(BaseModel):
    document_id: uuid.UUID
    version_id: uuid.UUID
    status: str
    deduplicated: bool = False
    message: str


class DocumentResponse(BaseModel):
    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    filename: str
    mime_type: str
    checksum: str
    status: str
    error_message: str | None = None
    active_version_id: uuid.UUID | None = None
    chunk_count: int = 0
    version_number: int = 1
    created_at: dt.datetime


class DocumentStatusResponse(BaseModel):
    document_id: uuid.UUID
    status: str
    active_version_id: uuid.UUID | None = None
    latest_version_id: uuid.UUID | None = None
    latest_version_status: str | None = None
    chunk_count: int = 0
    error_message: str | None = None
