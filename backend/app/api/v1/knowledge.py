"""Knowledge base and RAG search/ask API v1 routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.retrieval import RAGRetriever
from app.core.exceptions import ComeBlogError
from app.infrastructure.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.knowledge.service import KnowledgeBaseCreate, KnowledgeBaseResponse, KnowledgeBaseService, KnowledgeBaseStatsResponse
from app.modules.workspace.models import WorkspaceRole

router = APIRouter(tags=["Knowledge Bases & RAG"])

# ---------------------------------------------------------------------------
# Streaming answer endpoint (Server‑Sent Events)
# ---------------------------------------------------------------------------

from fastapi.responses import StreamingResponse
from typing import AsyncGenerator

from app.graph.rag_workflow import run_rag_workflow


def _answer_stream(answer: str) -> AsyncGenerator[str, None]:
    """Yield the answer token‑by‑token for SSE.

    For simplicity we split on whitespace; a real implementation could use
    the LLM's token stream.  Each chunk is sent as an SSE ``data`` line.
    """
    for token in answer.split():
        yield f"data: {token}\n\n"


@router.post("/knowledge-bases/{kb_id}/ask/stream", summary="Ask a grounded question and stream the answer via SSE")
async def ask_knowledge_base_stream(
    kb_id: uuid.UUID,
    req: KBSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Execute a RAG query and stream the answer.

    The underlying workflow returns the full answer; we then split it into
    whitespace tokens and stream each token as an SSE ``data`` event.
    """
    # Authorize and fetch the knowledge‑base
    try:
        kb = KnowledgeBaseService(db).get(kb_id, current_user.id, min_role=WorkspaceRole.VIEWER)
    except ComeBlogError as exc:
        raise exc.to_http() from exc

    # Run the lightweight workflow
    result = run_rag_workflow(
        workspace_id=kb.workspace_id,
        knowledge_base_ids=[kb.id],
        query=req.query,
    )

    answer = result.get("answer", "")
    # Return an SSE streaming response
    return StreamingResponse(_answer_stream(answer), media_type="text/event-stream")


class SearchFilters(BaseModel):
    document_ids: list[uuid.UUID] | None = None


class KBSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(5, ge=1, le=25)
    filters: SearchFilters | None = None


@router.post("/workspaces/{workspace_id}/knowledge-bases", status_code=201, summary="Create a knowledge base")
def create_knowledge_base(
    workspace_id: uuid.UUID,
    req: KnowledgeBaseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KnowledgeBaseResponse:
    try:
        kb = KnowledgeBaseService(db).create(workspace_id, current_user.id, req.name, req.description, req.embedding_model)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return KnowledgeBaseResponse.model_validate(kb)


@router.get("/workspaces/{workspace_id}/knowledge-bases", summary="List workspace knowledge bases")
def list_knowledge_bases(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[KnowledgeBaseResponse]:
    try:
        items = KnowledgeBaseService(db).list_for_workspace(workspace_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return [KnowledgeBaseResponse.model_validate(kb) for kb in items]


@router.get("/knowledge-bases/{kb_id}", summary="Get knowledge base details")
def get_knowledge_base(
    kb_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KnowledgeBaseResponse:
    try:
        kb = KnowledgeBaseService(db).get(kb_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return KnowledgeBaseResponse.model_validate(kb)


@router.delete("/knowledge-bases/{kb_id}", status_code=204, summary="Delete a knowledge base")
def delete_knowledge_base(
    kb_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        KnowledgeBaseService(db).delete(kb_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc


@router.get("/knowledge-bases/{kb_id}/stats", summary="Get knowledge base statistics")
def get_knowledge_base_stats(
    kb_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KnowledgeBaseStatsResponse:
    try:
        return KnowledgeBaseService(db).stats(kb_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc


@router.post("/knowledge-bases/{kb_id}/search", summary="Semantic and keyword hybrid search")
def search_knowledge_base(
    kb_id: uuid.UUID,
    req: KBSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        kb = KnowledgeBaseService(db).get(kb_id, current_user.id, min_role=WorkspaceRole.VIEWER)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    results, latency_ms = RAGRetriever(db).retrieve(
        workspace_id=kb.workspace_id,
        knowledge_base_ids=[kb.id],
        query=req.query,
        top_k=req.top_k,
        document_ids=req.filters.document_ids if req.filters else None,
    )
    return {
        "query": req.query,
        "latency_ms": latency_ms,
        "results": [
            {
                "chunk_id": str(r.chunk_id),
                "document_id": str(r.document_id),
                "document_version_id": str(r.document_version_id),
                "content": r.content,
                "score": r.score,
                "semantic_score": r.semantic_score,
                "keyword_score": r.keyword_score,
                "source": {
                    "filename": r.filename,
                    "page": r.metadata.get("page"),
                    "section": r.metadata.get("section"),
                    "source_type": r.metadata.get("source_type"),
                },
            }
            for r in results
        ],
    }


@router.post("/knowledge-bases/{kb_id}/ask", summary="Ask a grounded question over knowledge base documents")
def ask_knowledge_base(
    kb_id: uuid.UUID,
    req: KBSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        kb = KnowledgeBaseService(db).get(kb_id, current_user.id, min_role=WorkspaceRole.VIEWER)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return RAGRetriever(db).ask(
        workspace_id=kb.workspace_id,
        knowledge_base_ids=[kb.id],
        query=req.query,
        top_k=req.top_k,
        document_ids=req.filters.document_ids if req.filters else None,
    )
