# Step 1 — Foundation, Config, Infrastructure & Database Schema

## Goal
Establish the production-grade modular monolith foundation (SQLAlchemy 2.x, PgVector-ready schema, Alembic migrations, local persistent object storage, Redis cache with fallback, Docker Compose services, and `/api/v1/health`) while preserving 100% of existing Come-Blog endpoints, pipeline behavior, and tests.

## Changes Implemented

### Dependencies & Configuration
- Updated `backend/pyproject.toml` with `sqlalchemy`, `alembic`, `psycopg[binary]`, `pgvector`, `argon2-cffi`, `pyjwt`, `cryptography`, `pypdf`, `python-multipart`, `celery`, `redis`, `prometheus-client`, `groq`, and `email-validator`.
- Extended `backend/app/core/config.py` with `COMEBLOG_*` settings for database URL (zero-config SQLite fallback when unset, PostgreSQL+PgVector in Docker/prod), Redis, worker mode, JWT/encryption, RAG chunking/embeddings, and hybrid AI provider flags.
- Added `backend/app/core/exceptions.py` with domain exceptions (`UnauthorizedError`, `ForbiddenError`, `NotFoundError`, `ConflictError`, `ValidationError`, `ProviderError`).

### Database & Migrations
- Created `backend/app/infrastructure/database/base.py` with `Base`, `UUIDPrimaryKeyMixin`, `TimestampMixin`, and dialect-aware `EmbeddingVector` (`pgvector.sqlalchemy.Vector` on PostgreSQL, JSON float array on SQLite).
- Created `backend/app/infrastructure/database/session.py` (`get_engine`, `get_session_factory`, `get_db`, `init_db`, `reset_engine`, `check_db_health`) and `backend/app/infrastructure/database/models.py`.
- Created ORM models across domain modules:
  - `backend/app/modules/auth/models.py`: `User`, `RefreshSession`
  - `backend/app/modules/workspace/models.py`: `Workspace`, `WorkspaceMember`, `WorkspaceRole`
  - `backend/app/modules/blog/models.py`: `Blog`
  - `backend/app/modules/knowledge/models.py`: `KnowledgeBase`
  - `backend/app/modules/document/models.py`: `Document`, `DocumentVersion`, `DocumentChunk`
  - `backend/app/modules/provider/models.py`: `ProviderConfig`, `ProviderCredential`, `ModelUsage`
  - `backend/app/modules/article/models.py`: `ArticleRecord`, `ArticleVersion`
  - `backend/app/modules/generation/models.py`: `GenerationJob`, `GenerationRun`, `Citation`
  - `backend/app/modules/evaluation/models.py`: `EvaluationRun`
- Configured Alembic in `backend/alembic.ini`, `backend/migrations/env.py`, and `backend/migrations/versions/0001_initial_schema.py` (including PostgreSQL `CREATE EXTENSION IF NOT EXISTS vector` and HNSW index on `document_chunks.embedding`).

### Storage, Cache & Docker Infrastructure
- Created `backend/app/infrastructure/storage/local.py` (`LocalObjectStorage`, `sanitize_filename`, `sha256_bytes`) with path traversal prevention.
- Created `backend/app/infrastructure/cache/client.py` (`CacheClient`) using Redis with automatic in-memory fallback.
- Added `backend/app/api/v1/system.py` (`GET /api/v1/health`) and wired `/api/v1` and `init_db()` into `backend/app/main.py`.
- Updated `docker-compose.yml`, `backend/Dockerfile`, and `.env.example` with `pgvector/pgvector:pg16`, `redis:7-alpine`, and optional `local-ai` (`ollama`) and `legacy-ui` (`streamlit`) profiles.

### Verification
- `ruff check backend`: passed.
- `alembic upgrade head`: applied `0001_initial_schema` cleanly.
- `pytest backend/tests`: 90/90 tests passed (86 existing + 4 new foundation tests in `backend/tests/test_foundation.py`).
