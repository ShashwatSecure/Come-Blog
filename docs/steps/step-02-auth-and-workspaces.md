# Step 2 — Authentication, Refresh Sessions & Workspace/Blog RBAC

## Goal
Implement multi-user authentication with Argon2id password hashing, short-lived JWT access tokens, rotating refresh sessions, workspace membership RBAC (`OWNER`, `ADMIN`, `EDITOR`, `VIEWER`), and workspace-scoped blog CRUD.

## Changes Implemented

### Auth Module (`backend/app/modules/auth/`)
- `schemas.py`: `RegisterRequest`, `LoginRequest`, `RefreshRequest`, `UserResponse`, `AuthTokenResponse`.
- `repository.py`: `AuthRepository` for user lookup/creation and refresh session storage.
- `service.py`: `AuthService` with Argon2id hashing (`argon2-cffi`), JWT access token generation/decoding (`pyjwt`), SHA-256 hashed refresh tokens, single-use refresh token rotation, and session revocation on logout.
- `dependencies.py`: `get_current_user` FastAPI bearer authentication dependency.

### Workspace & Blog Modules (`backend/app/modules/workspace/`, `backend/app/modules/blog/`)
- `workspace/service.py`: `WorkspaceService.require_role()` enforcing role rank checks (`VIEWER < EDITOR < ADMIN < OWNER`) on every workspace-owned resource, plus member invitation, role update, and removal guards.
- `blog/service.py`: `BlogService` for workspace-scoped blog creation (unique slug per workspace), listing, retrieval, updates, and deletion.

### API v1 Routes (`backend/app/api/v1/`)
- `auth.py`: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` (HttpOnly `comeblog_refresh` cookie + JSON response).
- `workspaces.py`: `POST/GET /api/v1/workspaces`, `GET/PATCH /api/v1/workspaces/{id}`, `GET/POST/DELETE /api/v1/workspaces/{id}/members`.
- `blogs.py`: `POST/GET /api/v1/workspaces/{id}/blogs`, `GET/PATCH/DELETE /api/v1/blogs/{id}`.

### Verification
- `ruff check backend`: passed after line-wrap fix.
- `pytest backend/tests/test_auth_workspaces.py`: 2/2 passed (registration, duplicate email rejection, refresh rotation & replay rejection, logout, workspace RBAC isolation across OWNER/EDITOR/VIEWER/outsider, and blog CRUD).
