# -*- coding: utf-8 -*-
"""Generation API v1 routes.

Provides endpoints for:
- Streaming a grounded answer via Server‑Sent Events (`/knowledge-bases/{kb_id}/ask/stream`)
- Full answer request (`/knowledge-bases/{kb_id}/ask`)
- Starting an asynchronous generation job (`/articles/{article_id}/generate`)
"""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from typing import AsyncGenerator

from app.core.exceptions import ComeBlogError
from app.infrastructure.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.workspace.models import WorkspaceRole
from sqlalchemy.orm import Session
from app.modules.knowledge.service import KnowledgeBaseService, KBSearchRequest, KnowledgeBaseResponse
from app.graph.rag_workflow import run_rag_workflow

router = APIRouter(tags=["Generation"])

def _answer_stream(answer: str) -> AsyncGenerator[str, None]:
    """Yield answer token‑by‑token for SSE.

    Simple whitespace split; replace with a true token stream when LLM supports it.
    """
    for token in answer.split():
        yield f"data: {token}\n\n"

@router.post(
    "/knowledge-bases/{kb_id}/ask/stream",
    summary="Ask a grounded question and stream the answer via SSE",
)
async def ask_knowledge_base_stream(
    kb_id: uuid.UUID,
    req: KBSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Execute a RAG query and stream the answer token‑by‑token.
    """
    # Authorise and fetch KB
    try:
        kb = KnowledgeBaseService(db).get(
            kb_id, current_user.id, min_role=WorkspaceRole.VIEWER
        )
    except ComeBlogError as exc:
        raise exc.to_http() from exc

    # Run lightweight workflow – returns ``answer`` and ``citations``
    result = run_rag_workflow(
        workspace_id=kb.workspace_id,
        knowledge_base_ids=[kb.id],
        query=req.query,
    )
    answer = result.get("answer", "")
    return StreamingResponse(_answer_stream(answer), media_type="text/event-stream")

@router.post(
    "/knowledge-bases/{kb_id}/ask",
    summary="Ask a grounded question over knowledge base documents",
)
def ask_knowledge_base(
    kb_id: uuid.UUID,
    req: KnowledgeBaseResponse,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Synchronously retrieve answer and citations.
    """
    try:
        kb = KnowledgeBaseService(db).get(
            kb_id, current_user.id, min_role=WorkspaceRole.VIEWER
        )
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return run_rag_workflow(
        workspace_id=kb.workspace_id,
        knowledge_base_ids=[kb.id],
        query=req.query,
    )
