"""Tests for Step 4: document upload, deduplication, versioned re-indexing, workspace isolation, and hybrid RAG."""

import uuid

from fastapi.testclient import TestClient

from app.ai.retrieval import RAGRetriever
from app.core import security
from app.infrastructure.database import get_session_factory
from app.main import app


def _setup_user_ws_kb(client: TestClient, email: str, ws_name: str, kb_name: str):
    reg = client.post("/api/v1/auth/register", json={"email": email, "password": "StrongPass123!"}).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    ws = client.post("/api/v1/workspaces", json={"name": ws_name}, headers=headers).json()
    kb = client.post(
        f"/api/v1/workspaces/{ws['id']}/knowledge-bases",
        json={"name": kb_name, "description": "Test KB"},
        headers=headers,
    ).json()
    return headers, ws, kb


def test_upload_deduplication_versioning_and_hybrid_search(monkeypatch):
    from langchain_core.messages import AIMessage

    from app.ai.retrieval import service as retrieval_service

    class _StubLLM:
        def invoke(self, _messages):
            return AIMessage(content="Kafka consumer groups balance partitions across instances [1].")

    monkeypatch.setattr(retrieval_service, "get_llm", lambda *a, **k: _StubLLM())
    security.limiter._hits.clear()
    with TestClient(app) as client:
        headers, ws, kb = _setup_user_ws_kb(client, "rag@example.com", "Distributed Systems", "Kafka Docs")
        kb_id = kb["id"]

        md_bytes = (
            b"# Consumer Groups\n"
            b"Kafka consumer groups coordinate partition assignment across consumer instances.\n"
            b"Rebalancing ensures each partition is owned by exactly one consumer in the group.\n\n"
            b"# Offsets\n"
            b"Committed offsets track the latest processed record per partition.\n"
        )
        up1 = client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            files={"file": ("kafka-notes.md", md_bytes, "text/markdown")},
            headers=headers,
        )
        assert up1.status_code == 202, up1.text
        doc_id = up1.json()["document_id"]
        assert up1.json()["deduplicated"] is False

        # BackgroundTasks runs before TestClient returns; status is READY
        st = client.get(f"/api/v1/documents/{doc_id}/status", headers=headers)
        assert st.status_code == 200
        assert st.json()["status"] == "READY"
        assert st.json()["chunk_count"] >= 1

        # Uploading exact same file again skips duplicate ingestion
        up2 = client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            files={"file": ("kafka-notes.md", md_bytes, "text/markdown")},
            headers=headers,
        )
        assert up2.status_code == 202
        assert up2.json()["deduplicated"] is True

        # Hybrid search retrieves relevant chunk with metadata
        search_res = client.post(
            f"/api/v1/knowledge-bases/{kb_id}/search",
            json={"query": "How does Kafka rebalance partitions?", "top_k": 3},
            headers=headers,
        )
        assert search_res.status_code == 200
        results = search_res.json()["results"]
        assert len(results) >= 1
        assert "partition" in results[0]["content"].lower()
        assert results[0]["source"]["filename"] == "kafka-notes.md"

        # Ask endpoint returns grounded answer and citations
        ask_res = client.post(
            f"/api/v1/knowledge-bases/{kb_id}/ask",
            json={"query": "How do Kafka consumer groups assign partitions?"},
            headers=headers,
        )
        assert ask_res.status_code == 200
        assert ask_res.json()["grounded"] is True
        assert len(ask_res.json()["citations"]) >= 1

        # Stats reflect document and chunks
        stats = client.get(f"/api/v1/knowledge-bases/{kb_id}/stats", headers=headers).json()
        assert stats["documents_ready"] == 1
        assert stats["chunks_total"] >= 1

        # Failed re-upload with empty/corrupt update or reindex keeps existing index available
        reindex = client.post(f"/api/v1/documents/{doc_id}/reindex", headers=headers)
        assert reindex.status_code == 202
        st2 = client.get(f"/api/v1/documents/{doc_id}/status", headers=headers).json()
        assert st2["status"] == "READY"


def test_cross_workspace_rag_isolation_and_upload_validation():
    security.limiter._hits.clear()
    with TestClient(app) as client:
        h_a, ws_a, kb_a = _setup_user_ws_kb(client, "usera@example.com", "Workspace A", "KB A")
        h_b, ws_b, _ = _setup_user_ws_kb(client, "userb@example.com", "Workspace B", "KB B")

        client.post(
            f"/api/v1/knowledge-bases/{kb_a['id']}/documents",
            files={"file": ("secret.txt", b"Top secret workspace A architectural notes.", "text/plain")},
            headers=h_a,
        )

        # User B cannot search Workspace A's KB via API
        assert (
            client.post(
                f"/api/v1/knowledge-bases/{kb_a['id']}/search",
                json={"query": "secret"},
                headers=h_b,
            ).status_code
            == 403
        )

        # Even at the DB retriever level, querying Workspace A's KB with Workspace B's ID returns zero chunks
        with get_session_factory()() as db:
            chunks, _ = RAGRetriever(db).retrieve(
                workspace_id=uuid.UUID(ws_b["id"]),
                knowledge_base_ids=[uuid.UUID(kb_a["id"])],
                query="secret",
            )
            assert chunks == []

        # Invalid PDF header rejected
        bad_pdf = client.post(
            f"/api/v1/knowledge-bases/{kb_a['id']}/documents",
            files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
            headers=h_a,
        )
        assert bad_pdf.status_code == 422
