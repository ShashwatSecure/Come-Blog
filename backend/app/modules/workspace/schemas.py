"""Workspace and membership Pydantic schemas."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

RoleLiteral = Literal["OWNER", "ADMIN", "EDITOR", "VIEWER"]


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field("", max_length=1000)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=150)
    description: str | None = Field(None, max_length=1000)


class WorkspaceMemberInvite(BaseModel):
    email: EmailStr
    role: Literal["ADMIN", "EDITOR", "VIEWER"] = "EDITOR"


class WorkspaceMemberResponse(BaseModel):
    workspace_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    joined_at: dt.datetime


class WorkspaceResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: str
    owner_id: uuid.UUID
    role: str
    created_at: dt.datetime
