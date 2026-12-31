"""Shared FastAPI dependencies and serialization helpers."""

from __future__ import annotations

from fastapi import Request

from backend.app.schemas import DownloadedImageResponse, DownloadJobResponse
from backend.models.entities import DownloadedImage, DownloadJob
from backend.services.container import ServiceContainer


def get_services(request: Request) -> ServiceContainer:
    return request.app.state.services


def serialize_image(img: DownloadedImage) -> DownloadedImageResponse:
    return DownloadedImageResponse(
        id=img.id,
        filename=img.filename,
        relative_path=img.relative_path,
        fb_post_id=img.fb_post_id,
        fb_attachment_id=img.fb_attachment_id,
        caption=img.caption,
        publication_date=img.publication_date,
        publication_year=img.publication_year,
        publication_month=img.publication_month,
        facebook_post_url=img.facebook_post_url,
        download_date=img.download_date,
        width=img.width,
        height=img.height,
        image_format=img.image_format,
        mime_type=img.mime_type,
        file_size=img.file_size,
        sha256_hash=img.sha256_hash,
        download_status=img.download_status,
        image_url=f"/api/gallery/{img.id}/file",
        download_url=f"/api/gallery/{img.id}/download",
    )


def serialize_job(job: DownloadJob) -> DownloadJobResponse:
    return DownloadJobResponse(
        id=job.id,
        job_uid=job.job_uid,
        status=job.status,
        graph_api_version=job.graph_api_version,
        pages_fetched=job.pages_fetched,
        total_posts_scanned=job.total_posts_scanned,
        image_posts_found=job.image_posts_found,
        text_only_posts_skipped=job.text_only_posts_skipped,
        total_images_found=job.total_images_found,
        images_downloaded=job.images_downloaded,
        duplicates_skipped=job.duplicates_skipped,
        failed_downloads=job.failed_downloads,
        bytes_downloaded=job.bytes_downloaded,
        max_posts_limit=job.max_posts_limit,
        fetch_high_res=job.fetch_high_res,
        current_phase=job.current_phase,
        current_item=job.current_item,
        coverage_summary=job.coverage_summary,
        error_message=job.error_message,
        has_checkpoint=bool(job.next_paging_url) or job.status in {"paused", "interrupted"},
        started_at=job.started_at,
        paused_at=job.paused_at,
        completed_at=job.completed_at,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )
