"""Official Meta Graph API integration service (backend-only, rate-limit aware)."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from backend.app.schemas import (
    ConnectionTestResponse,
    PageProfileInfo,
    TokenValidationResult,
)
from backend.app.security import redact_text, validate_graph_api_version, validate_graph_paging_url
from backend.services.credentials import ResolvedMetaCredentials

logger = logging.getLogger("jsomtech_archive.meta_api")

RECOMMENDED_PAGE_SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
]

# Meta Graph API transient / rate-limit error codes
TRANSIENT_META_ERROR_CODES = {1, 2, 4, 17, 32, 341, 613}

POST_FIELDS = (
    "id,message,created_time,permalink_url,full_picture,status_type,"
    "attachments{id,media_type,type,title,description,url,target{id,url},"
    "media{image{src,width,height}},"
    "subattachments{id,media_type,type,title,description,url,target{id,url},"
    "media{image{src,width,height}}}}"
)

PAGE_FIELDS = "id,name,username,category,about,link,picture.type(large){url},fan_count,followers_count"


class MetaAPIError(Exception):
    """Structured sanitized Meta Graph API error."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        error_code: Optional[int] = None,
        error_subcode: Optional[int] = None,
        error_type: Optional[str] = None,
        is_rate_limit: bool = False,
        is_transient: bool = False,
    ) -> None:
        super().__init__(redact_text(message))
        self.message = redact_text(message)
        self.status_code = status_code
        self.error_code = error_code
        self.error_subcode = error_subcode
        self.error_type = error_type
        self.is_rate_limit = is_rate_limit
        self.is_transient = is_transient


@dataclass
class ExtractedImageAttachment:
    fb_attachment_id: Optional[str]
    stable_uid: str
    attachment_index: int
    media_type: str
    source_type: str  # photo | carousel_item | full_picture
    image_url: str
    target_id: Optional[str] = None
    target_url: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    expected_width: Optional[int] = None
    expected_height: Optional[int] = None


@dataclass
class ExtractedPost:
    fb_post_id: str
    stable_uid: str
    caption: str
    created_time: Optional[datetime]
    publication_year: Optional[int]
    publication_month: Optional[int]
    permalink_url: Optional[str]
    full_picture_url: Optional[str]
    status_type: Optional[str]
    attachments: List[ExtractedImageAttachment] = field(default_factory=list)
    raw_metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def has_images(self) -> bool:
        return len(self.attachments) > 0

    @property
    def is_text_only(self) -> bool:
        return len(self.attachments) == 0


def parse_meta_datetime(value: Optional[str]) -> Optional[datetime]:
    """Parse Meta ISO-8601 timestamps such as 2026-12-30T14:22:00+0000."""
    if not value:
        return None
    raw = value.strip()
    try:
        # Handle +0000 format for strict parsers
        if len(raw) >= 5 and raw[-5] in {"+", "-"} and raw[-2:].isdigit() and ":" not in raw[-5:]:
            raw = f"{raw[:-2]}:{raw[-2:]}"
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def make_post_stable_uid(page_id: str, fb_post_id: str) -> str:
    return hashlib.sha256(f"post:{page_id}:{fb_post_id}".encode("utf-8")).hexdigest()[:32]


def make_attachment_stable_uid(
    fb_post_id: str,
    fb_attachment_id: Optional[str],
    target_id: Optional[str],
    source_type: str,
    index: int,
    image_url: str,
) -> str:
    # Strip volatile CDN query params (oe, oh) so stable_uid stays deterministic across refreshes
    parsed = urlparse(image_url)
    url_path = f"{parsed.netloc}{parsed.path}"
    anchor = fb_attachment_id or target_id or f"{source_type}:{index}:{url_path}"
    return hashlib.sha256(f"att:{fb_post_id}:{anchor}".encode("utf-8")).hexdigest()[:32]


