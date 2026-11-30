"""Provider configuration application service."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.ai.providers.registry import provider_registry
from app.core.exceptions import NotFoundError
from app.modules.provider.crypto import decrypt_secret, encrypt_secret
from app.modules.provider.models import ProviderConfig, ProviderCredential
from app.modules.provider.repository import ProviderRepository
from app.modules.workspace.models import WorkspaceRole
from app.modules.workspace.service import WorkspaceService

_LOCAL_PROVIDERS = {"ollama", "local"}


class ProviderService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ProviderRepository(db)
        self.ws_service = WorkspaceService(db)

    def create_configuration(
        self,
        *,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        name: str,
        provider: str,
        model: str,
        endpoint: str = "",
        purpose: str = "generation",
        is_default: bool = False,
        api_key: str | None = None,
        config: dict | None = None,
    ) -> ProviderConfig:
        self.ws_service.require_role(workspace_id, user_id, WorkspaceRole.ADMIN)
        is_local = provider in _LOCAL_PROVIDERS
        encrypted = encrypt_secret(api_key.strip()) if api_key and api_key.strip() else None
        if is_default:
            for existing in self.repo.list_for_workspace(workspace_id):
                if existing.purpose == purpose and existing.is_default:
                    existing.is_default = False
        created = self.repo.create(
            workspace_id=workspace_id,
            name=name.strip(),
            provider=provider,
            model=model.strip(),
            endpoint=endpoint.strip(),
            purpose=purpose,
            is_local=is_local,
            is_default=is_default,
            config=config or {},
            encrypted_secret=encrypted,
        )
        self.db.commit()
        loaded = self.repo.get_by_id(created.id)
        assert loaded is not None
        return loaded

    def list_configurations(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> list[ProviderConfig]:
        self.ws_service.require_role(workspace_id, user_id, WorkspaceRole.VIEWER)
        return self.repo.list_for_workspace(workspace_id)

    def get_configuration(
        self, config_id: uuid.UUID, user_id: uuid.UUID, min_role: str = WorkspaceRole.VIEWER
    ) -> ProviderConfig:
        item = self.repo.get_by_id(config_id)
        if item is None:
            raise NotFoundError("Provider configuration not found")
        self.ws_service.require_role(item.workspace_id, user_id, min_role)
        return item

    def update_configuration(
        self,
        config_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        name: str | None = None,
        model: str | None = None,
        endpoint: str | None = None,
        purpose: str | None = None,
        is_default: bool | None = None,
        api_key: str | None = None,
        config: dict | None = None,
    ) -> ProviderConfig:
        item = self.get_configuration(config_id, user_id, min_role=WorkspaceRole.ADMIN)
        if name is not None:
            item.name = name.strip()
        if model is not None:
            item.model = model.strip()
        if endpoint is not None:
            item.endpoint = endpoint.strip()
        if purpose is not None:
            item.purpose = purpose
        if is_default is not None:
            if is_default:
                for existing in self.repo.list_for_workspace(item.workspace_id):
                    if existing.purpose == item.purpose and existing.id != item.id:
                        existing.is_default = False
            item.is_default = is_default
        if config is not None:
            item.config_json = config
        if api_key is not None:
            if api_key.strip():
                enc = encrypt_secret(api_key.strip())
                if item.credential is None:
                    self.db.add(ProviderCredential(provider_config_id=item.id, encrypted_secret=enc))
                else:
                    item.credential.encrypted_secret = enc
            elif item.credential is not None:
                self.db.delete(item.credential)
        self.db.commit()
        loaded = self.repo.get_by_id(item.id)
        assert loaded is not None
        return loaded

    def delete_configuration(self, config_id: uuid.UUID, user_id: uuid.UUID) -> None:
        item = self.get_configuration(config_id, user_id, min_role=WorkspaceRole.ADMIN)
        self.db.delete(item)
        self.db.commit()

    def resolve_secret(self, item: ProviderConfig) -> str | None:
        if item.credential is None:
            return None
        return decrypt_secret(item.credential.encrypted_secret)

    async def test_configuration(self, config_id: uuid.UUID, user_id: uuid.UUID) -> tuple[ProviderConfig, bool, str]:
        item = self.get_configuration(config_id, user_id, min_role=WorkspaceRole.VIEWER)
        secret = self.resolve_secret(item)
        if item.purpose == "embedding" or item.provider in ("local", "huggingface"):
            emb = provider_registry.get_embedding_provider(
                item.provider, model=item.model, endpoint=item.endpoint or None, api_key=secret
            )
            ok = await emb.health_check()
            return item, ok, "Embedding provider reachable" if ok else "Embedding provider unreachable or missing credentials"
        llm = provider_registry.get_llm_provider(item.provider, endpoint=item.endpoint or None, api_key=secret)
        ok = await llm.health_check()
        return item, ok, "Provider reachable" if ok else "Provider unreachable or invalid credentials"
