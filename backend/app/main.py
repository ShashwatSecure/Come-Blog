"""Application entry point and HTTP assembly."""

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import posts, research, runs
from app.api.v1 import api_v1_router
from app.core.config import settings
from app.core.logging import configure_logging, log_event, logging_context
from app.core.security import SECURITY_HEADERS, SITE_CSP
from app.infrastructure.database import init_db
from app.storage import store

configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.site_path.mkdir(parents=True, exist_ok=True)
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    init_db()
    store.rebuild_site()
    log_event(logging.INFO, "startup", site=str(settings.site_path), auth=bool(settings.api_key))
    yield


app = FastAPI(
    title="Come-Blog API",
    version="2.0.0",
    description="Multi-user, knowledge-grounded AI content management and publishing platform.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key", "X-Request-ID"],
)


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id", "")[:64] or str(uuid.uuid4())
    request.state.request_id = request_id
    started = time.perf_counter()
    with logging_context(request_id=request_id, method=request.method, path=request.url.path):
        try:
            response = await call_next(request)
        except Exception:
            log_event(logging.ERROR, "request_failed", exc_info=True)
            raise
        response.headers["x-request-id"] = request_id
        for key, value in SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        if request.url.path.startswith("/site"):
            response.headers.setdefault("Content-Security-Policy", SITE_CSP)
            response.headers.setdefault("Cache-Control", "no-cache")
        log_event(
            logging.INFO,
            "request_completed",
            status_code=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return response


app.include_router(research.router)
app.include_router(runs.router)
app.include_router(posts.router)
app.include_router(api_v1_router)


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse("/site/index.html")


class SiteFiles(StaticFiles):
    """Serve generated content from the current settings.site_path."""

    def __init__(self) -> None:
        super().__init__(directory=settings.site_path, html=True, check_dir=False)

    async def get_response(self, path, scope):
        self.all_directories = self.get_directories(settings.site_path, None)
        return await super().get_response(path, scope)


app.mount("/site", SiteFiles(), name="site")
