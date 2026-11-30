"""Provider configuration database repository."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.modules.provider.models import ProviderConfig, ProviderCredential


class ProviderRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, config_id: uuid.UUID) -> ProviderConfig | None:
        stmt = (
            select(ProviderConfig)
            .options(joinedload(ProviderConfig.credential))
            .where(ProviderConfig.id == config_id)
        )
        return self.db.scalar(stmt)

    def list_for_workspace(self, workspace_id: uuid.UUID) -> list[ProviderConfig]:
        stmt = (
            select(ProviderConfig)
            .options(joinedload(ProviderConfig.credential))
            .where(ProviderConfig.workspace_id == workspace_id)
            .order_by(ProviderConfig.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def create(
        self,
        *,
        workspace_id: uuid.UUID,
        name: str,
        provider: str,
        model: str,
        endpoint: str,
        purpose: str,
        is_local: bool,
        is_default: bool,
        config: dict,
        encrypted_secret: str | None = None,
    ) -> ProviderConfig:
        item = ProviderConfig(
            workspace_id=workspace_id,
            name=name,
            provider=provider,
            model=model,
            endpoint=endpoint,
            purpose=purpose,
            is_local=is_local,
            is_default=is_default,
            config_json=config,
        )
        self.db.add(item)
        self.db.flush()
        if encrypted_secret:
            self.db.add(ProviderCredential(provider_config_id=item.id, encrypted_secret=encrypted_secret))
            self.db.flush()
        return item
