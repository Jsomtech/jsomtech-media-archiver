"""Facebook Posts management API with comprehensive status & media filters."""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.schemas import PaginatedPostsResponse, PostItemResponse
from backend.database.session import get_db
from backend.models.entities import DownloadedImage, FacebookPost

router = APIRouter(prefix="/posts", tags=["Posts"])


@router.get("", response_model=PaginatedPostsResponse)
def list_posts(
    filter_by: str = Query(
        default="all",
        pattern="^(all|image_posts|text_only|multiple_images|downloaded|pending|failed)$",
    ),
    search: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedPostsResponse:
    """List archived Facebook Page posts with filter counts and downloaded thumbnail links."""
    counts: Dict[str, int] = {
        "all": int(db.query(func.count(FacebookPost.id)).scalar() or 0),
        "image_posts": int(
            db.query(func.count(FacebookPost.id))
            .filter(FacebookPost.has_images.is_(True))
            .scalar()
            or 0
        ),
        "text_only": int(
            db.query(func.count(FacebookPost.id))
            .filter(FacebookPost.is_text_only.is_(True))
            .scalar()
            or 0
        ),
        "multiple_images": int(
            db.query(func.count(FacebookPost.id))
            .filter(FacebookPost.image_count > 1)
            .scalar()
            or 0
        ),
        "downloaded": int(
            db.query(func.count(FacebookPost.id))
            .filter(FacebookPost.download_status == "downloaded")
            .scalar()
            or 0
        ),
        "pending": int(
            db.query(func.count(FacebookPost.id))
            .filter(FacebookPost.download_status.in_(["pending", "downloading", "partial"]))
            .scalar()
            or 0
        ),
        "failed": int(
            db.query(func.count(FacebookPost.id))
            .filter(FacebookPost.download_status == "failed")
            .scalar()
            or 0
        ),
    }

    q = db.query(FacebookPost)
    if filter_by == "image_posts":
        q = q.filter(FacebookPost.has_images.is_(True))
    elif filter_by == "text_only":
        q = q.filter(FacebookPost.is_text_only.is_(True))
    elif filter_by == "multiple_images":
        q = q.filter(FacebookPost.image_count > 1)
    elif filter_by == "downloaded":
        q = q.filter(FacebookPost.download_status == "downloaded")
    elif filter_by == "pending":
        q = q.filter(FacebookPost.download_status.in_(["pending", "downloading", "partial"]))
    elif filter_by == "failed":
        q = q.filter(FacebookPost.download_status == "failed")

    if year is not None:
        q = q.filter(FacebookPost.publication_year == year)
    if search and search.strip():
        like_term = f"%{search.strip()}%"
        q = q.filter(
            (FacebookPost.caption.ilike(like_term))
            | (FacebookPost.fb_post_id.ilike(like_term))
        )

    total = q.count()
    posts = (
        q.order_by(FacebookPost.created_time.desc(), FacebookPost.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    # Batch-resolve first downloaded image thumbnail for displayed posts
    post_ids = [p.id for p in posts]
    thumb_map: Dict[int, DownloadedImage] = {}
    if post_ids:
        imgs = (
            db.query(DownloadedImage)
            .filter(
                DownloadedImage.post_db_id.in_(post_ids),
                DownloadedImage.is_deleted.is_(False),
            )
            .order_by(DownloadedImage.id.asc())
            .all()
        )
        for img in imgs:
            if img.post_db_id and img.post_db_id not in thumb_map:
                thumb_map[img.post_db_id] = img

    items: List[PostItemResponse] = []
    for p in posts:
        thumb = thumb_map.get(p.id)
        items.append(
            PostItemResponse(
                id=p.id,
                fb_post_id=p.fb_post_id,
                stable_uid=p.stable_uid,
                caption=p.caption,
                created_time=p.created_time,
                publication_year=p.publication_year,
                publication_month=p.publication_month,
                permalink_url=p.permalink_url,
                status_type=p.status_type,
                has_images=p.has_images,
                is_text_only=p.is_text_only,
                image_count=p.image_count,
                downloaded_count=p.downloaded_count,
                download_status=p.download_status,
                thumbnail_image_id=thumb.id if thumb else None,
                thumbnail_url=f"/api/gallery/{thumb.id}/file" if thumb else None,
            )
        )

    return PaginatedPostsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        counts=counts,
    )
