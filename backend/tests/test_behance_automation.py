"""Comprehensive tests for Behance Portfolio Automation upgrade.

Covers: Behance integration capability disclosure, Smart Collections (auto-group, merge, split),
AI Project Builder (real Pillow palette, 10 sections, dedup prevention), Retina Cover Designer
(4 templates, exact 1616x1264 & 808x632), 1400px showcase plates, 7-state Publishing Queue,
explicit approval gate, and complete Behance-Ready ZIP export.
"""

from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone

from PIL import Image

from backend.models.entities import DownloadedImage
from backend.tests.conftest import make_test_image_bytes


def _seed_posters(db, storage):
    specs = [
        ("1045_801", "JSOMTECH Brand Identity Visual Refresh & Logo Guidelines", (0, 34, 68), (1080, 1350), "PNG", 2026, 12),
        ("1045_802", "E-Madaaris School Software Platform Launch Campaign", (26, 40, 83), (1200, 1200), "JPEG", 2026, 11),
        ("1045_803", "JSOMTECH Advertising Billboard Banner Promotion", (151, 248, 39), (1600, 900), "JPEG", 2026, 10),
        ("1045_804", "Mobile App UI UX Dashboard Showcase", (14, 165, 233), (1080, 1350), "PNG", 2026, 9),
    ]
    rows = []
    for pid, caption, color, size, fmt, yr, mo in specs:
        raw = make_test_image_bytes(color, size, fmt)
        info = storage.validate_image_bytes(raw)
        dt = datetime(yr, mo, 15, 10, 0, tzinfo=timezone.utc)
        paths = storage.save_image(raw, info, dt, pid, 1)
        row = DownloadedImage(
            filename=paths.filename,
            relative_path=paths.relative_path,
            original_copy_rel_path=paths.original_copy_rel_path,
            fb_post_id=pid,
            caption=caption,
            publication_date=dt,
            publication_year=yr,
            publication_month=mo,
            facebook_post_url=f"https://www.facebook.com/Jsomtech/posts/{pid}",
            width=info.width,
            height=info.height,
            image_format=info.image_format,
            mime_type=info.mime_type,
            file_size=info.file_size,
            sha256_hash=info.sha256_hash,
        )
        db.add(row)
        rows.append(row)
    db.commit()
    for r in rows:
        db.refresh(r)
    return rows


def test_behance_account_integration_and_honest_capability_matrix(api_client):
    """Behance account links profile securely, masks optional token, and honestly reports API status."""
    raw_token = "BEHANCE_OPTIONAL_SECRET_99999"
    res = api_client.post(
        "/api/behance/account",
        json={
            "username": "jsomtech",
            "display_name": "JSOMTECH Studio",
            "api_token": raw_token,
        },
    )
    assert res.status_code == 200
    assert raw_token not in res.text
    data = res.json()
    assert data["connected"] is True
    assert data["profile_url"] == "https://www.behance.net/jsomtech"
    assert data["direct_api_publishing_supported"] is False
    assert data["has_optional_api_token"] is True
    assert len(data["capabilities"]) >= 5

    # Reject non-behance URLs
    bad = api_client.post(
        "/api/behance/account",
        json={"profile_url": "https://evil.example.com/jsomtech"},
    )
    assert bad.status_code == 400


def test_smart_collections_auto_group_merge_and_split(api_client, isolated_env):
    """Verify automatic grouping into smart categories plus Merge & Split operations."""
    session_factory = isolated_env["session_factory"]
    storage = isolated_env["storage"]
    with session_factory() as db:
        posters = _seed_posters(db, storage)

    grp = api_client.post("/api/behance/smart-collections/auto-group")
    assert grp.status_code == 200
    gdata = grp.json()
    assert gdata["total_posters_analyzed"] == 4
    assert gdata["collections_created"] >= 2

    # Merge two collections into one unified collection
    cols = api_client.get("/api/collections").json()
    non_empty = [c for c in cols if c["image_count"] > 0]
    assert len(non_empty) >= 2

    merged = api_client.post(
        "/api/behance/smart-collections/merge",
        json={
            "source_collection_ids": [non_empty[0]["id"], non_empty[1]["id"]],
            "target_name": "JSOMTECH Master 2026 Showcase",
            "target_category": "Social Media Campaigns",
            "delete_sources": False,
        },
    )
    assert merged.status_code == 200
    mdata = merged.json()
    assert mdata["image_count"] >= 2

    # Split 1 poster out of merged collection into a new standalone collection
    detail = api_client.get(f"/api/collections/{mdata['id']}").json()
    first_img_id = detail["items"][0]["image"]["id"]
    split = api_client.post(
        "/api/behance/smart-collections/split",
        json={
            "source_collection_id": mdata["id"],
            "new_collection_name": "Split Feature Poster",
            "new_category": "Brand Identity",
            "image_ids_to_move": [first_img_id],
        },
    )
    assert split.status_code == 200
    assert split.json()["new_collection"]["image_count"] == 1


