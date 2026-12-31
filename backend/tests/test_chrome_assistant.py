"""Tests for the Windows Chrome Behance Upload Assistant, image optimizer, and security guardrails."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone

import pytest
from PIL import Image

from backend.models.entities import DownloadedImage
from backend.services.chrome_assistant import validate_permitted_behance_url
from backend.tests.conftest import make_test_image_bytes


def _seed_posters_for_chrome(db, storage):
    raw1 = make_test_image_bytes((0, 34, 68), (1200, 1500), "PNG")
    info1 = storage.validate_image_bytes(raw1)
    dt1 = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
    p1 = storage.save_image(raw1, info1, dt1, "1045_901", 1)

    raw2 = make_test_image_bytes((151, 248, 39), (1600, 900), "JPEG")
    info2 = storage.validate_image_bytes(raw2)
    dt2 = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    p2 = storage.save_image(raw2, info2, dt2, "1045_902", 1)

    rows = [
        DownloadedImage(
            filename=p1.filename,
            relative_path=p1.relative_path,
            original_copy_rel_path=p1.original_copy_rel_path,
            fb_post_id="1045_901",
            caption="JSOMTECH Digital Solutions Campaign Poster",
            publication_date=dt1,
            publication_year=2026,
            publication_month=12,
            facebook_post_url="https://www.facebook.com/Jsomtech/posts/901",
            width=info1.width,
            height=info1.height,
            image_format=info1.image_format,
            mime_type=info1.mime_type,
            file_size=info1.file_size,
            sha256_hash=info1.sha256_hash,
        ),
        DownloadedImage(
            filename=p2.filename,
            relative_path=p2.relative_path,
            original_copy_rel_path=p2.original_copy_rel_path,
            fb_post_id="1045_902",
            caption="JSOMTECH Billboard Advertising Visual",
            publication_date=dt2,
            publication_year=2026,
            publication_month=12,
            facebook_post_url="https://www.facebook.com/Jsomtech/posts/902",
            width=info2.width,
            height=info2.height,
            image_format=info2.image_format,
            mime_type=info2.mime_type,
            file_size=info2.file_size,
            sha256_hash=info2.sha256_hash,
        ),
    ]
    db.add_all(rows)
    db.commit()
    for r in rows:
        db.refresh(r)
    return rows


def test_chrome_url_security_whitelist():
    """Chrome assistant strictly opens only official https://www.behance.net URLs."""
    assert (
        validate_permitted_behance_url("https://www.behance.net/portfolio/editor")
        == "https://www.behance.net/portfolio/editor"
    )
    with pytest.raises(ValueError, match="HTTPS"):
        validate_permitted_behance_url("http://www.behance.net/portfolio/editor")
    with pytest.raises(ValueError, match="Blocked non-Behance"):
        validate_permitted_behance_url("https://evil.example.com/phish")


