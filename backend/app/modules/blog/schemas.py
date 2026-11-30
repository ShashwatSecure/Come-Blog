"""Blog Pydantic schemas."""

from __future__ import annotations

import datetime as dt
import uuid

from pydantic import BaseModel, Field


class BlogCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field("", max_length=1000)
    settings: dict = Field(default_factory=dict)


class BlogUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=150)
    description: str | None = Field(None, max_length=1000)
    settings: dict | None = None


class BlogResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    slug: str
    description: str
    settings: dict
    created_at: dt.datetime