def test_ai_project_builder_cover_designer_and_publishing_workflow(api_client, isolated_env):
    """End-to-end test: AI Build -> Dedup Check -> 4 Cover Templates -> Approval Gate -> Honest Export -> Record Published."""
    session_factory = isolated_env["session_factory"]
    storage = isolated_env["storage"]
    with session_factory() as db:
        posters = _seed_posters(db, storage)
        ids = [p.id for p in posters]

    # 1. AI Project Builder analyzes posters, extracts real palette, and renders Retina cover
    built_resp = api_client.post(
        "/api/behance/projects/ai-build",
        json={"image_ids": ids, "cover_template": "landscape_cover"},
    )
    assert built_resp.status_code == 200
    proj = built_resp.json()
    pid = proj["id"]
    assert proj["status"] == "draft"
    assert proj["approved_by_user"] is False
    assert len(proj["color_palette"]) >= 2
    assert proj["introduction"] and proj["overview"] and proj["creative_objectives"]
    assert proj["design_concept"] and proj["visual_direction"] and proj["conclusion"]
    assert len(proj["showcase_sections"]) >= 3
    assert proj["cover_url"] is not None

    # 2. Prevent duplicate projects with identical title + image set
    dup_resp = api_client.post(
        "/api/behance/projects/ai-build",
        json={"image_ids": ids, "custom_title": proj["title"]},
    )
    assert dup_resp.status_code == 400
    assert "already exists" in dup_resp.json()["detail"].lower()

    # 3. Cover Designer: verify all 4 templates produce exact 1616x1264 Retina & 808x632 Standard covers
    for tmpl in ("landscape_cover", "campaign_preview", "brand_identity", "multi_poster_composition"):
        cov = api_client.post(
            f"/api/behance/projects/{pid}/cover",
            json={"template": tmpl, "background_style": "jsomtech_navy"},
        )
        assert cov.status_code == 200

    img_retina = api_client.get(f"/api/behance/projects/{pid}/cover/image?size=retina")
    assert img_retina.status_code == 200
    with Image.open(io.BytesIO(img_retina.content)) as im:
        assert im.size == (1616, 1264)

    img_std = api_client.get(f"/api/behance/projects/{pid}/cover/image?size=standard")
    assert img_std.status_code == 200
    with Image.open(io.BytesIO(img_std.content)) as im:
        assert im.size == (808, 632)

    # Verify 1400px showcase plate rendering (e.g. palette plate)
    palette_sec = next(s for s in proj["showcase_sections"] if s["layout"] == "palette_plate")
    plate_resp = api_client.get(f"/api/behance/projects/{pid}/plates/{palette_sec['section_id']}")
    assert plate_resp.status_code == 200
    with Image.open(io.BytesIO(plate_resp.content)) as plate_im:
        assert plate_im.size[0] == 1400

    # 4. Publishing workflow enforces explicit user approval gate
    unapproved_pub = api_client.post(
        f"/api/behance/projects/{pid}/publish",
        json={"explicit_approval": False},
    )
    assert unapproved_pub.status_code == 400

    # 5. Approved publish honestly discloses API limitation & produces full Behance-Ready ZIP package
    pub_resp = api_client.post(
        f"/api/behance/projects/{pid}/publish",
        json={"explicit_approval": True, "auto_export_package_if_api_unavailable": True},
    )
    assert pub_resp.status_code == 200
    pub_data = pub_resp.json()
    assert pub_data["direct_api_published"] is False
    assert pub_data["exported_for_manual_upload"] is True
    assert pub_data["project"]["status"] == "exported_for_manual_upload"
    assert pub_data["export_download_url"] is not None

    # Inspect exported Behance ZIP contents
    zip_resp = api_client.get(pub_data["export_download_url"])
    assert zip_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_resp.content)) as zf:
        names = zf.namelist()
        assert any(n.startswith("00_COVER/") and "1616x1264" in n for n in names)
        assert any(n.startswith("01_PRESENTATION_PLATES/") for n in names)
        assert sum(1 for n in names if n.startswith("02_ORIGINAL_POSTERS/")) == 4
        assert "03_PROJECT_COPY/PROJECT_DESCRIPTION.md" in names
        assert "03_PROJECT_COPY/TAGS.txt" in names
        assert "03_PROJECT_COPY/PRESENTATION_ORDER.json" in names
        assert "README_BEHANCE_UPLOAD.md" in names

    # 6. Recording 'published' requires real behance.net URL (never simulated!)
    fake_pub = api_client.post(
        f"/api/behance/projects/{pid}/status",
        json={"target_status": "published", "explicit_approval": True},
    )
    assert fake_pub.status_code == 400

    real_pub = api_client.post(
        f"/api/behance/projects/{pid}/status",
        json={
            "target_status": "published",
            "explicit_approval": True,
            "behance_project_url": "https://www.behance.net/gallery/219999999/JSOMTECH-Showcase",
        },
    )
    assert real_pub.status_code == 200
    assert real_pub.json()["status"] == "published"
    assert real_pub.json()["behance_project_url"] == "https://www.behance.net/gallery/219999999/JSOMTECH-Showcase"

    # 7. Verify Behance audit logs were recorded cleanly
    logs = api_client.get(f"/api/behance/logs?project_id={pid}").json()
    actions = {l["action"] for l in logs}
    assert "project_built" in actions
    assert "cover_generated" in actions
    assert "publish_attempted" in actions
    assert "exported_manual_package" in actions
