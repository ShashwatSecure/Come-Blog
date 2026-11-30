"""Tests for Step 3: hybrid provider registry, secret encryption, retries, and privacy guards."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from app.ai.providers.base import ProviderPrivacyError, ProviderTransientError, retry_with_backoff
from app.ai.providers.registry import provider_registry
from app.core import security
from app.core.config import settings
from app.main import app
from app.modules.provider.crypto import decrypt_secret, encrypt_secret


def test_secret_encryption_roundtrip():
    cipher = encrypt_secret("gsk_super_secret_token")
    assert "gsk_super_secret_token" not in cipher
    assert decrypt_secret(cipher) == "gsk_super_secret_token"


def test_privacy_fallback_blocked_by_default(monkeypatch):
    monkeypatch.setattr(settings, "allow_cloud_fallback", False)
    with pytest.raises(ProviderPrivacyError):
        provider_registry.validate_fallback(primary_is_local=True, fallback_is_local=False)

    monkeypatch.setattr(settings, "allow_cloud_fallback", True)
    provider_registry.validate_fallback(primary_is_local=True, fallback_is_local=False)


def test_retry_with_backoff_recovers_from_transient_error():
    calls = {"count": 0}

    async def flaky():
        calls["count"] += 1
        if calls["count"] < 3:
            raise ProviderTransientError("rate limited")
        return "ok"

    result = asyncio.run(retry_with_backoff(flaky, max_attempts=3, base_delay_s=0.01))
    assert result == "ok" and calls["count"] == 3


def test_provider_configuration_crud_and_secret_redaction():
    security.limiter._hits.clear()
    with TestClient(app) as client:
        reg = client.post("/api/v1/auth/register", json={"email": "prov@example.com", "password": "StrongPass123!"}).json()
        headers = {"Authorization": f"Bearer {reg['access_token']}"}

        ws = client.post("/api/v1/workspaces", json={"name": "AI Lab"}, headers=headers).json()
        ws_id = ws["id"]

        # Create Groq cloud config with API key -> secret must never appear in API payload
        created = client.post(
            "/api/v1/providers/configurations",
            json={
                "workspace_id": ws_id,
                "name": "Groq Fast",
                "provider": "groq",
                "model": "llama-3.1-8b-instant",
                "purpose": "generation",
                "is_default": True,
                "api_key": "gsk_test_12345",
            },
            headers=headers,
        )
        assert created.status_code == 201, created.text
        body = created.json()
        assert body["has_secret"] is True
        assert body["is_local"] is False
        assert "gsk_test_12345" not in created.text

        # Supported providers and models endpoints
        assert client.get("/api/v1/providers").status_code == 200
        assert client.get("/api/v1/providers/models").status_code == 200

        # List configurations for workspace
        listed = client.get(f"/api/v1/providers/configurations?workspace_id={ws_id}", headers=headers)
        assert listed.status_code == 200 and len(listed.json()) == 1
        assert "gsk_test_12345" not in listed.text

        # Create local embedding config and test it
        emb_cfg = client.post(
            "/api/v1/providers/configurations",
            json={
                "workspace_id": ws_id,
                "name": "Local Hash Embeddings",
                "provider": "local",
                "model": "local-hash-384",
                "purpose": "embedding",
            },
            headers=headers,
        ).json()
        tested = client.post(f"/api/v1/providers/configurations/{emb_cfg['id']}/test", headers=headers)
        assert tested.status_code == 200 and tested.json()["ok"] is True

        # Delete config
        assert client.delete(f"/api/v1/providers/configurations/{body['id']}", headers=headers).status_code == 204
