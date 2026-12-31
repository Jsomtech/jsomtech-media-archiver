"""Streaming ZIP & CSV export service (modes A-F + Behance Portfolio Preparation)."""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy.orm import Session, sessionmaker

from backend.app.security import safe_resolve_within, sanitize_filename_component
from backend.models.entities import (
    Collection,
    CollectionImage,
    DownloadedImage,
    DuplicateImage,
    ExportJob,
)
from backend.services.storage import ArchiveStorageService, CSV_METADATA_COLUMNS

logger = logging.getLogger("jsomtech_archive.exports")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def generate_metadata_csv_text(images: Iterable[DownloadedImage]) -> str:
    """Generate CSV containing exact columns required by Section 10."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_METADATA_COLUMNS)
    writer.writeheader()
    for img in images:
        pub_date = img.publication_date.isoformat() if img.publication_date else ""
        writer.writerow(
            {
                "filename": img.filename,
                "post_id": img.fb_post_id,
                "caption": img.caption or "",
                "publication_date": pub_date,
                "facebook_url": img.facebook_post_url or "",
                "image_width": img.width,
                "image_height": img.height,
                "file_size": img.file_size,
                "sha256": img.sha256_hash,
            }
        )
    return buf.getvalue()


def generate_behance_portfolio_document(
    collection: Collection, ordered_items: List[CollectionImage]
) -> str:
    """Generate a ready-to-use Behance Portfolio Project Markdown brief for manual upload."""
    title = collection.behance_project_title or f"JSOMTECH — {collection.name}"
    tags = collection.behance_tags or "Graphic Design,Branding,JSOMTECH,Poster Design"
    description = (
        collection.behance_description_draft
        or collection.description
        or f"Curated visual designs by JSOMTECH for {collection.name}."
    )
    lines = [
        f"# {title}",
        "",
        "> **Prepared by JSOMTECH MEDIA ARCHIVE for manual Behance publishing.**",
        "> *Your Creative History. Organized. Preserved. Accessible.*",
        "",
        "## Project Metadata",
        f"- **Collection**: {collection.name}",
        f"- **Category**: {collection.category}",
        f"- **Company**: JSOMTECH – Digital Solutions & Technology Innovation",
        f"- **Website**: https://jsomtech.com",
        f"- **Facebook Page**: https://www.facebook.com/Jsomtech",
        f"- **Total Posters Included**: {len(ordered_items)}",
        f"- **Suggested Behance Tags**: {tags}",
        f"- **Generated On**: {utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "## Project Description Draft",
        "",
        description.strip(),
        "",
        "## Ordered Poster Sequence (Original High-Resolution Assets)",
        "",
    ]

    for idx, item in enumerate(ordered_items, start=1):
        img = item.image
        if not img:
            continue
        pub = img.publication_date.strftime("%Y-%m-%d") if img.publication_date else "Unknown date"
        cap = (item.caption_override or img.caption or "").strip()
        lines.append(f"### {idx:02d}. `{img.filename}`")
        lines.append(f"- **Dimensions**: {img.width} × {img.height} px ({img.image_format})")
        lines.append(f"- **File Size**: {img.file_size:,} bytes")
        lines.append(f"- **Published**: {pub}")
        if img.facebook_post_url:
            lines.append(f"- **Original Facebook Post**: {img.facebook_post_url}")
        if cap:
            lines.append(f"- **Caption / Context**: {cap}")
        lines.append("")

    lines.extend(
        [
            "---",
            "*Note: Original unmodified design images are preserved inside the `images/` directory of this package.*",
        ]
    )
    return "\n".join(lines)


class ExportService:
    """Memory-safe streaming ZIP and CSV export engine with persistent progress tracking."""

    def __init__(
        self,
        session_factory: sessionmaker,
        storage: Optional[ArchiveStorageService] = None,
    ) -> None:
        self.session_factory = session_factory
        self.storage = storage or ArchiveStorageService()
        self._tasks: Dict[int, asyncio.Task[None]] = {}

    def _query_images(
        self,
        db: Session,
        export_type: str,
        *,
        year: Optional[int] = None,
        month: Optional[int] = None,
        image_ids: Optional[List[int]] = None,
        collection_id: Optional[int] = None,
    ) -> List[DownloadedImage]:
        if export_type == "behance_portfolio":
            if not collection_id:
                raise ValueError("collection_id is required for Behance portfolio export.")
            items = (
                db.query(CollectionImage)
                .filter(CollectionImage.collection_id == collection_id)
                .order_by(CollectionImage.sort_order.asc(), CollectionImage.id.asc())
                .all()
            )
            return [ci.image for ci in items if ci.image and not ci.image.is_deleted]

        q = db.query(DownloadedImage).filter(DownloadedImage.is_deleted.is_(False))
        if export_type == "selected":
            if not image_ids:
                raise ValueError("At least one image must be selected for selected export.")
            q = q.filter(DownloadedImage.id.in_(image_ids))
        elif export_type == "by_year" and year is not None:
            q = q.filter(DownloadedImage.publication_year == year)
        elif export_type == "by_month":
            if year is not None:
                q = q.filter(DownloadedImage.publication_year == year)
            if month is not None:
                q = q.filter(DownloadedImage.publication_month == month)

        return q.order_by(
            DownloadedImage.publication_date.desc(), DownloadedImage.id.desc()
        ).all()

    def create_export_job(
        self,
        db: Session,
        *,
        export_type: str,
        year: Optional[int] = None,
        month: Optional[int] = None,
        image_ids: Optional[List[int]] = None,
        collection_id: Optional[int] = None,
        run_in_background: bool = True,
    ) -> ExportJob:
        """Create an ExportJob row and execute ZIP packaging asynchronously (or synchronously in tests)."""
        self.storage.ensure_structure()
        images = self._query_images(
            db,
            export_type,
            year=year,
            month=month,
            image_ids=image_ids,
            collection_id=collection_id,
        )
        if not images and export_type != "complete_archive":
            raise ValueError("No downloaded images match the selected export criteria.")

        params = {
            "year": year,
            "month": month,
            "image_ids": image_ids,
            "collection_id": collection_id,
        }
        job = ExportJob(
            export_uid=f"EXP-{uuid.uuid4().hex[:10].upper()}",
            export_type=export_type,
            status="queued",
            params_json=json.dumps(params),
            total_files=len(images),
            processed_files=0,
            progress_percent=0.0,
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        if run_in_background:
            task = asyncio.create_task(self._execute_export_async(job.id))
            self._tasks[job.id] = task
            task.add_done_callback(lambda _t, jid=job.id: self._tasks.pop(jid, None))
        else:
            self._execute_export_sync(job.id)
            db.refresh(job)

        return job

    async def _execute_export_async(self, export_job_id: int) -> None:
        await asyncio.to_thread(self._execute_export_sync, export_job_id)

    def _execute_export_sync(self, export_job_id: int) -> None:
        """Stream files directly from disk into ZIP archive without buffering all files in memory."""
        with self.session_factory() as db:
            job = db.get(ExportJob, export_job_id)
            if not job:
                return
            params = json.loads(job.params_json or "{}")
            export_type = job.export_type
            job.status = "running"
            db.commit()

            try:
                images = self._query_images(
                    db,
                    export_type,
                    year=params.get("year"),
                    month=params.get("month"),
                    image_ids=params.get("image_ids"),
                    collection_id=params.get("collection_id"),
                )

                timestamp = utcnow().strftime("%Y%m%d_%H%M%S")
                collection: Optional[Collection] = None
                ordered_collection_items: List[CollectionImage] = []

                if export_type == "behance_portfolio":
                    collection = db.get(Collection, params.get("collection_id"))
                    if not collection:
                        raise ValueError("Collection not found.")
                    ordered_collection_items = (
                        db.query(CollectionImage)
                        .filter(CollectionImage.collection_id == collection.id)
                        .order_by(CollectionImage.sort_order.asc(), CollectionImage.id.asc())
                        .all()
                    )
                    safe_slug = sanitize_filename_component(collection.slug, max_length=40)
                    zip_name = f"JSOMTECH_BEHANCE_{safe_slug}_{timestamp}.zip"
                else:
                    suffix = export_type.upper()
                    if params.get("year"):
                        suffix += f"_{params['year']}"
                    if params.get("month"):
                        suffix += f"_{int(params['month']):02d}"
                    zip_name = f"JSOMTECH_ARCHIVE_{suffix}_{timestamp}.zip"

                out_path = safe_resolve_within(self.storage.exports_dir, zip_name)
                tmp_path = out_path.with_suffix(".zip.tmp")

                total = max(len(images), 1)
                job.total_files = len(images)
                db.commit()

                # ZIP_STORED for already-compressed images avoids CPU spikes and keeps streaming fast,
                # while text metadata entries use ZIP_DEFLATED.
                with zipfile.ZipFile(tmp_path, mode="w", allowZip64=True) as zf:
                    if export_type == "behance_portfolio" and collection is not None:
                        brief_md = generate_behance_portfolio_document(
                            collection, ordered_collection_items
                        )
                        zf.writestr(
                            "BEHANCE_PROJECT_BRIEF.md",
                            brief_md.encode("utf-8"),
                            compress_type=zipfile.ZIP_DEFLATED,
                        )
                        zf.writestr(
                            "portfolio_metadata.csv",
                            generate_metadata_csv_text(images).encode("utf-8-sig"),
                            compress_type=zipfile.ZIP_DEFLATED,
                        )
                        zf.writestr(
                            "portfolio_metadata.json",
                            json.dumps(
                                {
                                    "collection": collection.name,
                                    "behance_project_title": collection.behance_project_title,
                                    "behance_description_draft": collection.behance_description_draft,
                                    "behance_tags": collection.behance_tags,
                                    "total_posters": len(images),
                                    "posters": [
                                        {
                                            "order": idx,
                                            "filename": img.filename,
                                            "post_id": img.fb_post_id,
                                            "width": img.width,
                                            "height": img.height,
                                            "sha256": img.sha256_hash,
                                        }
                                        for idx, img in enumerate(images, start=1)
                                    ],
                                },
                                indent=2,
                                ensure_ascii=False,
                            ).encode("utf-8"),
                            compress_type=zipfile.ZIP_DEFLATED,
                        )

                    for idx, img in enumerate(images, start=1):
                        disk_file = self._resolve_best_source_file(img)
                        if disk_file and disk_file.exists():
                            arcname = self._compute_arcname(export_type, img, idx)
                            # zipfile.write streams chunk-by-chunk from disk (never loads all files in RAM)
                            zf.write(disk_file, arcname=arcname, compress_type=zipfile.ZIP_STORED)

                        job.processed_files = idx
                        job.progress_percent = round((idx / total) * 95.0, 1)
                        if idx % 10 == 0 or idx == len(images):
                            db.commit()

                    # Mode E & F: include CSV metadata
                    if export_type in {"with_csv", "complete_archive"}:
                        csv_text = generate_metadata_csv_text(images)
                        zf.writestr(
                            "Metadata/archive_metadata.csv",
                            csv_text.encode("utf-8-sig"),
                            compress_type=zipfile.ZIP_DEFLATED,
                        )

                    # Mode F: Complete archive includes JSON metadata + Duplicate reports
                    if export_type == "complete_archive":
                        meta_payload = {
                            "archive": "JSOMTECH MEDIA ARCHIVE",
                            "company": "JSOMTECH – Digital Solutions & Technology Innovation",
                            "website": "https://jsomtech.com",
                            "facebook_page": "https://www.facebook.com/Jsomtech",
                            "exported_at": utcnow().isoformat(),
                            "total_images": len(images),
                            "images": [
                                {
                                    "filename": img.filename,
                                    "post_id": img.fb_post_id,
                                    "attachment_id": img.fb_attachment_id,
                                    "caption": img.caption or "",
                                    "publication_date": img.publication_date.isoformat()
                                    if img.publication_date
                                    else "",
                                    "facebook_url": img.facebook_post_url or "",
                                    "download_date": img.download_date.isoformat()
                                    if img.download_date
                                    else "",
                                    "width": img.width,
                                    "height": img.height,
                                    "format": img.image_format,
                                    "file_size": img.file_size,
                                    "sha256": img.sha256_hash,
                                }
                                for img in images
                            ],
                        }
                        zf.writestr(
                            "Metadata/archive_metadata.json",
                            json.dumps(meta_payload, indent=2, ensure_ascii=False).encode("utf-8"),
                            compress_type=zipfile.ZIP_DEFLATED,
                        )

                        dups = db.query(DuplicateImage).order_by(DuplicateImage.detected_at.desc()).all()
                        dup_rows = [
                            {
                                "id": d.id,
                                "sha256_hash": d.sha256_hash,
                                "duplicate_type": d.duplicate_type,
                                "status": d.status,
                                "original_filename": d.original_image.filename if d.original_image else "",
                                "duplicate_post_id": d.duplicate_fb_post_id or "",
                                "detected_at": d.detected_at.isoformat() if d.detected_at else "",
                                "notes": d.notes or "",
                            }
                            for d in dups
                        ]
                        zf.writestr(
                            "Duplicate_Reports/duplicate_report.json",
                            json.dumps(dup_rows, indent=2, ensure_ascii=False).encode("utf-8"),
                            compress_type=zipfile.ZIP_DEFLATED,
                        )

                        dup_buf = io.StringIO()
                        dup_writer = csv.DictWriter(
                            dup_buf,
                            fieldnames=[
                                "id",
                                "sha256_hash",
                                "duplicate_type",
                                "status",
                                "original_filename",
                                "duplicate_post_id",
                                "detected_at",
                                "notes",
                            ],
                        )
                        dup_writer.writeheader()
                        for r in dup_rows:
                            dup_writer.writerow(r)
                        zf.writestr(
                            "Duplicate_Reports/duplicate_report.csv",
                            dup_buf.getvalue().encode("utf-8-sig"),
                            compress_type=zipfile.ZIP_DEFLATED,
                        )

                tmp_path.replace(out_path)
                job.status = "completed"
                job.progress_percent = 100.0
                job.output_filename = zip_name
                job.output_path = out_path.relative_to(self.storage.archive_root).as_posix()
                job.file_size = out_path.stat().st_size
                job.completed_at = utcnow()
                db.commit()
            except Exception as exc:
                logger.exception("Export job %s failed: %s", export_job_id, exc)
                job.status = "failed"
                job.error_message = str(exc)
                job.completed_at = utcnow()
                db.commit()

    def _resolve_best_source_file(self, img: DownloadedImage) -> Optional[Path]:
        # Prefer Original_Images copy when present to ensure original unmodified asset quality
        for rel in (img.original_copy_rel_path, img.relative_path):
            if not rel:
                continue
            try:
                p = self.storage.resolve_archive_file(rel)
                if p.exists() and p.is_file():
                    return p
            except ValueError:
                continue
        return None

    @staticmethod
    def _compute_arcname(export_type: str, img: DownloadedImage, order_index: int) -> str:
        year = f"{img.publication_year:04d}" if img.publication_year else "Unknown"
        month = f"{img.publication_month:02d}" if img.publication_month else "00"

        if export_type == "by_year":
            return f"{year}/{img.filename}"
        if export_type == "by_month":
            return f"{year}/{month}/{img.filename}"
        if export_type == "complete_archive":
            return f"Posters/{year}/{month}/{img.filename}"
        if export_type == "behance_portfolio":
            return f"images/{order_index:02d}_{img.filename}"
        if export_type == "with_csv":
            return f"Images/{img.filename}"
        return img.filename
