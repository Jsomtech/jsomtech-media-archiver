"""Tests for image downloads, Pillow validation, SHA-256 deduplication, and interrupted recovery."""

from __future__ import annotations

import asyncio

import httpx
import pytest
import respx

from backend.app.schemas import CredentialsUpdateRequest
from backend.models.entities import (
    DownloadedImage,
    DownloadJob,
    DuplicateImage,
    FacebookAttachment,
    FacebookPage,
    FacebookPost,
)
from backend.services.download_engine import DownloadEngine
from backend.services.meta_api import MetaGraphAPIClient
from backend.services.storage import ArchiveStorageService
from backend.tests.conftest import make_test_image_bytes


def test_pillow_image_validation_and_format_detection():
    """Validate real PNG/JPEG/WEBP detection and rejection of corrupt non-image payloads."""
    png_bytes = make_test_image_bytes((10, 20, 30), (1080, 1350), "PNG")
    info_png = ArchiveStorageService.validate_image_bytes(png_bytes)
    assert info_png.width == 1080
    assert info_png.height == 1350
    assert info_png.image_format == "PNG"
    assert info_png.extension == ".png"
    assert len(info_png.sha256_hash) == 64

    jpg_bytes = make_test_image_bytes((200, 100, 50), (800, 600), "JPEG")
    info_jpg = ArchiveStorageService.validate_image_bytes(jpg_bytes)
    assert info_jpg.image_format == "JPEG"
    assert info_jpg.extension == ".jpg"

    with pytest.raises(ValueError, match="Invalid or corrupted image"):
        ArchiveStorageService.validate_image_bytes(b"<html><body>Not an image!</body></html>" * 5)


@pytest.mark.asyncio
async def test_bulk_download_deduplication_and_folder_organization(isolated_env):
    """Run full mocked bulk download verifying year/month folders, descriptive filenames, retries, and SHA-256 dedup."""
    session_factory = isolated_env["session_factory"]
    storage: ArchiveStorageService = isolated_env["storage"]
    creds_service = isolated_env["credentials"]

    with session_factory() as db:
        creds_service.save_credentials(
            db,
            CredentialsUpdateRequest(
                meta_page_id="1045",
                meta_page_access_token="EAAPAGETOKEN_TEST_VALID",
                meta_graph_api_version="v22.0",
            ),
        )

    img_poster_1 = make_test_image_bytes((0, 34, 68), (1200, 1200), "JPEG")
    img_poster_2 = make_test_image_bytes((151, 248, 39), (1080, 1350), "PNG")
    # Exact duplicate of img_poster_1 posted later
    img_duplicate = img_poster_1

    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://graph.facebook.com/v22.0/1045/published_posts").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "1045_123",
                            "message": "JSOMTECH Launch Poster",
                            "created_time": "2026-12-30T10:00:00+0000",
                            "permalink_url": "https://www.facebook.com/Jsomtech/posts/123",
                            "attachments": {
                                "data": [
                                    {
                                        "id": "att_1",
                                        "media_type": "photo",
                                        "media": {"image": {"src": "https://scontent.fbcdn.net/poster1.jpg"}},
                                    }
                                ]
                            },
                        },
                        {
                            "id": "1045_124",
                            "message": "Carousel with unique PNG + exact duplicate of Poster 1",
                            "created_time": "2025-06-15T14:30:00+0000",
                            "permalink_url": "https://www.facebook.com/Jsomtech/posts/124",
                            "attachments": {
                                "data": [
                                    {
                                        "id": "album_124",
                                        "media_type": "album",
                                        "subattachments": {
                                            "data": [
                                                {
                                                    "id": "att_2",
                                                    "media_type": "photo",
                                                    "media": {"image": {"src": "https://scontent.fbcdn.net/poster2.png"}},
                                                },
                                                {
                                                    "id": "att_3_dup",
                                                    "media_type": "photo",
                                                    "media": {"image": {"src": "https://scontent.fbcdn.net/poster1_repost.jpg"}},
                                                },
                                            ]
                                        },
                                    }
                                ]
                            },
                        },
                        {
                            "id": "1045_125",
                            "message": "Pure text post should be ignored for image download",
                            "created_time": "2025-05-01T08:00:00+0000",
                            "permalink_url": "https://www.facebook.com/Jsomtech/posts/125",
                        },
                    ],
                    "paging": {},
                },
            )
        )

        # Simulate transient 503 failure on first attempt for poster1, then 200 on retry!
        mock.get("https://scontent.fbcdn.net/poster1.jpg").mock(
            side_effect=[
                httpx.Response(503, text="Temporary CDN outage"),
                httpx.Response(200, content=img_poster_1, headers={"Content-Type": "image/jpeg"}),
            ]
        )
        mock.get("https://scontent.fbcdn.net/poster2.png").mock(
            return_value=httpx.Response(200, content=img_poster_2, headers={"Content-Type": "image/png"})
        )
        mock.get("https://scontent.fbcdn.net/poster1_repost.jpg").mock(
            return_value=httpx.Response(200, content=img_duplicate, headers={"Content-Type": "image/jpeg"})
        )

        engine = DownloadEngine(
            session_factory=session_factory,
            storage=storage,
            credential_service=creds_service,
            meta_client_factory=lambda c: MetaGraphAPIClient(c.graph_api_version, max_retries=1),
        )
        job = await engine.start_job(fetch_high_res=False)
        assert engine._active_task is not None
        await engine._active_task

        with session_factory() as db:
            done_job = db.get(DownloadJob, job.id)
            assert done_job is not None
            assert done_job.status == "completed"
            assert done_job.total_posts_scanned == 3
            assert done_job.image_posts_found == 2
            assert done_job.text_only_posts_skipped == 1
            assert done_job.images_downloaded == 2
            assert done_job.duplicates_skipped == 1
            assert done_job.failed_downloads == 0

            images = db.query(DownloadedImage).order_by(DownloadedImage.id.asc()).all()
            assert len(images) == 2

            first_img = images[0]
            assert first_img.filename == "JSOMTECH_2026_12_30_POST123_IMAGE01.jpg"
            assert first_img.relative_path == "Posters/2026/12/JSOMTECH_2026_12_30_POST123_IMAGE01.jpg"
            assert (storage.archive_root / first_img.relative_path).exists()
            assert (storage.archive_root / first_img.original_copy_rel_path).exists()

            second_img = images[1]
            assert second_img.filename == "JSOMTECH_2025_06_15_POST124_IMAGE01.png"
            assert second_img.relative_path == "Posters/2025/06/JSOMTECH_2025_06_15_POST124_IMAGE01.png"
            assert second_img.image_format == "PNG"

            dups = db.query(DuplicateImage).all()
            assert len(dups) == 1
            assert dups[0].original_image_id == first_img.id
            assert dups[0].duplicate_type == "exact_image"

            # Verify Metadata & Duplicate Reports written on disk
            assert (storage.metadata_dir / "archive_metadata.csv").exists()
            assert (storage.metadata_dir / "archive_metadata.json").exists()
            assert (storage.duplicate_reports_dir / "duplicate_report.json").exists()


