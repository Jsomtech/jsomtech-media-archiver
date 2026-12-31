"""Dashboard overview metrics and Recharts analytics strictly from real SQLite data."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.api.deps import get_services, serialize_job
from backend.app.schemas import (
    DashboardOverviewResponse,
    DownloadOutcomeStats,
    FormatDistributionPoint,
    LatestActivityItem,
    MonthlyCountPoint,
    YearlyPostsPoint,
)
from backend.database.session import get_db
from backend.models.entities import (
    DownloadedImage,
    DownloadError,
    DownloadJob,
    DuplicateImage,
    FacebookAttachment,
    FacebookPage,
    FacebookPost,
)
from backend.services.container import ServiceContainer

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> DashboardOverviewResponse:
    """Return real archive statistics and chart datasets (never returns fabricated/mock data)."""
    creds_status = services.credentials.get_public_status(db)
    creds = services.credentials.resolve(db)

    page = None
    if creds.page_id:
        page = db.query(FacebookPage).filter(FacebookPage.page_id == creds.page_id).first()
    if not page:
        page = db.query(FacebookPage).order_by(FacebookPage.updated_at.desc()).first()

    total_posts = db.query(func.count(FacebookPost.id)).scalar() or 0
    image_posts = (
        db.query(func.count(FacebookPost.id))
        .filter(FacebookPost.has_images.is_(True))
        .scalar()
        or 0
    )
    text_only_posts = (
        db.query(func.count(FacebookPost.id))
        .filter(FacebookPost.is_text_only.is_(True))
        .scalar()
        or 0
    )

    total_downloaded = (
        db.query(func.count(DownloadedImage.id))
        .filter(DownloadedImage.is_deleted.is_(False))
        .scalar()
        or 0
    )
    total_bytes = (
        db.query(func.coalesce(func.sum(DownloadedImage.file_size), 0))
        .filter(DownloadedImage.is_deleted.is_(False))
        .scalar()
        or 0
    )
    total_duplicates = db.query(func.count(DuplicateImage.id)).scalar() or 0
    failed_downloads = (
        db.query(func.count(FacebookAttachment.id))
        .filter(FacebookAttachment.download_status == "failed")
        .scalar()
        or 0
    )
    pending_attachments = (
        db.query(func.count(FacebookAttachment.id))
        .filter(FacebookAttachment.download_status.in_(["pending", "downloading"]))
        .scalar()
        or 0
    )

    latest_job = (
        db.query(DownloadJob)
        .order_by(DownloadJob.created_at.desc(), DownloadJob.id.desc())
        .first()
    )
    if latest_job:
        latest_activity = LatestActivityItem(
            job_uid=latest_job.job_uid,
            status=latest_job.status,
            timestamp=latest_job.updated_at or latest_job.created_at,
            summary=latest_job.current_item
            or f"Job {latest_job.job_uid} ({latest_job.status}): {latest_job.images_downloaded} posters archived.",
        )
    else:
        latest_activity = LatestActivityItem(
            summary="No archive runs yet. Connect your JSOMTECH Facebook Page and click DOWNLOAD ALL POSTERS."
        )

    # Chart 1: Images downloaded by month (YYYY-MM)
    monthly_dl: Dict[str, int] = defaultdict(int)
    monthly_rows = (
        db.query(
            DownloadedImage.publication_year,
            DownloadedImage.publication_month,
            func.count(DownloadedImage.id),
        )
        .filter(DownloadedImage.is_deleted.is_(False))
        .group_by(DownloadedImage.publication_year, DownloadedImage.publication_month)
        .all()
    )
    for yr, mo, cnt in monthly_rows:
        if yr and mo:
            monthly_dl[f"{int(yr):04d}-{int(mo):02d}"] += int(cnt)

    dup_monthly: Dict[str, int] = defaultdict(int)
    for dup in db.query(DuplicateImage).all():
        if dup.detected_at:
            key = f"{dup.detected_at.year:04d}-{dup.detected_at.month:02d}"
            dup_monthly[key] += 1

    all_months = sorted(set(monthly_dl.keys()) | set(dup_monthly.keys()))
    images_by_month = [
        MonthlyCountPoint(
            month=m,
            downloaded=monthly_dl.get(m, 0),
            duplicates=dup_monthly.get(m, 0),
        )
        for m in all_months
    ]

    # Chart 2: Posts retrieved by year
    yearly_map: Dict[str, Dict[str, int]] = defaultdict(
        lambda: {"total": 0, "image": 0, "text": 0}
    )
    post_year_rows = (
        db.query(
            FacebookPost.publication_year,
            FacebookPost.has_images,
            func.count(FacebookPost.id),
        )
        .group_by(FacebookPost.publication_year, FacebookPost.has_images)
        .all()
    )
    for yr, has_img, cnt in post_year_rows:
        ykey = str(int(yr)) if yr else "Unknown"
        yearly_map[ykey]["total"] += int(cnt)
        if has_img:
            yearly_map[ykey]["image"] += int(cnt)
        else:
            yearly_map[ykey]["text"] += int(cnt)

    posts_by_year = [
        YearlyPostsPoint(
            year=y,
            total_posts=vals["total"],
            image_posts=vals["image"],
            text_only_posts=vals["text"],
        )
        for y, vals in sorted(yearly_map.items())
    ]

    # Chart 3: Image format distribution
    fmt_rows = (
        db.query(
            DownloadedImage.image_format,
            func.count(DownloadedImage.id),
            func.coalesce(func.sum(DownloadedImage.file_size), 0),
        )
        .filter(DownloadedImage.is_deleted.is_(False))
        .group_by(DownloadedImage.image_format)
        .all()
    )
    format_distribution = [
        FormatDistributionPoint(
            format=str(fmt or "UNKNOWN"),
            count=int(cnt),
            bytes=int(sz),
        )
        for fmt, cnt, sz in fmt_rows
    ]

    # Chart 4: Download success and failure statistics
    unresolved_errors = (
        db.query(func.count(DownloadError.id))
        .filter(DownloadError.resolved.is_(False))
        .scalar()
        or 0
    )
    download_stats = DownloadOutcomeStats(
        downloaded=int(total_downloaded),
        duplicates=int(total_duplicates),
        failed=int(max(failed_downloads, unresolved_errors)),
        pending=int(pending_attachments),
    )

    active_job = None
    if latest_job and latest_job.status in {"running", "queued", "paused", "interrupted"}:
        active_job = serialize_job(latest_job)

    return DashboardOverviewResponse(
        is_configured=creds_status.is_ready_for_download,
        connected_page_name=page.name if page else None,
        connected_page_id=page.page_id if page else (creds.page_id or None),
        total_accessible_posts=int(total_posts),
        total_image_posts=int(image_posts),
        total_text_only_posts=int(text_only_posts),
        total_downloaded_posters=int(total_downloaded),
        total_downloaded_bytes=int(total_bytes),
        duplicate_images_detected=int(total_duplicates),
        failed_downloads=int(failed_downloads),
        pending_attachments=int(pending_attachments),
        latest_activity=latest_activity,
        images_by_month=images_by_month,
        posts_by_year=posts_by_year,
        format_distribution=format_distribution,
        download_stats=download_stats,
        active_job=active_job,
    )
