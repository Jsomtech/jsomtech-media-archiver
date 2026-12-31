"""Tests for streaming ZIP exports (Modes A-F + Behance Portfolio) and exact CSV metadata."""

from __future__ import annotations

import csv
import io
import zipfile
from datetime import datetime, timezone

from backend.models.entities import (
    Collection,
    CollectionImage,
    DownloadedImage,
    DuplicateImage,
)
from backend.services.export_service import ExportService, generate_metadata_csv_text
from backend.services.storage import ArchiveStorageService, CSV_METADATA_COLUMNS
from backend.tests.conftest import make_test_image_bytes


def _seed_two_posters(db, storage: ArchiveStorageService):
    b1 = make_test_image_bytes((0, 34, 68), (1080, 1080), "JPEG")
    info1 = storage.validate_image_bytes(b1)
    dt1 = datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc)
    p1 = storage.save_image(b1, info1, dt1, "1045_1001", 1)

    b2 = make_test_image_bytes((151, 248, 39), (1200, 900), "PNG")
    info2 = storage.validate_image_bytes(b2)
    dt2 = datetime(2025, 4, 14, 9, 0, tzinfo=timezone.utc)
    p2 = storage.save_image(b2, info2, dt2, "1045_2002", 1)

    img1 = DownloadedImage(
        filename=p1.filename,
        relative_path=p1.relative_path,
        original_copy_rel_path=p1.original_copy_rel_path,
        fb_post_id="1045_1001",
        caption="JSOMTECH 2026 Brand Poster",
        publication_date=dt1,
        publication_year=2026,
        publication_month=12,
        facebook_post_url="https://www.facebook.com/Jsomtech/posts/1001",
        width=info1.width,
        height=info1.height,
        image_format=info1.image_format,
        mime_type=info1.mime_type,
        file_size=info1.file_size,
        sha256_hash=info1.sha256_hash,
    )
    img2 = DownloadedImage(
        filename=p2.filename,
        relative_path=p2.relative_path,
        original_copy_rel_path=p2.original_copy_rel_path,
        fb_post_id="1045_2002",
        caption="E-Madaaris 2025 Launch",
        publication_date=dt2,
        publication_year=2025,
        publication_month=4,
        facebook_post_url="https://www.facebook.com/Jsomtech/posts/2002",
        width=info2.width,
        height=info2.height,
        image_format=info2.image_format,
        mime_type=info2.mime_type,
        file_size=info2.file_size,
        sha256_hash=info2.sha256_hash,
    )
    db.add_all([img1, img2])
    db.flush()
    db.add(
        DuplicateImage(
            sha256_hash=img1.sha256_hash,
            original_image_id=img1.id,
            duplicate_fb_post_id="1045_9999",
            duplicate_type="exact_image",
            notes="Reposted design",
        )
    )
    db.commit()
    db.refresh(img1)
    db.refresh(img2)
    return img1, img2


def test_csv_generation_exact_columns(isolated_env):
    """Verify generated CSV matches exact required Section 10 header columns and values."""
    session_factory = isolated_env["session_factory"]
    storage: ArchiveStorageService = isolated_env["storage"]

    with session_factory() as db:
        img1, img2 = _seed_two_posters(db, storage)
        csv_text = generate_metadata_csv_text([img1, img2])
        reader = csv.DictReader(io.StringIO(csv_text))
        assert reader.fieldnames == CSV_METADATA_COLUMNS
        rows = list(reader)
        assert len(rows) == 2
        assert rows[0]["filename"] == img1.filename
        assert rows[0]["post_id"] == "1045_1001"
        assert rows[0]["image_width"] == "1080"
        assert rows[0]["image_height"] == "1080"
        assert rows[0]["sha256"] == img1.sha256_hash


def test_zip_export_modes_and_behance_package(isolated_env):
    """Verify Modes A, B, C, D, E, F and Behance Portfolio ZIP contents."""
    session_factory = isolated_env["session_factory"]
    storage: ArchiveStorageService = isolated_env["storage"]
    exports: ExportService = isolated_env["exports"]

    with session_factory() as db:
        img1, img2 = _seed_two_posters(db, storage)

        # Mode A: all_zip
        job_a = exports.create_export_job(db, export_type="all_zip", run_in_background=False)
        assert job_a.status == "completed"
        with zipfile.ZipFile(storage.resolve_archive_file(job_a.output_path)) as zf:
            assert set(zf.namelist()) == {img1.filename, img2.filename}

        # Mode B: by_year
        job_b = exports.create_export_job(
            db, export_type="by_year", year=2026, run_in_background=False
        )
        with zipfile.ZipFile(storage.resolve_archive_file(job_b.output_path)) as zf:
            assert zf.namelist() == [f"2026/{img1.filename}"]

        # Mode C: by_month
        job_c = exports.create_export_job(db, export_type="by_month", run_in_background=False)
        with zipfile.ZipFile(storage.resolve_archive_file(job_c.output_path)) as zf:
            assert f"2026/12/{img1.filename}" in zf.namelist()
            assert f"2025/04/{img2.filename}" in zf.namelist()

        # Mode D: selected
        job_d = exports.create_export_job(
            db, export_type="selected", image_ids=[img2.id], run_in_background=False
        )
        with zipfile.ZipFile(storage.resolve_archive_file(job_d.output_path)) as zf:
            assert zf.namelist() == [img2.filename]

        # Mode E: with_csv
        job_e = exports.create_export_job(db, export_type="with_csv", run_in_background=False)
        with zipfile.ZipFile(storage.resolve_archive_file(job_e.output_path)) as zf:
            names = set(zf.namelist())
            assert "Metadata/archive_metadata.csv" in names
            assert f"Images/{img1.filename}" in names

        # Mode F: complete_archive
        job_f = exports.create_export_job(
            db, export_type="complete_archive", run_in_background=False
        )
        with zipfile.ZipFile(storage.resolve_archive_file(job_f.output_path)) as zf:
            names = set(zf.namelist())
            assert "Metadata/archive_metadata.csv" in names
            assert "Metadata/archive_metadata.json" in names
            assert "Duplicate_Reports/duplicate_report.json" in names
            assert "Duplicate_Reports/duplicate_report.csv" in names
            assert f"Posters/2026/12/{img1.filename}" in names

        # Behance Portfolio Preparation ZIP
        col = db.query(Collection).filter(Collection.slug == "e-madaaris-campaign").first()
        assert col is not None
        db.add(CollectionImage(collection_id=col.id, image_id=img2.id, sort_order=0))
        db.add(CollectionImage(collection_id=col.id, image_id=img1.id, sort_order=1))
        db.commit()

        job_behance = exports.create_export_job(
            db,
            export_type="behance_portfolio",
            collection_id=col.id,
            run_in_background=False,
        )
        assert job_behance.status == "completed"
        with zipfile.ZipFile(storage.resolve_archive_file(job_behance.output_path)) as zf:
            names = set(zf.namelist())
            assert "BEHANCE_PROJECT_BRIEF.md" in names
            assert "portfolio_metadata.csv" in names
            assert "portfolio_metadata.json" in names
            assert f"images/01_{img2.filename}" in names
            assert f"images/02_{img1.filename}" in names
