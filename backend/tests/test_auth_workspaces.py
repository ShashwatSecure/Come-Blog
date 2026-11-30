"""Tests for Step 2: authentication, rotating refresh sessions, workspaces, RBAC, and blogs."""

from fastapi.testclient import TestClient

from app.core import security
from app.main import app


def _register(client: TestClient, email: str, password: str = "StrongPass123!", full_name: str = "Test User") -> dict:
    res = client.post("/api/v1/auth/register", json={"email": email, "password": password, "full_name": full_name})
    assert res.status_code == 201, res.text
    return res.json()


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_login_refresh_rotation_and_logout():
    security.limiter._hits.clear()
    with TestClient(app) as client:
        reg = _register(client, "alice@example.com", full_name="Alice")
        assert reg["user"]["email"] == "alice@example.com"
        assert client.get("/api/v1/auth/me", headers=_headers(reg["access_token"])).status_code == 200
        assert client.get("/api/v1/auth/me").status_code == 401

        # Duplicate email rejected
        dup = client.post("/api/v1/auth/register", json={"email": "alice@example.com", "password": "StrongPass123!"})
        assert dup.status_code == 409

        # Login works
        login = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "StrongPass123!"})
        assert login.status_code == 200
        old_refresh = login.json()["refresh_token"]

        # Refresh rotates token
        ref = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
        assert ref.status_code == 200
        new_refresh = ref.json()["refresh_token"]
        assert new_refresh != old_refresh

        # Reusing old rotated refresh token is rejected
        replay = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
        assert replay.status_code == 401

        # Logout revokes session
        assert client.post("/api/v1/auth/logout", json={"refresh_token": new_refresh}).status_code == 204
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh}).status_code == 401


def test_workspace_rbac_and_blog_crud():
    security.limiter._hits.clear()
    with TestClient(app) as client:
        owner = _register(client, "owner@example.com")
        viewer = _register(client, "viewer@example.com")
        outsider = _register(client, "outsider@example.com")

        # Create workspace
        ws_res = client.post(
            "/api/v1/workspaces",
            json={"name": "Distributed Systems", "description": "Engineering notes"},
            headers=_headers(owner["access_token"]),
        )
        assert ws_res.status_code == 201
        ws_id = ws_res.json()["id"]
        assert ws_res.json()["role"] == "OWNER"

        # Outsider is blocked
        assert client.get(f"/api/v1/workspaces/{ws_id}", headers=_headers(outsider["access_token"])).status_code == 403

        # Invite viewer
        inv = client.post(
            f"/api/v1/workspaces/{ws_id}/members",
            json={"email": "viewer@example.com", "role": "VIEWER"},
            headers=_headers(owner["access_token"]),
        )
        assert inv.status_code == 201 and inv.json()["role"] == "VIEWER"

        # Viewer can read workspace, cannot create blog
        assert client.get(f"/api/v1/workspaces/{ws_id}", headers=_headers(viewer["access_token"])).status_code == 200
        assert (
            client.post(
                f"/api/v1/workspaces/{ws_id}/blogs",
                json={"name": "Blocked Blog"},
                headers=_headers(viewer["access_token"]),
            ).status_code
            == 403
        )

        # Promote viewer to EDITOR -> can create & update blog, cannot delete blog
        client.post(
            f"/api/v1/workspaces/{ws_id}/members",
            json={"email": "viewer@example.com", "role": "EDITOR"},
            headers=_headers(owner["access_token"]),
        )
        blog_res = client.post(
            f"/api/v1/workspaces/{ws_id}/blogs",
            json={"name": "Engineering Journal", "description": "Deep dives"},
            headers=_headers(viewer["access_token"]),
        )
        assert blog_res.status_code == 201
        blog_id = blog_res.json()["id"]
        assert blog_res.json()["slug"] == "engineering-journal"

        assert (
            client.patch(
                f"/api/v1/blogs/{blog_id}",
                json={"description": "Updated"},
                headers=_headers(viewer["access_token"]),
            ).status_code
            == 200
        )
        assert client.delete(f"/api/v1/blogs/{blog_id}", headers=_headers(viewer["access_token"])).status_code == 403
        assert client.delete(f"/api/v1/blogs/{blog_id}", headers=_headers(owner["access_token"])).status_code == 204
