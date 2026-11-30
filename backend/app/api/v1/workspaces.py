"""Workspace and membership API v1 routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import ComeBlogError
from app.infrastructure.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.workspace.schemas import (
    WorkspaceCreate,
    WorkspaceMemberInvite,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdate,
)
from app.modules.workspace.service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def _ws_response(ws, role: str) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=ws.id,
        name=ws.name,
        slug=ws.slug,
        description=ws.description,
        owner_id=ws.owner_id,
        role=role,
        created_at=ws.created_at,
    )


@router.post("", status_code=201, summary="Create a workspace")
def create_workspace(
    req: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    ws, role = WorkspaceService(db).create_workspace(current_user.id, req.name, req.description)
    return _ws_response(ws, role)


@router.get("", summary="List workspaces accessible to current user")
def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkspaceResponse]:
    items = WorkspaceService(db).list_workspaces(current_user.id)
    return [_ws_response(ws, role) for ws, role in items]


@router.get("/{workspace_id}", summary="Get workspace details")
def get_workspace(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    try:
        ws, role = WorkspaceService(db).get_workspace(workspace_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return _ws_response(ws, role)


@router.patch("/{workspace_id}", summary="Update workspace")
def update_workspace(
    workspace_id: uuid.UUID,
    req: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    try:
        ws, role = WorkspaceService(db).update_workspace(workspace_id, current_user.id, req.name, req.description)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return _ws_response(ws, role)


@router.get("/{workspace_id}/members", summary="List workspace members")
def list_members(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkspaceMemberResponse]:
    try:
        members = WorkspaceService(db).list_members(workspace_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return [
        WorkspaceMemberResponse(
            workspace_id=m.workspace_id,
            user_id=m.user_id,
            email=m.user.email,
            full_name=m.user.full_name,
            role=m.role,
            joined_at=m.joined_at,
        )
        for m in members
    ]


@router.post("/{workspace_id}/members", status_code=201, summary="Invite or update workspace member")
def invite_member(
    workspace_id: uuid.UUID,
    req: WorkspaceMemberInvite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceMemberResponse:
    try:
        member = WorkspaceService(db).invite_member(workspace_id, current_user.id, req.email, req.role)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return WorkspaceMemberResponse(
        workspace_id=member.workspace_id,
        user_id=member.user_id,
        email=member.user.email,
        full_name=member.user.full_name,
        role=member.role,
        joined_at=member.joined_at,
    )


@router.delete("/{workspace_id}/members/{user_id}", status_code=204, summary="Remove workspace member")
def remove_member(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        WorkspaceService(db).remove_member(workspace_id, current_user.id, user_id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
