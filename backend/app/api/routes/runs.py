"""Blog generation job routes."""

import time

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.deps import rate_limit, require_api_key
from app.api.errors import AUTH, LIMITED, NOT_FOUND
from app.models.api import CreateBlogRequest, ErrorResponse, FeedbackRequest, JobResponse
from app.services import runs

router = APIRouter()
_STAGES = ["research", "plan", "write", "assemble", "review", "publish", "done"]


def job_response(job: runs.Job) -> JobResponse:
    last = job.events[-1] if job.events else None
    stage = last.stage if last else ""
    progress = 1.0 if job.status == "done" else ((_STAGES.index(stage) + 0.5) / len(_STAGES) if stage in _STAGES else 0.02)
    end = job.finished_at or time.time()
    return JobResponse(
        id=job.id,
        status=job.status,
        topic=job.topic,
        interactive=job.interactive,
        stage=stage,
        message=last.message if last else "",
        progress=round(min(progress, 0.99) if job.status != "done" else 1.0, 2),
        events=job.events,
        pending=job.pending,
        elapsed_s=round(end - (job.started_at or job.created_at), 1),
        slug=job.slug,
        url=f"/site/posts/{job.slug}/index.html" if job.slug else None,
        error=job.error,
    )


@router.post(
    "/blogs",
    status_code=202,
    tags=["Generation"],
    summary="Start generating a blog post",
    dependencies=[Depends(require_api_key), Depends(rate_limit)],
    responses={**AUTH, **LIMITED},
)
def create_blog(req: CreateBlogRequest, request: Request) -> JobResponse:
    try:
        job = runs.get_manager().submit(
            req.topic.strip(),
            req.length,
            req.tone,
            req.audience.strip(),
            request.state.request_id,
            interactive=req.interactive,
        )
    except runs.QueueFull:
        raise HTTPException(status_code=429, detail="Generation queue is full; try again shortly", headers={"Retry-After": "30"}) from None
    return job_response(job)


@router.get(
    "/jobs/{job_id}",
    tags=["Generation"],
    summary="Get generation job status",
    dependencies=[Depends(require_api_key)],
    responses={**AUTH, **NOT_FOUND},
)
def get_job(job_id: str) -> JobResponse:
    job = runs.get_manager().get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Unknown job")
    return job_response(job)


@router.post(
    "/jobs/{job_id}/feedback",
    status_code=202,
    tags=["Generation"],
    summary="Answer a paused (interactive) job",
    dependencies=[Depends(require_api_key), Depends(rate_limit)],
    responses={
        **AUTH,
        **NOT_FOUND,
        **LIMITED,
        409: {"model": ErrorResponse, "description": "The job is not waiting for input."},
        422: {"model": ErrorResponse, "description": "The answer does not fit the step the job is paused at."},
    },
)
def submit_feedback(job_id: str, req: FeedbackRequest, request: Request) -> JobResponse:
    try:
        job = runs.get_manager().resume(job_id, req.model_dump(exclude_none=True), request.state.request_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown job") from None
    except runs.NotAwaitingInput:
        raise HTTPException(status_code=409, detail="Job is not waiting for input") from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return job_response(job)
