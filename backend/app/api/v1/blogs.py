"""Blog management API v1 routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import ComeBlogError
from app.infrastructure.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.blog.schemas import BlogCreate, BlogResponse, BlogUpdate
from app.modules.blog.service import BlogService

router = APIRouter(tags=["Blogs"])


def _blog_response(blog) -> BlogResponse:
    return BlogResponse(
        id=blog.id,
        workspace_id=blog.workspace_id,
        name=blog.name,
        slug=blog.slug,
        description=blog.description,
        settings=blog.settings_json,
        created_at=blog.created_at,
    )


@router.post("/workspaces/{workspace_id}/blogs", status_code=201, summary="Create a blog in workspace")
def create_blog(
    workspace_id: uuid.UUID,
    req: BlogCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BlogResponse:
    try:
        blog = BlogService(db).create_blog(workspace_id, current_user.id, req.name, req.description, req.settings)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return _blog_response(blog)


@router.get("/workspaces/{workspace_id}/blogs", summary="List blogs in workspace")
def list_blogs(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BlogResponse]:
    try:
        blogs = BlogService(db).list_blogs(workspace_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return [_blog_response(b) for b in blogs]


@router.get("/blogs/{blog_id}", summary="Get blog details")
def get_blog(
    blog_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BlogResponse:
    try:
        blog = BlogService(db).get_blog(blog_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return _blog_response(blog)


@router.patch("/blogs/{blog_id}", summary="Update blog")
def update_blog(
    blog_id: uuid.UUID,
    req: BlogUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BlogResponse:
    try:
        blog = BlogService(db).update_blog(blog_id, current_user.id, req.name, req.description, req.settings)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
    return _blog_response(blog)


@router.delete("/blogs/{blog_id}", status_code=204, summary="Delete blog")
def delete_blog(
    blog_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    try:
        BlogService(db).delete_blog(blog_id, current_user.id)
    except ComeBlogError as exc:
        raise exc.to_http() from exc
