"""Request and response models exposed by the HTTP API."""

import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.models.domain import Length, Tone
from app.models.jobs import JobEvent, JobStatus, PendingInput


class TopicRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=300, description="What the post is about.", examples=["Why small teams need observability"])


class CreateBlogRequest(TopicRequest):
    length: Length = Field("medium", description="short = 3 sections, medium = 4, long = 6.")
    tone: Tone = "conversational"
    audience: str = Field("general readers", min_length=3, max_length=80, description="Who the post is written for.")
    interactive: bool = Field(
        False,
        description="Human in the loop: pause after planning and after every evaluation so you can steer the run "
                    "via POST /jobs/{id}/feedback. When false the pipeline runs unattended.",
    )


FeedbackPoint = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]


class PlanSectionEdit(BaseModel):
    heading: str = Field(min_length=2, max_length=120)
    brief: str = Field("", max_length=600)
    key_points: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]] = Field(
        default_factory=list, max_length=6)


class PlanEdit(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    subtitle: str = Field("", max_length=300)
    excerpt: str = Field("", max_length=300)
    tags: list[str] = Field(default_factory=list, max_length=8)
    sections: list[PlanSectionEdit] = Field(min_length=1, max_length=8)

    @field_validator("sections")
    @classmethod
    def _unique_headings(cls, sections: list[PlanSectionEdit]) -> list[PlanSectionEdit]:
        names = [s.heading.strip().lower() for s in sections]
        if len(set(names)) != len(names):
            raise ValueError("section headings must be unique")
        return sections


class FeedbackRequest(BaseModel):
    action: Literal["continue", "rewrite", "publish"] = Field(
        description="At the plan step: continue. At the review step: rewrite (another writing pass) or publish.")
    plan: PlanEdit | None = Field(None, description="Plan step only: your edited outline. Omit to approve it as proposed.")
    feedback_points: list[FeedbackPoint] | None = Field(
        None, max_length=15,
        description="Review step: the guidance for the next pass. Start from `suggested_points`, then keep, edit, drop or add. "
                    "Omit to use the evaluator's suggestions unchanged.",
    )
    sections: list[str] = Field(
        default_factory=list, max_length=8,
        description="Review step: headings to rewrite. Empty uses `suggested_sections`.")


class JobResponse(BaseModel):
    id: str = Field(description="Job id to poll at GET /jobs/{id}.")
    status: JobStatus
    topic: str
    interactive: bool = False
    stage: str = Field("", description="Current pipeline stage: research, plan, write, assemble, review, publish or done.")
    message: str = ""
    progress: float = Field(0.0, ge=0, le=1, description="Approximate completion, 0 to 1.")
    events: list[JobEvent] = Field(default_factory=list)
    pending: PendingInput | None = Field(
        None, description="Set while status is awaiting_input: what the run is asking you. Answer with POST /jobs/{id}/feedback.")
    elapsed_s: float = 0.0
    slug: str | None = Field(None, description="Set once the post is saved.")
    url: str | None = Field(None, description="Relative URL of the published post.")
    error: str | None = None


class ErrorResponse(BaseModel):
    detail: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str


class MessageResponse(BaseModel):
    message: str


class PreviewSource(BaseModel):
    id: int
    title: str
    url: str
    domain: str = ""
    snippet: str = ""
    provider: str = ""


class PreviewResponse(BaseModel):
    topic: str
    summary: str
    sources: list[PreviewSource]
    images: int = Field(description="Number of candidate open-licensed images found.")
    providers: list[str] = Field(description="Research providers that returned data.")


class PostSummary(BaseModel):
    slug: str
    title: str
    excerpt: str
    tags: list[str]
    status: Literal["published", "needs_review"]
    words: int
    reading_minutes: int
    sources: int
    images: int
    created_at: dt.datetime
    url: str


class LibraryStats(BaseModel):
    posts: int
    words: int
    images: int
    sources: int
    needs_review: int


class PostList(BaseModel):
    stats: LibraryStats
    posts: list[PostSummary]
