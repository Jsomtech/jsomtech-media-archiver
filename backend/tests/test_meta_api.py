"""Tests for Meta Graph API integration: connection, tokens, page info, pagination, extraction."""

from __future__ import annotations

import httpx
import pytest
import respx

from backend.services.credentials import ResolvedMetaCredentials
from backend.services.meta_api import (
    MetaAPIError,
    MetaGraphAPIClient,
    extract_post_from_payload,
)


@pytest.mark.asyncio
async def test_meta_api_connection_and_token_validation():
    """Verify User Token, Page Token, /debug_token scopes, and Page profile retrieval."""
    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://graph.facebook.com/v22.0/me").mock(
            return_value=httpx.Response(200, json={"id": "user_999", "name": "Maqsud Admin"})
        )
        mock.get("https://graph.facebook.com/v22.0/1045566778899").mock(
            return_value=httpx.Response(
                200,
                json={
                    "id": "1045566778899",
                    "name": "JSOMTECH",
                    "username": "Jsomtech",
                    "category": "Information Technology Company",
                    "about": "Digital Solutions & Technology Innovation",
                    "link": "https://www.facebook.com/Jsomtech",
                    "fan_count": 4800,
                    "followers_count": 5120,
                    "picture": {"data": {"url": "https://scontent.fbcdn.net/jsomtech_logo.png"}},
                },
            )
        )
        mock.get("https://graph.facebook.com/v22.0/debug_token").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "data": {
                            "type": "USER",
                            "is_valid": True,
                            "expires_at": 1893456000,
                            "scopes": ["pages_show_list", "pages_read_engagement"],
                        }
                    },
                ),
                httpx.Response(
                    200,
                    json={
                        "data": {
                            "type": "PAGE",
                            "is_valid": True,
                            "expires_at": 0,
                            "scopes": ["pages_show_list", "pages_read_engagement"],
                        }
                    },
                ),
            ]
        )

        creds = ResolvedMetaCredentials(
            app_id="1234567890",
            app_secret="super_secret_app_key",
            user_access_token="EAAUSERTOKENMOCK1234567890",
            page_id="1045566778899",
            page_access_token="EAAPAGETOKENMOCK9876543210",
            graph_api_version="v22.0",
            sources={},
        )
        client = MetaGraphAPIClient("v22.0", app_secret=creds.app_secret)
        result = await client.test_connection(creds)

        assert result.connected is True
        assert result.graph_api_version == "v22.0"
        assert result.app_credentials_configured is True
        assert result.user_token.valid is True
        assert result.user_token.token_type == "USER"
        assert result.user_token.owner_name == "Maqsud Admin"
        assert result.page_token.valid is True
        assert result.page_token.token_type == "PAGE"
        assert result.page_token.is_never_expiring is True
        assert result.page_profile is not None
        assert result.page_profile.name == "JSOMTECH"
        assert result.page_profile.followers_count == 5120


@pytest.mark.asyncio
async def test_invalid_page_token_error_handling_and_redaction():
    """Invalid Meta token must report clean error without leaking raw access_token."""
    secret_token = "EAASECRETTOKEN1234567890ABCDEFGHIJ"
    with respx.mock() as mock:
        mock.get("https://graph.facebook.com/v22.0/1045566778899").mock(
            return_value=httpx.Response(
                400,
                json={
                    "error": {
                        "message": f"Invalid OAuth access token for access_token={secret_token}",
                        "type": "OAuthException",
                        "code": 190,
                    }
                },
            )
        )

        client = MetaGraphAPIClient("v22.0", max_retries=0)
        page_res, profile = await client.validate_page_and_fetch_profile(
            "1045566778899", secret_token
        )
        assert page_res.valid is False
        assert profile is None
        assert secret_token not in page_res.message
        assert "[REDACTED]" in page_res.message


