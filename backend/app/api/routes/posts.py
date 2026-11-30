"""Post and image-related public API routes."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.api.deps import rate_limit, require_api_key
from app.api.errors import AUTH, LIMITED, NOT_FOUND
from app.models.api import LibraryStats, PostList, PostSummary
from app.models.domain import Article
from app.storage import store

router = APIRouter()


@router.get("/posts", tags=["Posts"], summary="List posts", dependencies=[Depends(require_api_key)], responses=AUTH)
def list_posts() -> PostList:
    articles = store.list_articles()
    return PostList(
        stats=LibraryStats(**store.stats(articles)),
        posts=[
            PostSummary(
                slug=a.slug,
                title=a.title,
                excerpt=a.excerpt,
                tags=a.tags,
                status=a.status,
                words=a.word_count,
                reading_minutes=a.reading_minutes,
                sources=len(a.sources),
                images=len(a.images),
                created_at=a.created_at,
                url=f"/site/posts/{a.slug}/index.html",
            )
            for a in articles
        ],
    )


@router.get(
    "/posts/{slug}",
    tags=["Posts"],
    summary="Get a post as JSON",
    response_model=Article,
    dependencies=[Depends(require_api_key)],
    responses={**AUTH, **NOT_FOUND},
)
def get_post(slug: str) -> dict:
    article = store.load_article(slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return article.model_dump(mode="json")


@router.get(
    "/posts/{slug}/markdown",
    tags=["Posts"],
    summary="Download a post as Markdown",
    dependencies=[Depends(require_api_key)],
    responses={**AUTH, **NOT_FOUND, 200: {"content": {"text/markdown": {}}}},
    response_class=FileResponse,
)
def get_post_markdown(slug: str) -> FileResponse:
    path = store.posts_dir() / slug / "article.md"
    if store.load_article(slug) is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Post not found")
    return FileResponse(path, media_type="text/markdown", filename=f"{slug}.md")


@router.delete(
    "/posts/{slug}",
    status_code=204,
    tags=["Posts"],
    summary="Delete a post",
    dependencies=[Depends(require_api_key), Depends(rate_limit)],
    responses={**AUTH, **NOT_FOUND, **LIMITED},
)
def delete_post(slug: str) -> None:
    if not store.delete_article(slug):
        raise HTTPException(status_code=404, detail="Post not found")