@pytest.mark.asyncio
async def test_interrupted_download_recovery_and_resume(isolated_env):
    """Simulate a crashed job mid-pagination and verify recovery + resume completes without restarting."""
    session_factory = isolated_env["session_factory"]
    storage: ArchiveStorageService = isolated_env["storage"]
    creds_service = isolated_env["credentials"]

    next_cursor_url = "https://graph.facebook.com/v22.0/1045/published_posts?after=PAGE_2_CURSOR"

    with session_factory() as db:
        creds_service.save_credentials(
            db,
            CredentialsUpdateRequest(
                meta_page_id="1045",
                meta_page_access_token="EAAPAGETOKEN_RESUME",
                meta_graph_api_version="v22.0",
            ),
        )
        page = db.query(FacebookPage).filter(FacebookPage.page_id == "1045").first()
        post1 = FacebookPost(
            page_db_id=page.id,
            fb_post_id="1045_201",
            stable_uid="post_uid_201",
            caption="Interrupted post 1",
            publication_year=2026,
            publication_month=11,
            has_images=True,
            is_text_only=False,
            image_count=1,
            download_status="downloading",
        )
        db.add(post1)
        db.flush()
        # Attachment stuck in 'downloading' when app crashed
        db.add(
            FacebookAttachment(
                post_db_id=post1.id,
                fb_attachment_id="att_201",
                stable_uid="att_uid_201",
                attachment_index=1,
                image_url="https://scontent.fbcdn.net/recovered1.png",
                download_status="downloading",
            )
        )
        crashed_job = DownloadJob(
            job_uid="JOB-CRASHED01",
            page_db_id=page.id,
            status="running",
            graph_api_version="v22.0",
            next_paging_url=next_cursor_url,
            pages_fetched=1,
            total_posts_scanned=1,
            image_posts_found=1,
            total_images_found=1,
            fetch_high_res=False,
        )
        db.add(crashed_job)
        db.commit()
        crashed_job_id = crashed_job.id

    engine = DownloadEngine(
        session_factory=session_factory,
        storage=storage,
        credential_service=creds_service,
    )

    # Startup recovery marks running -> interrupted & downloading -> pending
    recovered_count = engine.recover_interrupted_jobs()
    assert recovered_count == 1
    with session_factory() as db:
        job_after_rec = db.get(DownloadJob, crashed_job_id)
        assert job_after_rec.status == "interrupted"
        att_after_rec = db.query(FacebookAttachment).filter_by(fb_attachment_id="att_201").first()
        assert att_after_rec.download_status == "pending"

    img_1 = make_test_image_bytes((20, 40, 80), (900, 900), "PNG")
    img_2 = make_test_image_bytes((90, 120, 30), (1000, 1000), "JPEG")

    with respx.mock() as mock:
        # Must ONLY call the checkpointed next_cursor_url (never restarting page 1!)
        mock.get(next_cursor_url).mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "1045_202",
                            "message": "Page 2 post after resume",
                            "created_time": "2026-10-10T10:00:00+0000",
                            "permalink_url": "https://www.facebook.com/Jsomtech/posts/202",
                            "attachments": {
                                "data": [
                                    {
                                        "id": "att_202",
                                        "media_type": "photo",
                                        "media": {"image": {"src": "https://scontent.fbcdn.net/recovered2.jpg"}},
                                    }
                                ]
                            },
                        }
                    ],
                    "paging": {},
                },
            )
        )
        mock.get("https://scontent.fbcdn.net/recovered1.png").mock(
            return_value=httpx.Response(200, content=img_1)
        )
        mock.get("https://scontent.fbcdn.net/recovered2.jpg").mock(
            return_value=httpx.Response(200, content=img_2)
        )

        await engine.resume_job(crashed_job_id)
        assert engine._active_task is not None
        await engine._active_task

        with session_factory() as db:
            finished = db.get(DownloadJob, crashed_job_id)
            assert finished.status == "completed"
            assert finished.pages_fetched == 2
            assert finished.images_downloaded == 2
            imgs = db.query(DownloadedImage).all()
            assert len(imgs) == 2