def extract_post_from_payload(page_id: str, payload: Dict[str, Any]) -> ExtractedPost:
    """Extract normalized post metadata and all photo / carousel image attachments."""
    fb_post_id = str(payload.get("id") or "").strip()
    if not fb_post_id:
        raise ValueError("Meta post payload missing 'id'.")

    created_dt = parse_meta_datetime(payload.get("created_time"))
    caption = (payload.get("message") or "").strip()
    permalink = payload.get("permalink_url")
    full_picture = payload.get("full_picture")
    status_type = payload.get("status_type")

    extracted: List[ExtractedImageAttachment] = []
    seen_urls: set[str] = set()
    index_counter = 0

    attachments_wrapper = payload.get("attachments") or {}
    attachments_list = attachments_wrapper.get("data") or []

    for att in attachments_list:
        media_type = str(att.get("media_type") or att.get("type") or "").lower()
        subattachments = (att.get("subattachments") or {}).get("data") or []

        # Carousel / Album / Multi-image attachments
        if subattachments:
            for sub in subattachments:
                sub_media_type = str(sub.get("media_type") or sub.get("type") or "").lower()
                if sub_media_type in {"video", "video_inline", "video_autoplay"}:
                    continue
                sub_img = (sub.get("media") or {}).get("image") or {}
                sub_src = sub_img.get("src")
                if not sub_src or sub_src in seen_urls:
                    continue
                seen_urls.add(sub_src)
                index_counter += 1
                sub_target = sub.get("target") or {}
                sub_att_id = sub.get("id") or sub_target.get("id")
                extracted.append(
                    ExtractedImageAttachment(
                        fb_attachment_id=str(sub_att_id) if sub_att_id else None,
                        stable_uid=make_attachment_stable_uid(
                            fb_post_id,
                            str(sub_att_id) if sub_att_id else None,
                            str(sub_target.get("id")) if sub_target.get("id") else None,
                            "carousel_item",
                            index_counter,
                            sub_src,
                        ),
                        attachment_index=index_counter,
                        media_type=sub_media_type or "photo",
                        source_type="carousel_item",
                        image_url=sub_src,
                        target_id=str(sub_target.get("id")) if sub_target.get("id") else None,
                        target_url=sub_target.get("url") or sub.get("url"),
                        title=sub.get("title"),
                        description=sub.get("description"),
                        expected_width=sub_img.get("width"),
                        expected_height=sub_img.get("height"),
                    )
                )
            # Some album attachments ALSO include a cover image on parent; avoid duplicating if subattachments had items
            if extracted:
                continue

        # Ignore pure video or link-only without photo unless image media exists and isn't video
        if media_type in {"video", "video_inline", "video_autoplay", "native_templates"}:
            continue

        img_obj = (att.get("media") or {}).get("image") or {}
        src = img_obj.get("src")
        if src and src not in seen_urls:
            seen_urls.add(src)
            index_counter += 1
            target = att.get("target") or {}
            att_id = att.get("id") or target.get("id")
            extracted.append(
                ExtractedImageAttachment(
                    fb_attachment_id=str(att_id) if att_id else None,
                    stable_uid=make_attachment_stable_uid(
                        fb_post_id,
                        str(att_id) if att_id else None,
                        str(target.get("id")) if target.get("id") else None,
                        "photo",
                        index_counter,
                        src,
                    ),
                    attachment_index=index_counter,
                    media_type=media_type or "photo",
                    source_type="photo",
                    image_url=src,
                    target_id=str(target.get("id")) if target.get("id") else None,
                    target_url=target.get("url") or att.get("url"),
                    title=att.get("title"),
                    description=att.get("description"),
                    expected_width=img_obj.get("width"),
                    expected_height=img_obj.get("height"),
                )
            )

    # Fallback to full_picture ONLY when no attachment images were found and the post isn't a video
    is_video_post = bool(
        (status_type and "video" in status_type.lower())
        or any(
            str(a.get("media_type") or a.get("type") or "").lower().startswith("video")
            for a in attachments_list
        )
    )
    if not extracted and full_picture and not is_video_post:
        index_counter += 1
        extracted.append(
            ExtractedImageAttachment(
                fb_attachment_id=None,
                stable_uid=make_attachment_stable_uid(
                    fb_post_id, None, None, "full_picture", index_counter, full_picture
                ),
                attachment_index=index_counter,
                media_type="photo",
                source_type="full_picture",
                image_url=full_picture,
            )
        )

    return ExtractedPost(
        fb_post_id=fb_post_id,
        stable_uid=make_post_stable_uid(page_id, fb_post_id),
        caption=caption,
        created_time=created_dt,
        publication_year=created_dt.year if created_dt else None,
        publication_month=created_dt.month if created_dt else None,
        permalink_url=permalink,
        full_picture_url=full_picture,
        status_type=status_type,
        attachments=extracted,
        raw_metadata={
            "id": fb_post_id,
            "created_time": payload.get("created_time"),
            "status_type": status_type,
            "permalink_url": permalink,
            "attachment_count": len(extracted),
        },
    )


