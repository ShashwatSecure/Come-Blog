"""Versioned v1 system and readiness routes."""

from fastapi import APIRouter

from app.infrastructure.cache import cache
from app.infrastructure.database import check_db_health
from app.infrastructure.storage import storage

router = APIRouter(tags=["System v1"])


@router.get("/health", summary="Readiness and dependency health check")
def v1_health() -> dict:
    db = check_db_health()
    redis_status = cache.ping()
    storage_ok = storage.root.is_dir()
    status = "ok" if db.get("ok") and storage_ok else "degraded"
    return {
        "status": status,
        "version": "2.0.0",
        "database": db,
        "cache": redis_status,
        "storage": {"ok": storage_ok, "path": str(storage.root)},
    }
