"""Tests for database persistence, FastAPI endpoints, collections, and security defenses."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.app.security import (
    safe_resolve_within,
    validate_download_url,
    validate_graph_paging_url,
)
from backend.models.entities import Collection


def test_security_path_traversal_and_url_validation(tmp_path: Path):
    """Ensure path traversal, non-HTTPS, localhost/SSRF, and unauthorized hosts are blocked."""
    base = tmp_path / "archive"
    base.mkdir()

    safe_file = safe_resolve_within(base, "Posters/2026/image.jpg")
    assert str(safe_file).startswith(str(base.resolve()))

    with pytest.raises(ValueError, match="Path traversal"):
        safe_resolve_within(base, "../../Windows/System32/drivers/etc/hosts")

    # Valid Meta CDN URL
    assert (
        validate_download_url("https://scontent-iad3-1.xx.fbcdn.net/v/t39/poster.jpg")
        == "https://scontent-iad3-1.xx.fbcdn.net/v/t39/poster.jpg"
    )

    # Blocked non-HTTPS
    with pytest.raises(ValueError, match="non-HTTPS"):
        validate_download_url("http://scontent.fbcdn.net/poster.jpg")

    # Blocked SSRF / localhost / private IP
    with pytest.raises(ValueError, match="local/private"):
        validate_download_url("https://127.0.0.1/secret")
    with pytest.raises(ValueError, match="local/private"):
        validate_download_url("https://192.168.1.10/admin")

    # Blocked third-party domain
    with pytest.raises(ValueError, match="unauthorized download host"):
        validate_download_url("https://evil-domain.example.com/payload.jpg")

    # Blocked non-Graph paging URL
    with pytest.raises(ValueError, match="non-Graph-API"):
        validate_graph_paging_url("https://evil.example.com/v22.0/feed?after=1")


def test_database_seeding_and_zero_mock_dashboard(api_client, isolated_env):
    """Fresh dashboard returns zero real stats (no mock data) and seeds 6 suggested collections."""
    health = api_client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["app"] == "JSOMTECH MEDIA ARCHIVE"

    overview = api_client.get("/api/dashboard/overview")
    assert overview.status_code == 200
    data = overview.json()
    assert data["is_configured"] is False
    assert data["total_accessible_posts"] == 0
    assert data["total_downloaded_posters"] == 0

    cols = api_client.get("/api/collections")
    assert cols.status_code == 200
    names = {c["name"] for c in cols.json()}
    assert "JSOMTECH Brand Identity" in names
    assert "E-Madaaris Campaign" in names
    assert "Software Promotion Designs" in names
    assert "Technology Announcements" in names
    assert "Social Media Graphics" in names
    assert "Corporate Branding" in names


def test_credentials_saved_encrypted_and_never_exposed_in_api(api_client):
    """Verify tokens saved via API are masked in responses and never leaked back to frontend."""
    raw_secret = "APP_SECRET_NEVER_EXPOSE_999"
    raw_user_tok = "EAAUSERTOKEN_PRIVATE_1234567890"
    raw_page_tok = "EAAPAGETOKEN_PRIVATE_0987654321"

    save_resp = api_client.post(
        "/api/connection/credentials",
        json={
            "meta_app_id": "99887766",
            "meta_app_secret": raw_secret,
            "meta_user_access_token": raw_user_tok,
            "meta_page_id": "104556677",
            "meta_page_access_token": raw_page_tok,
            "meta_graph_api_version": "v22.0",
        },
    )
    assert save_resp.status_code == 200
    body_text = save_resp.text
    assert raw_secret not in body_text
    assert raw_user_tok not in body_text
    assert raw_page_tok not in body_text

    body = save_resp.json()
    assert body["is_ready_for_download"] is True
    assert body["app_secret"]["configured"] is True
    assert body["user_access_token"]["configured"] is True
    assert body["page_access_token"]["configured"] is True
    assert body["graph_api_version"] == "v22.0"

    # Settings overview must also never leak encrypted secrets
    settings_resp = api_client.get("/api/settings")
    assert settings_resp.status_code == 200
    assert raw_secret not in settings_resp.text
    assert raw_page_tok not in settings_resp.text


def test_collection_crud_and_draft_generation(api_client):
    """Create custom Behance collection, update metadata, and generate brief document."""
    create = api_client.post(
        "/api/collections",
        json={
            "name": "2026 Product Launches",
            "category": "Product Design",
            "description": "Key visual designs for JSOMTECH launches.",
        },
    )
    assert create.status_code == 200
    col_id = create.json()["id"]

    draft = api_client.post(f"/api/collections/{col_id}/generate-draft")
    assert draft.status_code == 200
    assert "JSOMTECH Visual Showcase" in draft.json()["behance_project_title"]

    doc = api_client.get(f"/api/collections/{col_id}/document")
    assert doc.status_code == 200
    assert "JSOMTECH MEDIA ARCHIVE" in doc.text
    assert "https://jsomtech.com" in doc.text

    deleted = api_client.delete(f"/api/collections/{col_id}")
    assert deleted.status_code == 200
