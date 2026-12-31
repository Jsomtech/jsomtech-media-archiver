"""Export Center API: streaming ZIP exports (A-F), standalone CSV, progress, and downloads."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy.orm import Session

from backend.api.deps import get_services
from backend.app.schemas import ExportCreateRequest, ExportJobResponse
from backend.database.session import get_db
from backend.models.entities import DownloadedImage, ExportJob
from backend.services.container import ServiceContainer
from backend.services.export_service import generate_metadata_csv_text

router = APIRouter(prefix="/exports", tags=["Export Center"])


def _serialize_export(job: ExportJob) -> ExportJobResponse:
    return ExportJobResponse(
        id=job.id,
        export_uid=job.export_uid,
        export_type=job.export_type,
        status=job.status,
        total_files=job.total_files,
        processed_files=job.processed_files,
        progress_percent=job.progress_percent,
        output_filename=job.output_filename,
        file_size=job.file_size,
        error_message=job.error_message,
        download_url=f"/api/exports/{job.id}/download"
        if job.status == "completed" and job.output_path
        else None,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )


@router.get("", response_model=List[ExportJobResponse])
def list_exports(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[ExportJobResponse]:
    jobs = (
        db.query(ExportJob)
        .order_by(ExportJob.created_at.desc(), ExportJob.id.desc())
        .limit(limit)
        .all()
    )
    return [_serialize_export(j) for j in jobs]


@router.post("", response_model=ExportJobResponse)
async def create_export(
    payload: ExportCreateRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> ExportJobResponse:
    """Start a streaming ZIP archive export job (Modes A-F + Behance)."""
    try:
        job = services.exports.create_export_job(
            db,
            export_type=payload.export_type,
            year=payload.year,
            month=payload.month,
            image_ids=payload.image_ids,
            collection_id=payload.collection_id,
            run_in_background=True,
        )
        return _serialize_export(job)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{export_id}", response_model=ExportJobResponse)
def get_export_status(
    export_id: int, db: Session = Depends(get_db)
) -> ExportJobResponse:
    job = db.get(ExportJob, export_id)
    if not job:
        raise HTTPException(status_code=404, detail="Export job not found.")
    return _serialize_export(job)


@router.get("/{export_id}/download")
def download_export_zip(
    export_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> FileResponse:
    """Stream completed ZIP export directly from disk."""
    job = db.get(ExportJob, export_id)
    if not job:
        raise HTTPException(status_code=404, detail="Export job not found.")
    if job.status != "completed" or not job.output_path:
        raise HTTPException(
            status_code=409,
            detail=f"Export job is not ready for download (status: {job.status}).",
        )
    try:
        file_path = services.storage.resolve_archive_file(job.output_path)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Export ZIP file not found on disk.")

    return FileResponse(
        file_path,
        media_type="application/zip",
        filename=job.output_filename or file_path.name,
        headers={
            "Content-Disposition": f'attachment; filename="{job.output_filename or file_path.name}"'
        },
    )


@router.delete("/{export_id}")
def delete_export(
    export_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> dict:
    job = db.get(ExportJob, export_id)
    if not job:
        raise HTTPException(status_code=404, detail="Export job not found.")
    if job.output_path:
        try:
            p = services.storage.resolve_archive_file(job.output_path)
            if p.exists() and p.is_file():
                p.unlink()
        except ValueError:
            pass
    db.delete(job)
    db.commit()
    return {"deleted": True, "id": export_id}


@router.get("/metadata/csv", response_class=PlainTextResponse)
def download_metadata_csv(db: Session = Depends(get_db)) -> PlainTextResponse:
    """Generate and download the full metadata CSV with exact Section 10 columns."""
    images = (
        db.query(DownloadedImage)
        .filter(DownloadedImage.is_deleted.is_(False))
        .order_by(DownloadedImage.publication_date.desc(), DownloadedImage.id.desc())
        .all()
    )
    csv_text = generate_metadata_csv_text(images)
    return PlainTextResponse(
        "\ufeff" + csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="JSOMTECH_archive_metadata.csv"'
        },
    )
