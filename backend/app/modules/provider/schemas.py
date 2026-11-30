"""Provider configuration Pydantic schemas."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, Field

ProviderType = Literal["ollama", "groq", "huggingface", "local"]
ProviderPurpose = Literal["generation", "research", "review", "embedding"]


class ProviderConfigCreate(BaseModel):
    workspace_id: uuid.UUID
    name: str = Field(min_length=2, max_length=120)
    provider: ProviderType
    model: str = Field(min_length=1, max_length=150)
    endpoint: str = Field("", max_length=500)
    purpose: ProviderPurpose = "generation"
    is_default: bool = False
    api_key: str | None = Field(default=None, max_length=500)
    config: dict = Field(default_factory=dict)


class ProviderConfigUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120)
    model: str | None = Field(None, min_length=1, max_length=150)
    endpoint: str | None = Field(None, max_length=500)
    purpose: ProviderPurpose | None = None
    is_default: bool | None = None
    api_key: str | None = Field(default=None, max_length=500)
    config: dict | None = None


class ProviderConfigResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    provider: str
    model: str
    endpoint: str
    purpose: str
    is_local: bool
    is_default: bool
    has_secret: bool
    config: dict
    created_at: dt.datetime


class ProviderTestResponse(BaseModel):
    config_id: uuid.UUID
    provider: str
    model: str
    ok: bool
    detail: str
