"""Research and system routes."""

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import rate_limit, require_api_key
from app.api.errors import AUTH, LIMITED
from app.models.api import ErrorResponse, HealthResponse, MessageResponse, PreviewResponse, TopicRequest
from app.services import runs

router = APIRouter()


@router.get("/health", tags=["System"], summary="Liveness probe")
def health() -> HealthResponse:
    return HealthResponse(status="ok", version="1.0.0")


@router.get(
    "/ollama/check",
    tags=["System"],
    summary="Check the local model server",
    dependencies=[Depends(require_api_key), Depends(rate_limit)],
    responses={**AUTH, **LIMITED, 503: {"model": ErrorResponse, "description": "Ollama is not reachable or the model is missing."}},
)
def ollama_check() -> MessageResponse:
    try:
        return MessageResponse(message=runs.check_ollama())
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Ollama unavailable: {type(exc).__name__}") from exc


@router.post(
    "/preview",
    tags=["Generation"],
    summary="Preview the research for a topic",
    dependencies=[Depends(require_api_key), Depends(rate_limit)],
    responses={**AUTH, **LIMITED, 502: {"model": ErrorResponse, "description": "Research providers failed."}},
)
def preview(req: TopicRequest) -> PreviewResponse:
    try:
        return PreviewResponse.model_validate(runs.preview(req.topic))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Research failed: {type(exc).__name__}") from exc
