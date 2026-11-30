"""Tests for Step 1 foundation: DB schema, storage, cache, and /api/v1/health."""

from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.infrastructure.cache import cache
from app.infrastructure.database import get_engine
from app.infrastructure.storage import LocalObjectStorage, sanitize_filename, sha256_bytes


def test_all_core_tables_created():
    inspector = inspect(get_engine())
    tables = set(inspector.get_table_names())
    expected = {
        "users",
        "refresh_sessions",
        "workspaces",
        "workspace_members",
        "blogs",
        "knowledge_bases",
        "documents",
        "document_versions",
        "document_chunks",
        "provider_configs",
        "provider_credentials",
        "model_usage",
        "articles",
        "article_versions",
        "generation_jobs",
        "generation_runs",
        "citations",
        "evaluation_runs",
    }
    assert expected <= tables


def test_local_storage_roundtrip_and_path_safety(tmp_path):
    store = LocalObjectStorage(root=tmp_path)
    assert sanitize_filename("../../evil file?.pdf") == "evil_file_.pdf"
    key = store.put_bytes("kb-1/doc.txt", b"hello world")
    assert store.exists(key)
    assert store.get_bytes(key) == b"hello world"
    assert sha256_bytes(b"hello world") == sha256_bytes(b"hello world")
    assert store.delete(key)
    assert not store.exists(key)

    try:
        store.put_bytes("../../escape.txt", b"nope")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for path traversal")


def test_cache_memory_fallback():
    cache.set("k1", "v1", ttl_seconds=60)
    assert cache.get("k1") == "v1"
    assert cache.ping()["ok"] is True


def test_v1_health_endpoint():
    from app.main import app

    with TestClient(app) as client:
        res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"]["ok"] is True
    assert body["storage"]["ok"] is True