class MetaGraphAPIClient:
    """Async official Meta Graph API client with retries, backoff, and token safety."""

    def __init__(
        self,
        graph_api_version: str = "v22.0",
        *,
        app_secret: str = "",
        timeout_seconds: float = 60.0,
        max_retries: int = 4,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.graph_api_version = validate_graph_api_version(graph_api_version)
        self.base_url = f"https://graph.facebook.com/{self.graph_api_version}"
        self.app_secret = app_secret.strip()
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._external_client = http_client

    def _compute_appsecret_proof(self, access_token: str) -> Optional[str]:
        """Compute Meta's optional HMAC-SHA256 appsecret_proof for hardened backend calls."""
        if not self.app_secret or not access_token or "|" in access_token:
            return None
        return hmac.new(
            self.app_secret.encode("utf-8"),
            access_token.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    async def _request_json(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        *,
        access_token: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, str]]:
        """Execute a GET request to Meta Graph API with exponential backoff for transient/rate errors."""
        req_params = dict(params or {})
        if access_token:
            req_params["access_token"] = access_token
            proof = self._compute_appsecret_proof(access_token)
            if proof:
                req_params["appsecret_proof"] = proof

        last_error: Optional[MetaAPIError] = None
        owns_client = self._external_client is None
        client = self._external_client or httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout_seconds),
            follow_redirects=False,
        )

        try:
            for attempt in range(self.max_retries + 1):
                try:
                    response = await client.get(url, params=req_params if req_params else None)
                except (httpx.TimeoutException, httpx.NetworkError, httpx.ConnectError) as exc:
                    last_error = MetaAPIError(
                        f"Network error contacting Meta Graph API: {exc}",
                        is_transient=True,
                    )
                    if attempt < self.max_retries:
                        await asyncio.sleep(min(30.0, (2**attempt) * 0.75))
                        continue
                    raise last_error from exc

                headers_summary = {
                    k.lower(): v
                    for k, v in response.headers.items()
                    if k.lower() in {"x-app-usage", "x-business-use-case-usage", "retry-after"}
                }

                try:
                    data = response.json()
                except ValueError:
                    data = {}

                if response.status_code < 400 and "error" not in data:
                    return data, headers_summary

                err_obj = data.get("error") if isinstance(data, dict) else None
                err_code = err_obj.get("code") if isinstance(err_obj, dict) else None
                err_subcode = err_obj.get("error_subcode") if isinstance(err_obj, dict) else None
                err_type = err_obj.get("type") if isinstance(err_obj, dict) else None
                err_msg = (
                    err_obj.get("message")
                    if isinstance(err_obj, dict) and err_obj.get("message")
                    else f"Meta Graph API returned HTTP {response.status_code}"
                )

                is_rate_limit = response.status_code == 429 or err_code in {4, 17, 32, 613}
                is_transient = (
                    is_rate_limit
                    or response.status_code >= 500
                    or err_code in TRANSIENT_META_ERROR_CODES
                )

                last_error = MetaAPIError(
                    err_msg,
                    status_code=response.status_code,
                    error_code=err_code,
                    error_subcode=err_subcode,
                    error_type=err_type,
                    is_rate_limit=is_rate_limit,
                    is_transient=is_transient,
                )

                if is_transient and attempt < self.max_retries:
                    retry_after = headers_summary.get("retry-after")
                    delay = float(retry_after) if (retry_after and retry_after.isdigit()) else min(45.0, (2**attempt) * 1.5)
                    logger.warning(
                        "Meta API transient/rate-limit error (code=%s, status=%s). Backing off %.1fs (attempt %d/%d).",
                        err_code,
                        response.status_code,
                        delay,
                        attempt + 1,
                        self.max_retries,
                    )
                    await asyncio.sleep(delay)
                    continue

                raise last_error
        finally:
            if owns_client:
                await client.aclose()

        raise last_error or MetaAPIError("Unknown Meta Graph API error.")

    async def debug_token(
        self, input_token: str, app_id: str, app_secret: str
    ) -> Optional[Dict[str, Any]]:
        """Inspect token type, validity, expiration, and scopes via /debug_token."""
        if not (input_token and app_id and app_secret):
            return None
        app_token = f"{app_id}|{app_secret}"
        data, _ = await self._request_json(
            f"{self.base_url}/debug_token",
            params={"input_token": input_token},
            access_token=app_token,
        )
        return data.get("data") or {}

    async def validate_user_token(
        self, user_token: str, app_id: str = "", app_secret: str = ""
    ) -> TokenValidationResult:
        """Validate a Meta User Access Token via /me and optional /debug_token."""
        if not user_token:
            return TokenValidationResult(
                token_kind="user",
                configured=False,
                valid=False,
                message="User Access Token not configured (optional if a valid Page Access Token is provided).",
            )

        try:
            me_data, _ = await self._request_json(
                f"{self.base_url}/me",
                params={"fields": "id,name"},
                access_token=user_token,
            )
            scopes: List[str] = []
            expires_at: Optional[datetime] = None
            is_never_expiring = False
            token_type = "USER"

            if app_id and app_secret:
                try:
                    dbg = await self.debug_token(user_token, app_id, app_secret)
                    if dbg:
                        token_type = str(dbg.get("type") or "USER").upper()
                        scopes = [str(s) for s in (dbg.get("scopes") or [])]
                        exp = dbg.get("expires_at")
                        if exp == 0:
                            is_never_expiring = True
                        elif isinstance(exp, (int, float)) and exp > 0:
                            expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
                        if dbg.get("is_valid") is False:
                            return TokenValidationResult(
                                token_kind="user",
                                configured=True,
                                valid=False,
                                token_type=token_type,
                                granted_scopes=scopes,
                                message="User token reported invalid or expired by Meta /debug_token.",
                            )
                except MetaAPIError as dbg_err:
                    logger.warning("Could not run /debug_token for user token: %s", dbg_err.message)

            missing = [s for s in RECOMMENDED_PAGE_SCOPES if scopes and s not in scopes]
            return TokenValidationResult(
                token_kind="user",
                configured=True,
                valid=True,
                token_type=token_type,
                owner_id=str(me_data.get("id") or ""),
                owner_name=str(me_data.get("name") or ""),
                expires_at=expires_at,
                is_never_expiring=is_never_expiring,
                granted_scopes=scopes,
                missing_recommended_scopes=missing,
                message=f"Authenticated as {me_data.get('name', 'Meta User')} (ID: {me_data.get('id', 'n/a')}).",
            )
        except MetaAPIError as exc:
            return TokenValidationResult(
                token_kind="user",
                configured=True,
                valid=False,
                message=f"User token validation failed: {exc.message}",
            )

    async def discover_managed_pages(self, user_token: str) -> List[Dict[str, Any]]:
        """List Facebook Pages managed by the authenticated User via /me/accounts."""
        if not user_token:
            raise MetaAPIError("User Access Token is required to discover managed Pages.")
        data, _ = await self._request_json(
            f"{self.base_url}/me/accounts",
            params={
                "fields": "id,name,category,access_token,link,picture.type(large){url},fan_count,followers_count",
                "limit": 100,
            },
            access_token=user_token,
        )
        pages: List[Dict[str, Any]] = []
        for item in data.get("data") or []:
            pic_url = ((item.get("picture") or {}).get("data") or {}).get("url")
            pages.append(
                {
                    "page_id": str(item.get("id") or ""),
                    "name": str(item.get("name") or ""),
                    "category": item.get("category"),
                    "link": item.get("link"),
                    "picture_url": pic_url,
                    "fan_count": item.get("fan_count"),
                    "followers_count": item.get("followers_count"),
                    "access_token": item.get("access_token") or "",
                }
            )
        return pages

    async def validate_page_and_fetch_profile(
        self,
        page_id: str,
        page_token: str,
        app_id: str = "",
        app_secret: str = "",
    ) -> Tuple[TokenValidationResult, Optional[PageProfileInfo]]:
        """Validate Page Access Token and fetch Page identity & profile metadata."""
        if not page_token:
            return (
                TokenValidationResult(
                    token_kind="page",
                    configured=False,
                    valid=False,
                    message="Page Access Token is not configured. Required to archive published Page posters.",
                ),
                None,
            )

        target_node = page_id.strip() if page_id and page_id.strip() else "me"

        try:
            page_data, _ = await self._request_json(
                f"{self.base_url}/{target_node}",
                params={"fields": PAGE_FIELDS},
                access_token=page_token,
            )
            resolved_id = str(page_data.get("id") or page_id or "")
            resolved_name = page_data.get("name")
            pic_url = ((page_data.get("picture") or {}).get("data") or {}).get("url")

            scopes: List[str] = []
            expires_at: Optional[datetime] = None
            is_never_expiring = False
            token_type = "PAGE"

            if app_id and app_secret:
                try:
                    dbg = await self.debug_token(page_token, app_id, app_secret)
                    if dbg:
                        token_type = str(dbg.get("type") or "PAGE").upper()
                        scopes = [str(s) for s in (dbg.get("scopes") or [])]
                        exp = dbg.get("expires_at")
                        if exp == 0:
                            is_never_expiring = True
                        elif isinstance(exp, (int, float)) and exp > 0:
                            expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
                except MetaAPIError as dbg_err:
                    logger.warning("Could not run /debug_token for page token: %s", dbg_err.message)

            missing = [s for s in RECOMMENDED_PAGE_SCOPES if scopes and s not in scopes]
            profile = PageProfileInfo(
                page_id=resolved_id,
                name=resolved_name,
                username=page_data.get("username"),
                category=page_data.get("category"),
                about=page_data.get("about"),
                link=page_data.get("link"),
                picture_url=pic_url,
                fan_count=page_data.get("fan_count"),
                followers_count=page_data.get("followers_count"),
            )

            msg = f"Connected to Facebook Page '{resolved_name or resolved_id}' (ID: {resolved_id})."
            if token_type == "USER":
                msg += " Note: Meta reports this is a USER token rather than a dedicated PAGE token."

            return (
                TokenValidationResult(
                    token_kind="page",
                    configured=True,
                    valid=True,
                    token_type=token_type,
                    owner_id=resolved_id,
                    owner_name=resolved_name,
                    expires_at=expires_at,
                    is_never_expiring=is_never_expiring,
                    granted_scopes=scopes,
                    missing_recommended_scopes=missing,
                    message=msg,
                ),
                profile,
            )
        except MetaAPIError as exc:
            return (
                TokenValidationResult(
                    token_kind="page",
                    configured=True,
                    valid=False,
                    message=f"Page token validation failed: {exc.message}",
                ),
                None,
            )

    async def test_connection(self, creds: ResolvedMetaCredentials) -> ConnectionTestResponse:
        """Run full Meta Graph API health check distinguishing User Token, Page Token, and App credentials."""
        user_res = await self.validate_user_token(
            creds.user_access_token, creds.app_id, creds.app_secret
        )
        page_res, profile = await self.validate_page_and_fetch_profile(
            creds.page_id, creds.page_access_token, creds.app_id, creds.app_secret
        )

        coverage_notes = [
            f"Using Meta Graph API {self.graph_api_version} official published Page post endpoints.",
            "Only published posts and image attachments exposed by your Page permissions (e.g. pages_read_engagement, pages_show_list) can be archived.",
            "Posts deleted on Facebook, restricted by Meta privacy/platform policies, or owned by third-party shared links may not be returned by the Graph API.",
            "Rate limits and temporary Meta CDN errors are respected automatically with exponential backoff.",
        ]
        if page_res.missing_recommended_scopes:
            coverage_notes.append(
                "Missing recommended Graph API scopes on Page token: "
                + ", ".join(page_res.missing_recommended_scopes)
            )
        if not (creds.app_id and creds.app_secret):
            coverage_notes.append(
                "App ID and App Secret are optional for basic archiving, but configuring them enables /debug_token scope & expiration inspection and HMAC appsecret_proof security."
            )

        return ConnectionTestResponse(
            connected=page_res.valid,
            graph_api_version=self.graph_api_version,
            app_credentials_configured=bool(creds.app_id and creds.app_secret),
            user_token=user_res,
            page_token=page_res,
            page_profile=profile,
            api_coverage_notes=coverage_notes,
            checked_at=datetime.now(timezone.utc),
        )

    async def fetch_posts_page(
        self,
        page_id: str,
        page_token: str,
        *,
        next_url: Optional[str] = None,
        limit: int = 50,
        endpoint: str = "published_posts",
    ) -> Tuple[List[ExtractedPost], Optional[str], Dict[str, str]]:
        """Fetch one page of published posts using either initial edge or Facebook's paging.next URL."""
        if next_url:
            validated_next = validate_graph_paging_url(next_url)
            data, headers = await self._request_json(validated_next)
        else:
            edge = endpoint if endpoint in {"published_posts", "posts", "feed"} else "published_posts"
            url = f"{self.base_url}/{page_id}/{edge}"
            params: Dict[str, Any] = {
                "limit": max(1, min(limit, 100)),
                "fields": POST_FIELDS,
            }
            if edge == "feed":
                params["is_published"] = "true"
            data, headers = await self._request_json(
                url, params=params, access_token=page_token
            )

        posts: List[ExtractedPost] = []
        for raw_post in data.get("data") or []:
            if not raw_post.get("id"):
                continue
            posts.append(extract_post_from_payload(page_id, raw_post))

        next_page = (data.get("paging") or {}).get("next")
        if next_page:
            next_page = validate_graph_paging_url(next_page)

        return posts, next_page, headers

    async def resolve_highest_resolution_url(
        self, photo_id: str, page_token: str, fallback_url: str
    ) -> str:
        """Query /{photo_id}?fields=images to retrieve the highest-resolution original image Meta provides."""
        if not photo_id or not page_token:
            return fallback_url
        try:
            data, _ = await self._request_json(
                f"{self.base_url}/{photo_id}",
                params={"fields": "images"},
                access_token=page_token,
            )
            images = data.get("images") or []
            best_url = fallback_url
            best_area = -1
            for variant in images:
                src = variant.get("source")
                w = int(variant.get("width") or 0)
                h = int(variant.get("height") or 0)
                area = w * h
                if src and area > best_area:
                    best_area = area
                    best_url = src
            return best_url
        except MetaAPIError:
            # Non-fatal: not every target_id is a Photo node (could be album/link/event)
            return fallback_url
