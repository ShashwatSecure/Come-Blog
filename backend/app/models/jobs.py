"""Models for background generation jobs."""

import time
from typing import Literal

from pydantic import BaseModel, Field

JobStatus = Literal["queued", "running", "awaiting_input", "done", "failed"]
InputKind = Literal["plan", "review"]


class JobEvent(BaseModel):
    at: float
    stage: str
    message: str


class PendingInput(BaseModel):
    kind: InputKind = Field(description="plan: approve/edit the outline. review: act on the evaluator's feedback.")
    payload: dict = Field(default_factory=dict, description="What the pipeline produced and is asking you about.")


class Job(BaseModel):
    id: str
    topic: str
    interactive: bool = False
    status: JobStatus = "queued"
    created_at: float = Field(default_factory=time.time)
    started_at: float | None = None
    finished_at: float | None = None
    events: list[JobEvent] = Field(default_factory=list)
    pending: PendingInput | None = None
    slug: str | None = None
    error: str | None = None
