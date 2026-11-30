"""Versioned API v1 router assembly."""

from fastapi import APIRouter

from app.api.v1 import auth, blogs, documents, knowledge, providers, system, workspaces, generation

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(system.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(workspaces.router)
api_v1_router.include_router(blogs.router)
api_v1_router.include_router(providers.router)
api_v1_router.include_router(knowledge.router)
api_v1_router.include_router(generation.router)
api_v1_router.include_router(documents.router)
