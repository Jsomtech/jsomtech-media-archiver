"""Bulk Downloader control routes + Server-Sent Events (SSE) live progress stream."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.api.deps import get_services, serialize_job
from backend.app.schemas import (
    DownloadErrorResponse,
    DownloadJobResponse,
    StartDownloadRequest,
)
from backend.database.session import get_db
from backend.models.entities import DownloadError, DownloadJob
from backend.services.container import ServiceContainer

router = APIRouter(prefix="/downloader", tags=["Bulk Downloader"])


@router.get("/status")
def get_downloader_status(
    services: ServiceContainer = Depends(get_services),
) -> dict:
    """Return live engine state and latest download job snapshot."""
    return services.downloader.get_current_status_snapshot()


@router.get("/stream")
async def stream_download_progress(
    services: ServiceContainer = Depends(get_services),
) -> StreamingResponse:
    """Server-Sent Events endpoint pushing live bulk download progress to the React dashboard."""
    return StreamingResponse(
        services.downloader.event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/start", response_model=DownloadJobResponse)
async def start_bulk_download(
    payload: StartDownloadRequest = StartDownloadRequest(),
    services: ServiceContainer = Depends(get_services),
) -> DownloadJobResponse:
    """Start archiving all accessible Facebook Page posters in the background."""
    try:
        job = await services.downloader.start_job(
            max_posts_limit=payload.max_posts_limit,
            fetch_high_res=payload.fetch_high_res,
            posts_endpoint=payload.posts_endpoint,
        )
        return serialize_job(job)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/pause", response_model=DownloadJobResponse)
async def pause_bulk_download(
    services: ServiceContainer = Depends(get_services),
) -> DownloadJobResponse:
    """Pause the active download job safely and persist checkpoint for resume."""
    job = await services.downloader.pause_active_job()
    if not job:
        raise HTTPException(status_code=409, detail="No active download job is currently running.")
    return serialize_job(job)


@router.post("/resume/{job_id}", response_model=DownloadJobResponse)
async def resume_bulk_download(
    job_id: int,
    services: ServiceContainer = Depends(get_services),
) -> DownloadJobResponse:
    """Resume a paused or interrupted download job without restarting the entire archive."""
    try:
        job = await services.downloader.resume_job(job_id)
        return serialize_job(job)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/cancel", response_model=DownloadJobResponse)
async def cancel_bulk_download(
    services: ServiceContainer = Depends(get_services),
) -> DownloadJobResponse:
    """Cancel the currently running download job."""
    job = await services.downloader.cancel_active_job()
    if not job:
        raise HTTPException(status_code=409, detail="No active download job to cancel.")
    return serialize_job(job)


@router.post("/retry-failed", response_model=DownloadJobResponse)
async def retry_failed_downloads(
    services: ServiceContainer = Depends(get_services),
) -> DownloadJobResponse:
    """Retry only failed image downloads without re-scanning all posts."""
    try:
        job = await services.downloader.retry_failed_downloads()
        return serialize_job(job)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/jobs", response_model=List[DownloadJobResponse])
def list_download_jobs(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[DownloadJobResponse]:
    """Return persistent history of bulk download jobs."""
    jobs = (
        db.query(DownloadJob)
        .order_by(DownloadJob.created_at.desc(), DownloadJob.id.desc())
        .limit(limit)
        .all()
    )
    return [serialize_job(j) for j in jobs]


@router.get("/errors", response_model=List[DownloadErrorResponse])
def list_download_errors(
    unresolved_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[DownloadErrorResponse]:
    """Return recent download / API error logs."""
    q = db.query(DownloadError)
    if unresolved_only:
        q = q.filter(DownloadError.resolved.is_(False))
    rows = q.order_by(DownloadError.created_at.desc(), DownloadError.id.desc()).limit(limit).all()
    return [DownloadErrorResponse.model_validate(r) for r in rows]
