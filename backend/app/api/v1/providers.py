"""AI provider configuration and discovery API v1 routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.ai.providers.registry import provider_registry
from app.core.exceptions import ComeBlogError
from app.infrastructure.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.provider.schemas import (
    ProviderConfigCreate,
    ProviderConfigResponse,
    ProviderConfigUpdate,
    ProviderTestResponse,
)
from app.modules.provider.service import ProviderService

router = APIRouter(prefix="/providers", tags=["AI Providers"])


def _to_response(item) -> ProviderConfigResponse:
    return ProviderConfigResponse(
        id=item.id,
        workspace_id=item.workspace_id,
        name=item.name,
        provider=item.provider,
        model=item.model,
        endpoint=item.endpoint,
        purpose=item.purpose,
        is_local=item.is_local,
        is_default=item.is_default,
        has_secret=item.credential is not None,
        config=item.config_json,
        created_at=item.created_at,
    )


@router.get("", summary="List supported LLM and embedding providers")
def list_supported_providers() -> dict:
    return {
        "llm_providers": list(provider_registry.SUPPORTED_LLM_PROVIDERS.values()),
        "embedding_providers": list(provider_registry.SUPPORTED_EMBEDDING_PROVIDERS.values()),
    }


@router.get("/models", summary="List available models for supported providers")
async def list_provider_models(provider: str | None = Query(default=None)) -> dict:
    if provider:
        key = provider.lower()
        if key in provider_registry.SUPPORTED_LLM_PROVIDERS:
            try:
                adapter = provider_registry.get_llm_provider(key)
                models = await adapter.list_models()
            except Exception:  # noqa: BLE001
                models = provider_registry.SUPPORTED_LLM_PROVIDERS[key]["default_models"]
            return {"provider": key, "models": models}
        if key in provider_registry.SUPPORTED_EMBEDDING_PROVIDERS:
            return {"provider": key, "models": provider_registry.SUPPORTED_EMBEDDING_PROVIDERS[key]["default_models"]}
    return {
        "ollama": provider_registry.SUPPORTED_LLM_PROVIDERS["ollama"]["default_models"],
        "groq": provider_registry.SUPPORTED_LLM_PROVIDERS["groq"]["default_models"],
        "embeddings": {
            k: v["default_models"] for k, v in provider_registry.SUPPORTED_EMBEDDING_PROVIDERS.items()
        },
    }


@router.post("/configurations", status_code=201, summary="Create a workspace provider configuration")
def create_configuration(
    req: ProviderConfigCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProviderConfigResponse:
    try:
        item = ProviderService(db).create_configuration(
            workspace_id=req.workspace_id,
            user_id=current_user.id,
            name=req.name,
            provider=req.provider,
            model=req.model,
            endpoint=req.endpoint,
            purpose=req.purpose,
            is_default=req.is_default,
            api_key=req.api_key,
            config=req.config,
        )
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return _to_response(item)


@router.get("/configurations", summary="List provider configurations for a workspace")
def list_configurations(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProviderConfigResponse]:
    try:
        items = ProviderService(db).list_configurations(workspace_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return [_to_response(item) for item in items]


@router.post("/configurations/{config_id}/test", summary="Test provider connection")
async def test_configuration(
    config_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProviderTestResponse:
    try:
        item, ok, detail = await ProviderService(db).test_configuration(config_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return ProviderTestResponse(
        config_id=item.id,
        provider=item.provider,
        model=item.model,
        ok=ok,
        detail=detail,
    )


@router.patch("/configurations/{config_id}", summary="Update provider configuration")
def update_configuration(
    config_id: uuid.UUID,
    req: ProviderConfigUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProviderConfigResponse:
    try:
        item = ProviderService(db).update_configuration(
            config_id,
            current_user.id,
            name=req.name,
            model=req.model,
            endpoint=req.endpoint,
            purpose=req.purpose,
            is_default=req.is_default,
            api_key=req.api_key,
            config=req.config,
        )
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return _to_response(item)


@router.delete("/configurations/{config_id}", status_code=204, summary="Delete provider configuration")
def delete_configuration(
    config_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        ProviderService(db).delete_configuration(config_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