@pytest.mark.asyncio
async def test_discover_managed_pages_and_pagination():
    """Verify /me/accounts page retrieval and paging.next pagination across multiple pages."""
    next_url = "https://graph.facebook.com/v22.0/1045566778899/published_posts?after=CURSOR_2"
    with respx.mock() as mock:
        mock.get("https://graph.facebook.com/v22.0/me/accounts").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "1045566778899",
                            "name": "JSOMTECH",
                            "category": "Tech Company",
                            "access_token": "EAAPAGETOKEN_DISCOVERED",
                            "link": "https://www.facebook.com/Jsomtech",
                            "fan_count": 5000,
                        }
                    ]
                },
            )
        )
        mock.get("https://graph.facebook.com/v22.0/1045566778899/published_posts").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "data": [
                            {
                                "id": "1045566778899_101",
                                "message": "Page 1 Poster",
                                "created_time": "2026-11-15T10:00:00+0000",
                                "permalink_url": "https://www.facebook.com/Jsomtech/posts/101",
                                "attachments": {
                                    "data": [
                                        {
                                            "id": "att_101",
                                            "media_type": "photo",
                                            "media": {
                                                "image": {
                                                    "src": "https://scontent.fbcdn.net/p1.jpg",
                                                    "width": 1080,
                                                    "height": 1080,
                                                }
                                            },
                                        }
                                    ]
                                },
                            }
                        ],
                        "paging": {"next": next_url},
                    },
                ),
                httpx.Response(
                    200,
                    json={
                        "data": [
                            {
                                "id": "1045566778899_102",
                                "message": "Text only announcement",
                                "created_time": "2026-10-01T08:00:00+0000",
                                "permalink_url": "https://www.facebook.com/Jsomtech/posts/102",
                            }
                        ],
                        "paging": {},
                    },
                ),
            ]
        )

        client = MetaGraphAPIClient("v22.0")
        pages = await client.discover_managed_pages("EAAUSER")
        assert len(pages) == 1
        assert pages[0]["page_id"] == "1045566778899"

        posts_p1, cursor_p2, _ = await client.fetch_posts_page("1045566778899", "EAAPAGE")
        assert len(posts_p1) == 1
        assert posts_p1[0].has_images is True
        assert cursor_p2 == next_url

        posts_p2, cursor_end, _ = await client.fetch_posts_page(
            "1045566778899", "EAAPAGE", next_url=cursor_p2
        )
        assert len(posts_p2) == 1
        assert posts_p2[0].is_text_only is True
        assert cursor_end is None


def test_post_and_carousel_image_extraction():
    """Verify single photo, multi-image carousel subattachments, text-only, and video filtering."""
    carousel_payload = {
        "id": "1045_555",
        "message": "E-Madaaris 3-Slide Campaign",
        "created_time": "2026-12-30T12:00:00+0000",
        "permalink_url": "https://www.facebook.com/Jsomtech/posts/555",
        "attachments": {
            "data": [
                {
                    "id": "album_555",
                    "media_type": "album",
                    "subattachments": {
                        "data": [
                            {
                                "id": "sub_1",
                                "media_type": "photo",
                                "target": {"id": "photo_1001"},
                                "media": {"image": {"src": "https://scontent.fbcdn.net/s1.jpg", "width": 1080, "height": 1350}},
                            },
                            {
                                "id": "sub_2",
                                "media_type": "photo",
                                "target": {"id": "photo_1002"},
                                "media": {"image": {"src": "https://scontent.fbcdn.net/s2.jpg", "width": 1080, "height": 1350}},
                            },
                            # Duplicate URL inside same carousel must be deduplicated
                            {
                                "id": "sub_dup",
                                "media_type": "photo",
                                "media": {"image": {"src": "https://scontent.fbcdn.net/s2.jpg"}},
                            },
                            # Video item inside album must be ignored
                            {
                                "id": "sub_vid",
                                "media_type": "video",
                                "media": {"image": {"src": "https://scontent.fbcdn.net/vid_thumb.jpg"}},
                            },
                        ]
                    },
                }
            ]
        },
    }

    extracted = extract_post_from_payload("1045", carousel_payload)
    assert extracted.has_images is True
    assert extracted.is_text_only is False
    assert extracted.publication_year == 2026
    assert extracted.publication_month == 12
    assert len(extracted.attachments) == 2
    assert extracted.attachments[0].source_type == "carousel_item"
    assert extracted.attachments[0].target_id == "photo_1001"
    assert extracted.attachments[1].attachment_index == 2

    # Text-only post
    text_only = extract_post_from_payload(
        "1045",
        {"id": "1045_556", "message": "Just a status update", "created_time": "2026-08-10T09:00:00+0000"},
    )
    assert text_only.has_images is False
    assert text_only.is_text_only is True
    assert len(text_only.attachments) == 0


@pytest.mark.asyncio
async def test_resolve_highest_resolution_photo():
    """Verify /{photo_id}?fields=images picks the highest pixel resolution variant."""
    with respx.mock() as mock:
        mock.get("https://graph.facebook.com/v22.0/photo_1001").mock(
            return_value=httpx.Response(
                200,
                json={
                    "images": [
                        {"width": 720, "height": 720, "source": "https://scontent.fbcdn.net/small.jpg"},
                        {"width": 2048, "height": 2048, "source": "https://scontent.fbcdn.net/orig_2048.jpg"},
                        {"width": 1080, "height": 1080, "source": "https://scontent.fbcdn.net/med.jpg"},
                    ]
                },
            )
        )
        client = MetaGraphAPIClient("v22.0")
        best = await client.resolve_highest_resolution_url(
            "photo_1001", "EAAPAGE", "https://scontent.fbcdn.net/fallback.jpg"
        )
        assert best == "https://scontent.fbcdn.net/orig_2048.jpg"
