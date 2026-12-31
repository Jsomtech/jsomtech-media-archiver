"""End-to-end API workflow tests: retry failed, gallery filters/delete, duplicate cleanup, CSV endpoint."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
import pytest
import respx

from backend.app.schemas import CredentialsUpdateRequest
from backend.models.entities import (
    DownloadedImage,
    DownloadError,
    DownloadJob,
    DuplicateImage,
    FacebookAttachment,
    FacebookPage,
    FacebookPost,
)
from backend.services.download_engine import DownloadEngine
from backend.services.meta_api import MetaGraphAPIClient
from backend.tests.conftest import make_test_image_bytes


@pytest.mark.asyncio
async def test_retry_failed_downloads_workflow(isolated_env):
    """Failed attachment on first run is cleanly retried and archived without rescanning all posts."""
    session_factory = isolated_env["session_factory"]
    storage = isolated_env["storage"]
    creds_service = isolated_env["credentials"]

    with session_factory() as db:
        creds_service.save_credentials(
            db,
            CredentialsUpdateRequest(
                meta_page_id="2099",
                meta_page_access_token="EAAPAGE_RETRY_TOKEN",
                meta_graph_api_version="v22.0",
            ),
        )
        page = db.query(FacebookPage).filter(FacebookPage.page_id == "2099").first()
        post = FacebookPost(
            page_db_id=page.id,
            fb_post_id="2099_777",
            stable_uid="post_uid_777",
            caption="Poster that failed first time",
            created_time=datetime(2026, 7, 20, 12, 0, tzinfo=timezone.utc),
            publication_year=2026,
            publication_month=7,
            permalink_url="https://www.facebook.com/Jsomtech/posts/777",
            has_images=True,
            is_text_only=False,
            image_count=1,
            download_status="failed",
        )
        db.add(post)
        db.flush()
        att = FacebookAttachment(
            post_db_id=post.id,
            fb_attachment_id="att_777",
            stable_uid="att_uid_777",
            attachment_index=1,
            image_url="https://scontent.fbcdn.net/retry_ok.png",
            download_status="failed",
            retry_count=2,
            last_error="Temporary timeout",
        )
        db.add(att)
        db.flush()
        db.add(
            DownloadError(
                post_db_id=post.id,
                attachment_db_id=att.id,
                fb_post_id="2099_777",
                error_message="Temporary timeout",
                resolved=False,
            )
        )
        db.commit()

    valid_png = make_test_image_bytes((151, 248, 39), (1080, 1080), "PNG")
    with respx.mock() as mock:
        mock.get("https://scontent.fbcdn.net/retry_ok.png").mock(
            return_value=httpx.Response(200, content=valid_png)
        )
        engine = DownloadEngine(
            session_factory=session_factory,
            storage=storage,
            credential_service=creds_service,
            meta_client_factory=lambda c: MetaGraphAPIClient(c.graph_api_version, max_retries=0),
        )
        retry_job = await engine.retry_failed_downloads()
        assert engine._active_task is not None
        await engine._active_task

        with session_factory() as db:
            done = db.get(DownloadJob, retry_job.id)
            assert done.status == "completed"
            assert done.images_downloaded == 1
            err = db.query(DownloadError).filter_by(fb_post_id="2099_777").first()
            assert err.resolved is True
            post_after = db.query(FacebookPost).filter_by(fb_post_id="2099_777").first()
            assert post_after.download_status == "downloaded"


def test_gallery_filters_confirmation_delete_and_duplicates_cleanup(api_client, isolated_env):
    """Test gallery search/filter/sort, confirmation-gated bulk delete, duplicate cleanup, and CSV endpoint."""
    session_factory = isolated_env["session_factory"]
    storage = isolated_env["storage"]

    # Seed 2 real archived images on disk + DB
    b_land = make_test_image_bytes((0, 34, 68), (1600, 900), "JPEG")
    info_land = storage.validate_image_bytes(b_land)
    dt_land = datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc)
    p_land = storage.save_image(b_land, info_land, dt_land, "1045_501", 1)

    b_port = make_test_image_bytes((26, 40, 83), (900, 1400), "PNG")
    info_port = storage.validate_image_bytes(b_port)
    dt_port = datetime(2024, 3, 18, 9, 0, tzinfo=timezone.utc)
    p_port = storage.save_image(b_port, info_port, dt_port, "1045_502", 1)

    with session_factory() as db:
        img1 = DownloadedImage(
            filename=p_land.filename,
            relative_path=p_land.relative_path,
            original_copy_rel_path=p_land.original_copy_rel_path,
            fb_post_id="1045_501",
            caption="JSOMTECH Cloud Platform Banner",
            publication_date=dt_land,
            publication_year=2026,
            publication_month=11,
            facebook_post_url="https://www.facebook.com/Jsomtech/posts/501",
            width=info_land.width,
            height=info_land.height,
            image_format=info_land.image_format,
            mime_type=info_land.mime_type,
            file_size=info_land.file_size,
            sha256_hash=info_land.sha256_hash,
        )
        img2 = DownloadedImage(
            filename=p_port.filename,
            relative_path=p_port.relative_path,
            original_copy_rel_path=p_port.original_copy_rel_path,
            fb_post_id="1045_502",
            caption="E-Madaaris Mobile Poster",
            publication_date=dt_port,
            publication_year=2024,
            publication_month=3,
            facebook_post_url="https://www.facebook.com/Jsomtech/posts/502",
            width=info_port.width,
            height=info_port.height,
            image_format=info_port.image_format,
            mime_type=info_port.mime_type,
            file_size=info_port.file_size,
            sha256_hash=info_port.sha256_hash,
        )
        db.add_all([img1, img2])
        db.flush()
        dup = DuplicateImage(
            sha256_hash=img1.sha256_hash,
            original_image_id=img1.id,
            duplicate_fb_post_id="1045_599",
            duplicate_type="exact_image",
        )
        db.add(dup)
        db.commit()
        img1_id, img2_id, dup_id = img1.id, img2.id, dup.id

    # Filter by orientation=landscape & year=2026
    r_land = api_client.get("/api/gallery?orientation=landscape&year=2026")
    assert r_land.status_code == 200
    assert r_land.json()["total"] == 1
    assert r_land.json()["items"][0]["id"] == img1_id

    # Sort oldest first
    r_old = api_client.get("/api/gallery?sort=oldest")
    assert r_old.status_code == 200
    assert r_old.json()["items"][0]["id"] == img2_id

    # Standalone CSV endpoint
    r_csv = api_client.get("/api/exports/metadata/csv")
    assert r_csv.status_code == 200
    assert "filename,post_id,caption,publication_date,facebook_url,image_width,image_height,file_size,sha256" in r_csv.text
    assert p_land.filename in r_csv.text

    # Duplicate manual cleanup rejects without confirm=true
    r_dup_reject = api_client.post(
        "/api/duplicates/cleanup",
        json={"duplicate_ids": [dup_id], "action": "mark_reviewed", "confirm": False},
    )
    assert r_dup_reject.status_code == 400

    # Duplicate manual cleanup succeeds with confirm=true and leaves original image intact
    r_dup_ok = api_client.post(
        "/api/duplicates/cleanup",
        json={"duplicate_ids": [dup_id], "action": "mark_reviewed", "confirm": True},
    )
    assert r_dup_ok.status_code == 200
    assert (storage.archive_root / p_land.relative_path).exists()

    # Bulk delete requires confirm=true
    r_del_reject = api_client.post(
        "/api/gallery/bulk-delete",
        json={"image_ids": [img2_id], "delete_files_from_disk": True, "confirm": False},
    )
    assert r_del_reject.status_code == 400

    # Confirmed bulk delete removes img2 safely
    r_del_ok = api_client.post(
        "/api/gallery/bulk-delete",
        json={"image_ids": [img2_id], "delete_files_from_disk": True, "confirm": True},
    )
    assert r_del_ok.status_code == 200
    assert r_del_ok.json()["deleted_count"] == 1
    assert not (storage.archive_root / p_port.relative_path).exists()
