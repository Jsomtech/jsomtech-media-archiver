"""Image Gallery API: search, filter, sort, serve local files, bulk download & delete."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from backend.api.deps import get_services, serialize_image
from backend.app.schemas import (
    BulkDeleteRequest,
    BulkImageIdsRequest,
    DownloadedImageResponse,
    GalleryFilterMeta,
    PaginatedImagesResponse,
)
from backend.database.session import get_db
from backend.models.entities import DownloadedImage
from backend.services.container import ServiceContainer

router = APIRouter(prefix="/gallery", tags=["Image Gallery"])


@router.get("", response_model=PaginatedImagesResponse)
def list_gallery_images(
    search: Optional[str] = Query(default=None, description="Search filename or caption"),
    filename: Optional[str] = Query(default=None),
    caption: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    image_format: Optional[str] = Query(default=None),
    orientation: Optional[str] = Query(
        default=None, pattern="^(square|landscape|portrait)$"
    ),
    min_width: Optional[int] = Query(default=None, ge=1),
    min_height: Optional[int] = Query(default=None, ge=1),
    sort: str = Query(
        default="newest",
        pattern="^(newest|oldest|largest|filename_asc|filename_desc)$",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=36, ge=1, le=120),
    db: Session = Depends(get_db),
) -> PaginatedImagesResponse:
    """Search, filter, and sort archived posters."""
    base_q = db.query(DownloadedImage).filter(DownloadedImage.is_deleted.is_(False))

    # Populate filter metadata from active archive
    years = sorted(
        {
            int(r[0])
            for r in base_q.with_entities(DownloadedImage.publication_year).distinct().all()
            if r[0] is not None
        },
        reverse=True,
    )
    months = sorted(
        {
            int(r[0])
            for r in base_q.with_entities(DownloadedImage.publication_month).distinct().all()
            if r[0] is not None
        }
    )
    formats = sorted(
        {
            str(r[0])
            for r in base_q.with_entities(DownloadedImage.image_format).distinct().all()
            if r[0]
        }
    )

    q = base_q
    if search and search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            (DownloadedImage.filename.ilike(like))
            | (DownloadedImage.caption.ilike(like))
            | (DownloadedImage.fb_post_id.ilike(like))
        )
    if filename and filename.strip():
        q = q.filter(DownloadedImage.filename.ilike(f"%{filename.strip()}%"))
    if caption and caption.strip():
        q = q.filter(DownloadedImage.caption.ilike(f"%{caption.strip()}%"))
    if year is not None:
        q = q.filter(DownloadedImage.publication_year == year)
    if month is not None:
        q = q.filter(DownloadedImage.publication_month == month)
    if image_format and image_format.strip():
        q = q.filter(DownloadedImage.image_format == image_format.strip().upper())
    if min_width is not None:
        q = q.filter(DownloadedImage.width >= min_width)
    if min_height is not None:
        q = q.filter(DownloadedImage.height >= min_height)
    if orientation == "square":
        q = q.filter(DownloadedImage.width == DownloadedImage.height)
    elif orientation == "landscape":
        q = q.filter(DownloadedImage.width > DownloadedImage.height)
    elif orientation == "portrait":
        q = q.filter(DownloadedImage.height > DownloadedImage.width)

    if sort == "oldest":
        q = q.order_by(asc(DownloadedImage.publication_date), asc(DownloadedImage.id))
    elif sort == "largest":
        q = q.order_by(desc(DownloadedImage.file_size), desc(DownloadedImage.id))
    elif sort == "filename_asc":
        q = q.order_by(asc(DownloadedImage.filename))
    elif sort == "filename_desc":
        q = q.order_by(desc(DownloadedImage.filename))
    else:
        q = q.order_by(desc(DownloadedImage.publication_date), desc(DownloadedImage.id))

    total = q.count()
    rows = q.offset((page - 1) * page_size).limit(page_size).all()

    return PaginatedImagesResponse(
        items=[serialize_image(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        filters=GalleryFilterMeta(years=years, months=months, formats=formats),
    )


@router.get("/{image_id}", response_model=DownloadedImageResponse)
def get_image_detail(image_id: int, db: Session = Depends(get_db)) -> DownloadedImageResponse:
    img = (
        db.query(DownloadedImage)
        .filter(DownloadedImage.id == image_id, DownloadedImage.is_deleted.is_(False))
        .first()
    )
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")
    return serialize_image(img)


@router.get("/{image_id}/file")
def serve_image_file(
    image_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> FileResponse:
    """Serve local archived image file safely with path traversal protection."""
    img = (
        db.query(DownloadedImage)
        .filter(DownloadedImage.id == image_id, DownloadedImage.is_deleted.is_(False))
        .first()
    )
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")
    try:
        path = services.storage.resolve_archive_file(img.relative_path)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image file missing on local disk.")
    return FileResponse(path, media_type=img.mime_type, filename=img.filename)


@router.get("/{image_id}/download")
def download_single_image(
    image_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> FileResponse:
    """Download an individual poster file as an attachment."""
    img = (
        db.query(DownloadedImage)
        .filter(DownloadedImage.id == image_id, DownloadedImage.is_deleted.is_(False))
        .first()
    )
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")
    try:
        rel = img.original_copy_rel_path or img.relative_path
        path = services.storage.resolve_archive_file(rel)
        if not path.exists():
            path = services.storage.resolve_archive_file(img.relative_path)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image file missing on local disk.")
    return FileResponse(
        path,
        media_type=img.mime_type,
        filename=img.filename,
        headers={"Content-Disposition": f'attachment; filename="{img.filename}"'},
    )


@router.post("/bulk-download")
def bulk_download_selected(
    payload: BulkImageIdsRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> StreamingResponse:
    """Package selected gallery images into a ZIP download via ExportService."""
    job = services.exports.create_export_job(
        db,
        export_type="selected",
        image_ids=payload.image_ids,
        run_in_background=False,
    )
    if job.status != "completed" or not job.output_path:
        raise HTTPException(
            status_code=500, detail=job.error_message or "Failed to generate selected ZIP."
        )

    zip_path = services.storage.resolve_archive_file(job.output_path)

    def file_iterator():
        with zip_path.open("rb") as f:
            while chunk := f.read(1024 * 256):
                yield chunk

    return StreamingResponse(
        file_iterator(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{job.output_filename}"',
            "Content-Length": str(zip_path.stat().st_size),
        },
    )


@router.post("/bulk-delete")
def bulk_delete_images(
    payload: BulkDeleteRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> dict:
    """Delete selected images only after explicit confirmation."""
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Explicit confirmation (confirm=true) is required before deleting archived images.",
        )

    imgs = (
        db.query(DownloadedImage)
        .filter(
            DownloadedImage.id.in_(payload.image_ids),
            DownloadedImage.is_deleted.is_(False),
        )
        .all()
    )
    deleted_count = 0
    for img in imgs:
        if payload.delete_files_from_disk:
            services.storage.delete_stored_image_files(
                img.relative_path, img.original_copy_rel_path
            )
        img.is_deleted = True
        img.download_status = "deleted"
        deleted_count += 1

    db.commit()

    # Keep Metadata catalog synchronized after deletion
    remaining = (
        db.query(DownloadedImage)
        .filter(DownloadedImage.is_deleted.is_(False))
        .all()
    )
    services.storage.sync_metadata_catalog(remaining)

    return {"deleted_count": deleted_count}