def test_chrome_10_step_upload_assistant_end_to_end(api_client, isolated_env):
    """Verify full 10-step Chrome Upload Assistant workflow, optimization, validation, and status transitions."""
    session_factory = isolated_env["session_factory"]
    storage = isolated_env["storage"]
    with session_factory() as db:
        posters = _seed_posters_for_chrome(db, storage)
        ids = [p.id for p in posters]

    # Chrome detection endpoint
    ch_st = api_client.get("/api/behance/chrome/status")
    assert ch_st.status_code == 200
    assert ch_st.json()["target_url"] == "https://www.behance.net/portfolio/editor"
    assert ch_st.json()["uses_default_profile"] is True

    # Step 1: Build project from posters
    proj = api_client.post(
        "/api/behance/projects/ai-build",
        json={"image_ids": ids, "cover_template": "landscape_cover"},
    ).json()
    pid = proj["id"]
    assert len(proj["creative_fields"]) >= 2

    # Step 5: Prepare, optimize, validate exported images + ZIP, and create Ready_To_Upload folder
    prep = api_client.post(
        f"/api/behance/projects/{pid}/prepare-upload",
        json={"explicit_approval": True},
    )
    assert prep.status_code == 200
    pdata = prep.json()
    assert pdata["project"]["status"] == "ready_for_behance_upload"
    assert pdata["zip_integrity_ok"] is True
    assert pdata["validated_images_count"] >= 5
    assert pdata["posters_count"] == 2

    # Verify ZIP contains 1-File Seamless Case Study + optimized sRGB posters + creative fields + README
    zresp = api_client.get(pdata["export_download_url"])
    assert zresp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zresp.content)) as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        assert "01_COMPLETE_CASE_STUDY_1400w.jpg" in names
        assert any(n.startswith("02_OPTIMIZED_POSTERS/") for n in names)
        assert "03_PROJECT_COPY/CREATIVE_FIELDS.txt" in names
        assert "README_BEHANCE_UPLOAD.md" in names
        # Confirm 1-file seamless case study is valid 1400px-wide JPEG
        with Image.open(io.BytesIO(zf.read("01_COMPLETE_CASE_STUDY_1400w.jpg"))) as cs_im:
            assert cs_im.format == "JPEG"
            assert cs_im.width == 1400
            assert cs_im.height > 1400

    # Verify /case-study/image & /companion-payload endpoints for Chrome Extension
    cs_resp = api_client.get(f"/api/behance/projects/{pid}/case-study/image")
    assert cs_resp.status_code == 200
    with Image.open(io.BytesIO(cs_resp.content)) as cs_img:
        assert cs_img.width == 1400

    comp = api_client.get(f"/api/behance/projects/{pid}/companion-payload")
    assert comp.status_code == 200
    cdata = comp.json()
    assert cdata["project_id"] == pid
    assert cdata["case_study"]["url"].endswith(f"/api/behance/projects/{pid}/case-study/image")
    assert cdata["cover"]["url"].endswith(f"/api/behance/projects/{pid}/cover/image?size=retina")
    assert len(cdata["plates"]) >= 2

    # Verify extension folder opener & Manifest V3 security hygiene
    ext_open = api_client.post("/api/behance/chrome/open-extension-folder")
    assert ext_open.status_code == 200
    assert ext_open.json()["opened"] is True

    # Open Export Folder (dry_run in tests verifies path traversal protection & existence)
    exp_dir = api_client.post(f"/api/behance/projects/{pid}/open-export-folder")
    assert exp_dir.status_code == 200
    assert exp_dir.json()["opened"] is True

    # Step 6: Open Behance Editor in default Chrome profile -> appends #jsomtech_project={pid} & sets upload_in_progress
    open_ch = api_client.post(
        f"/api/behance/projects/{pid}/open-chrome",
        json={"target_url": "https://www.behance.net/portfolio/editor"},
    )
    assert open_ch.status_code == 200
    assert open_ch.json()["launched"] is True
    assert open_ch.json()["uses_default_profile"] is True
    assert open_ch.json()["url"] == f"https://www.behance.net/portfolio/editor#jsomtech_project={pid}"
    assert open_ch.json()["project"]["status"] == "upload_in_progress"

    # Reject non-behance URL on open-chrome
    bad_ch = api_client.post(
        f"/api/behance/projects/{pid}/open-chrome",
        json={"target_url": "https://malicious.example.com/steal"},
    )
    assert bad_ch.status_code == 400

    # Step 10: Save published Behance URL -> status becomes published
    pub = api_client.post(
        f"/api/behance/projects/{pid}/status",
        json={
            "target_status": "published",
            "explicit_approval": True,
            "behance_project_url": "https://www.behance.net/gallery/220000111/JSOMTECH-Campaign",
        },
    )
    assert pub.status_code == 200
    assert pub.json()["status"] == "published"
    assert pub.json()["behance_project_url"] == "https://www.behance.net/gallery/220000111/JSOMTECH-Campaign"
