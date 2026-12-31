"""Duplicate image management API (SHA-256 detection reports & safe manual cleanup)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.api.deps import get_services, serialize_image
from backend.app.schemas import (
    DuplicateCleanupRequest,
    DuplicateRecordResponse,
    DuplicateSummaryResponse,
)
from backend.database.session import get_db
from backend.models.entities import DuplicateImage, FacebookPost
from backend.services.container import ServiceContainer

router = APIRouter(prefix="/duplicates", tags=["Duplicates"])


@router.get("", response_model=DuplicateSummaryResponse)
def list_duplicates(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> DuplicateSummaryResponse:
    """List SHA-256 duplicate detections with original image references (originals are never auto-deleted)."""
    rows = (
        db.query(DuplicateImage)
        .order_by(DuplicateImage.detected_at.desc(), DuplicateImage.id.desc())
        .all()
    )

    items: List[DuplicateRecordResponse] = []
    unique_hashes = set()
    exact_cnt = 0
    att_cnt = 0
    existing_cnt = 0

    for dup in rows:
        orig = dup.original_image
        if not orig or orig.is_deleted:
            continue
        unique_hashes.add(dup.sha256_hash)
        if dup.duplicate_type == "exact_image":
            exact_cnt += 1
        elif dup.duplicate_type == "duplicate_attachment":
            att_cnt += 1
        elif dup.duplicate_type == "existing_file":
            existing_cnt += 1

        dup_post_url = None
        if dup.duplicate_post_db_id:
            p = db.get(FacebookPost, dup.duplicate_post_db_id)
            if p:
                dup_post_url = p.permalink_url

        items.append(
            DuplicateRecordResponse(
                id=dup.id,
                sha256_hash=dup.sha256_hash,
                duplicate_type=dup.duplicate_type,
                status=dup.status,
                duplicate_fb_post_id=dup.duplicate_fb_post_id,
                duplicate_fb_attachment_id=dup.duplicate_fb_attachment_id,
                duplicate_post_url=dup_post_url,
                notes=dup.notes,
                detected_at=dup.detected_at,
                original_image=serialize_image(orig),
            )
        )

    report_file = services.storage.duplicate_reports_dir / "duplicate_report.csv"
    return DuplicateSummaryResponse(
        total_duplicates=len(items),
        unique_duplicate_hashes=len(unique_hashes),
        exact_images=exact_cnt,
        duplicate_attachments=att_cnt,
        existing_files=existing_cnt,
        latest_report_path=str(report_file) if report_file.exists() else None,
        items=items,
    )


@router.post("/cleanup")
def manual_duplicate_cleanup(
    payload: DuplicateCleanupRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> dict:
    """Manually mark duplicates reviewed or clear duplicate log entries after confirmation (originals untouched)."""
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Confirmation (confirm=true) is required for manual duplicate cleanup.",
        )

    rows = (
        db.query(DuplicateImage)
        .filter(DuplicateImage.id.in_(payload.duplicate_ids))
        .all()
    )
    affected = 0
    for row in rows:
        if payload.action == "mark_reviewed":
            row.status = "reviewed"
        elif payload.action == "remove_records":
            db.delete(row)
        affected += 1

    db.commit()

    # Regenerate report file in Duplicate_Reports/
    remaining = db.query(DuplicateImage).order_by(DuplicateImage.detected_at.desc()).all()
    serialized = [
        {
            "duplicate_id": d.id,
            "sha256_hash": d.sha256_hash,
            "duplicate_type": d.duplicate_type,
            "status": d.status,
            "original_filename": d.original_image.filename if d.original_image else "",
            "original_post_id": d.original_image.fb_post_id if d.original_image else "",
            "duplicate_post_id": d.duplicate_fb_post_id or "",
            "duplicate_attachment_id": d.duplicate_fb_attachment_id or "",
            "detected_at": d.detected_at.isoformat() if d.detected_at else "",
            "notes": d.notes or "",
        }
        for d in remaining
    ]
    services.storage.write_duplicate_report(serialized)
    return {"affected": affected, "action": payload.action}


@router.get("/report/csv")
def download_duplicate_report_csv(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> FileResponse:
    """Generate and download the latest SHA-256 duplicate report CSV."""
    rows = db.query(DuplicateImage).order_by(DuplicateImage.detected_at.desc()).all()
    serialized = [
        {
            "duplicate_id": d.id,
            "sha256_hash": d.sha256_hash,
            "duplicate_type": d.duplicate_type,
            "status": d.status,
            "original_filename": d.original_image.filename if d.original_image else "",
            "original_post_id": d.original_image.fb_post_id if d.original_image else "",
            "duplicate_post_id": d.duplicate_fb_post_id or "",
            "duplicate_attachment_id": d.duplicate_fb_attachment_id or "",
            "detected_at": d.detected_at.isoformat() if d.detected_at else "",
            "notes": d.notes or "",
        }
        for d in rows
    ]
    _, csv_path = services.storage.write_duplicate_report(serialized)
    return FileResponse(
        csv_path,
        media_type="text/csv",
        filename="JSOMTECH_duplicate_report.csv",
    )
