"""Local archive storage manager, Pillow image validator, and metadata writer."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from PIL import Image, UnidentifiedImageError

from backend.app.config import get_settings
from backend.app.security import (
    safe_resolve_within,
    sanitize_extension,
    sanitize_filename_component,
)

FORMAT_TO_EXT: Dict[str, str] = {
    "JPEG": ".jpg",
    "JPG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
    "GIF": ".gif",
    "BMP": ".bmp",
    "TIFF": ".tiff",
}

FORMAT_TO_MIME: Dict[str, str] = {
    "JPEG": "image/jpeg",
    "JPG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
    "GIF": "image/gif",
    "BMP": "image/bmp",
    "TIFF": "image/tiff",
}

PRESEEDED_YEARS = (2024, 2025, 2026, 2027)

CSV_METADATA_COLUMNS = [
    "filename",
    "post_id",
    "caption",
    "publication_date",
    "facebook_url",
    "image_width",
    "image_height",
    "file_size",
    "sha256",
]


@dataclass
class ValidatedImageInfo:
    width: int
    height: int
    image_format: str
    mime_type: str
    extension: str
    file_size: int
    sha256_hash: str


@dataclass
class StoredImagePaths:
    filename: str
    relative_path: str
    absolute_path: Path
    original_copy_rel_path: str
    original_copy_abs_path: Path


class ArchiveStorageService:
    """Manages JSOMTECH_MEDIA_ARCHIVE/ directories, safe filenames, and Pillow validation."""

    def __init__(self, archive_root: Optional[Path] = None) -> None:
        settings = get_settings()
        self.archive_root: Path = (archive_root or settings.archive_dir).resolve()
        self.posters_dir = self.archive_root / "Posters"
        self.original_images_dir = self.archive_root / "Original_Images"
        self.duplicate_reports_dir = self.archive_root / "Duplicate_Reports"
        self.metadata_dir = self.archive_root / "Metadata"
        self.exports_dir = self.archive_root / "Exports"
        self.logs_dir = self.archive_root / "Logs"
        self.behance_dir = self.archive_root / "Behance_Portfolio"
        self.behance_covers_dir = self.behance_dir / "Covers"
        self.behance_layouts_dir = self.behance_dir / "Layouts"
        self.behance_packages_dir = self.behance_dir / "Packages"
        self.behance_ready_dir = self.behance_dir / "Ready_To_Upload"

    def ensure_structure(self) -> None:
        """Create the required JSOMTECH_MEDIA_ARCHIVE directory hierarchy."""
        for directory in (
            self.archive_root,
            self.posters_dir,
            self.original_images_dir,
            self.duplicate_reports_dir,
            self.metadata_dir,
            self.exports_dir,
            self.logs_dir,
            self.behance_dir,
            self.behance_covers_dir,
            self.behance_layouts_dir,
            self.behance_packages_dir,
            self.behance_ready_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

        for year in PRESEEDED_YEARS:
            (self.posters_dir / str(year)).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def validate_image_bytes(raw_bytes: bytes) -> ValidatedImageInfo:
        """Verify downloaded bytes represent a valid image using Pillow and compute SHA-256."""
        if not raw_bytes or len(raw_bytes) < 32:
            raise ValueError("Downloaded payload is empty or too small to be a valid image.")

        digest = hashlib.sha256(raw_bytes).hexdigest()

        try:
            with Image.open(io.BytesIO(raw_bytes)) as img_check:
                img_check.verify()
            with Image.open(io.BytesIO(raw_bytes)) as img:
                width, height = img.size
                detected_fmt = (img.format or "JPEG").upper()
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
            raise ValueError(f"Invalid or corrupted image file: {exc}") from exc

        if width <= 0 or height <= 0:
            raise ValueError("Image has invalid zero dimensions.")

        ext = sanitize_extension(FORMAT_TO_EXT.get(detected_fmt, ".jpg"))
        mime = FORMAT_TO_MIME.get(detected_fmt, "image/jpeg")

        return ValidatedImageInfo(
            width=width,
            height=height,
            image_format=detected_fmt,
            mime_type=mime,
            extension=ext,
            file_size=len(raw_bytes),
            sha256_hash=digest,
        )

    @staticmethod
    def build_descriptive_filename(
        publication_date: Optional[datetime],
        fb_post_id: str,
        image_index: int,
        extension: str,
    ) -> str:
        """Build descriptive filename e.g. JSOMTECH_2026_12_30_POST123_IMAGE01.jpg."""
        dt = publication_date or datetime.now(timezone.utc)
        date_part = dt.strftime("%Y_%m_%d")
        # Prefer the post segment after page_id_ when Facebook returns "{page_id}_{post_id}"
        post_part_raw = fb_post_id.split("_")[-1] if "_" in fb_post_id else fb_post_id
        safe_post = sanitize_filename_component(post_part_raw, max_length=24)
        ext = sanitize_extension(extension)
        idx = max(1, int(image_index))
        return f"JSOMTECH_{date_part}_POST{safe_post}_IMAGE{idx:02d}{ext}"

    def save_image(
        self,
        raw_bytes: bytes,
        info: ValidatedImageInfo,
        publication_date: Optional[datetime],
        fb_post_id: str,
        image_index: int,
    ) -> StoredImagePaths:
        """Save image under Posters/YYYY/MM/ and preserve untouched copy in Original_Images/ without overwriting."""
        self.ensure_structure()
        dt = publication_date or datetime.now(timezone.utc)
        year_str = f"{dt.year:04d}"
        month_str = f"{dt.month:02d}"

        target_dir = safe_resolve_within(self.posters_dir, Path(year_str) / month_str)
        target_dir.mkdir(parents=True, exist_ok=True)

        base_filename = self.build_descriptive_filename(
            publication_date=dt,
            fb_post_id=fb_post_id,
            image_index=image_index,
            extension=info.extension,
        )

        # Never overwrite an existing file on disk
        filename = base_filename
        poster_path = safe_resolve_within(target_dir, filename)
        original_path = safe_resolve_within(self.original_images_dir, filename)

        if poster_path.exists() or original_path.exists():
            stem = Path(base_filename).stem
            ext = Path(base_filename).suffix
            short_hash = info.sha256_hash[:8]
            counter = 1
            while True:
                candidate = f"{stem}_{short_hash}" if counter == 1 else f"{stem}_{short_hash}_{counter}"
                filename = f"{candidate}{ext}"
                poster_path = safe_resolve_within(target_dir, filename)
                original_path = safe_resolve_within(self.original_images_dir, filename)
                if not poster_path.exists() and not original_path.exists():
                    break
                counter += 1

        # Atomic write via temporary file then rename
        tmp_path = poster_path.with_suffix(poster_path.suffix + ".tmp")
        tmp_path.write_bytes(raw_bytes)
        os.replace(tmp_path, poster_path)

        # Preserve original design file in Original_Images/ (hardlink saves space; fallback to copy)
        try:
            os.link(poster_path, original_path)
        except OSError:
            shutil.copy2(poster_path, original_path)

        rel_poster = poster_path.relative_to(self.archive_root).as_posix()
        rel_original = original_path.relative_to(self.archive_root).as_posix()

        return StoredImagePaths(
            filename=filename,
            relative_path=rel_poster,
            absolute_path=poster_path,
            original_copy_rel_path=rel_original,
            original_copy_abs_path=original_path,
        )

    def resolve_archive_file(self, relative_path: str) -> Path:
        """Safely resolve a stored relative path strictly inside archive_root."""
        return safe_resolve_within(self.archive_root, relative_path)

    def delete_stored_image_files(
        self, relative_path: str, original_copy_rel_path: Optional[str] = None
    ) -> None:
        """Delete user-confirmed poster files safely inside archive_root."""
        for rel in (relative_path, original_copy_rel_path):
            if not rel:
                continue
            target = safe_resolve_within(self.archive_root, rel)
            if target.exists() and target.is_file():
                target.unlink()

    def sync_metadata_catalog(self, images: Iterable[Any]) -> Tuple[Path, Path]:
        """Write cumulative CSV & JSON metadata catalogs inside Metadata/."""
        self.ensure_structure()
        csv_path = self.metadata_dir / "archive_metadata.csv"
        json_path = self.metadata_dir / "archive_metadata.json"

        rows: List[Dict[str, Any]] = []
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_METADATA_COLUMNS)
            writer.writeheader()
            for img in images:
                pub_iso = img.publication_date.isoformat() if img.publication_date else ""
                row = {
                    "filename": img.filename,
                    "post_id": img.fb_post_id,
                    "caption": img.caption or "",
                    "publication_date": pub_iso,
                    "facebook_url": img.facebook_post_url or "",
                    "image_width": img.width,
                    "image_height": img.height,
                    "file_size": img.file_size,
                    "sha256": img.sha256_hash,
                }
                writer.writerow(row)
                rows.append(
                    {
                        **row,
                        "attachment_id": img.fb_attachment_id,
                        "relative_path": img.relative_path,
                        "image_format": img.image_format,
                        "download_date": img.download_date.isoformat() if img.download_date else "",
                        "download_status": img.download_status,
                    }
                )

        json_path.write_text(
            json.dumps(
                {
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "archive": "JSOMTECH MEDIA ARCHIVE",
                    "total_images": len(rows),
                    "images": rows,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return csv_path, json_path

    def write_duplicate_report(self, records: List[Dict[str, Any]]) -> Tuple[Path, Path]:
        """Write JSON & CSV duplicate reports inside Duplicate_Reports/."""
        self.ensure_structure()
        json_path = self.duplicate_reports_dir / "duplicate_report.json"
        csv_path = self.duplicate_reports_dir / "duplicate_report.csv"

        json_path.write_text(
            json.dumps(
                {
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "total_duplicates": len(records),
                    "duplicates": records,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        fieldnames = [
            "duplicate_id",
            "sha256_hash",
            "duplicate_type",
            "status",
            "original_filename",
            "original_post_id",
            "duplicate_post_id",
            "duplicate_attachment_id",
            "detected_at",
            "notes",
        ]
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for rec in records:
                writer.writerow({k: rec.get(k, "") for k in fieldnames})

        return json_path, csv_path

    def get_directory_stats(self) -> List[Dict[str, Any]]:
        """Inspect actual disk usage across each folder in JSOMTECH_MEDIA_ARCHIVE/."""
        self.ensure_structure()
        folders = [
            ("Posters", self.posters_dir),
            ("Original_Images", self.original_images_dir),
            ("Duplicate_Reports", self.duplicate_reports_dir),
            ("Metadata", self.metadata_dir),
            ("Exports", self.exports_dir),
            ("Behance_Portfolio", self.behance_dir),
            ("Logs", self.logs_dir),
        ]
        stats: List[Dict[str, Any]] = []
        for name, folder in folders:
            file_count = 0
            total_bytes = 0
            if folder.exists():
                for item in folder.rglob("*"):
                    if item.is_file():
                        file_count += 1
                        try:
                            total_bytes += item.stat().st_size
                        except OSError:
                            pass
            stats.append(
                {
                    "name": name,
                    "path": str(folder),
                    "file_count": file_count,
                    "total_bytes": total_bytes,
                }
            )
        return stats

    def read_recent_logs(self, max_lines: int = 120) -> List[str]:
        """Read tail lines of Logs/app.log safely."""
        log_file = self.logs_dir / "app.log"
        if not log_file.exists():
            return []
        try:
            lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
            return lines[-max_lines:]
        except OSError:
            return []
