"""Pydantic v2 request and response schemas for JSOMTECH MEDIA ARCHIVE."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


# --- Connection & Credentials ------------------------------------------------


class CredentialsUpdateRequest(BaseModel):
    meta_app_id: Optional[str] = None
    meta_app_secret: Optional[str] = None
    meta_user_access_token: Optional[str] = None
    meta_page_id: Optional[str] = None
    meta_page_access_token: Optional[str] = None
    meta_graph_api_version: Optional[str] = None
    clear_app_secret: bool = False
    clear_user_token: bool = False
    clear_page_token: bool = False


class CredentialSlotStatus(BaseModel):
    configured: bool
    source: str  # "database" | "environment" | "none"
    masked: str = ""


class ConnectionConfigStatus(BaseModel):
    app_id: CredentialSlotStatus
    app_secret: CredentialSlotStatus
    user_access_token: CredentialSlotStatus
    page_id: CredentialSlotStatus
    page_access_token: CredentialSlotStatus
    graph_api_version: str
    is_ready_for_download: bool
    facebook_page_url: str


class TokenValidationResult(BaseModel):
    token_kind: str  # "user" | "page"
    configured: bool
    valid: bool
    token_type: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    expires_at: Optional[datetime] = None
    is_never_expiring: bool = False
    granted_scopes: List[str] = Field(default_factory=list)
    missing_recommended_scopes: List[str] = Field(default_factory=list)
    message: str = ""


class PageProfileInfo(BaseModel):
    page_id: str
    name: Optional[str] = None
    username: Optional[str] = None
    category: Optional[str] = None
    about: Optional[str] = None
    link: Optional[str] = None
    picture_url: Optional[str] = None
    fan_count: Optional[int] = None
    followers_count: Optional[int] = None
    last_synced_at: Optional[datetime] = None


class DiscoveredPageItem(BaseModel):
    page_id: str
    name: str
    category: Optional[str] = None
    link: Optional[str] = None
    picture_url: Optional[str] = None
    fan_count: Optional[int] = None
    followers_count: Optional[int] = None
    has_page_token: bool = False


class SelectDiscoveredPageRequest(BaseModel):
    page_id: str


class ConnectionTestResponse(BaseModel):
    connected: bool
    graph_api_version: str
    app_credentials_configured: bool
    user_token: TokenValidationResult
    page_token: TokenValidationResult
    page_profile: Optional[PageProfileInfo] = None
    api_coverage_notes: List[str] = Field(default_factory=list)
    checked_at: datetime


# --- Dashboard ---------------------------------------------------------------


class MonthlyCountPoint(BaseModel):
    month: str  # YYYY-MM
    downloaded: int
    duplicates: int = 0


class YearlyPostsPoint(BaseModel):
    year: str
    total_posts: int
    image_posts: int
    text_only_posts: int


class FormatDistributionPoint(BaseModel):
    format: str
    count: int
    bytes: int


class DownloadOutcomeStats(BaseModel):
    downloaded: int
    duplicates: int
    failed: int
    pending: int


class LatestActivityItem(BaseModel):
    job_uid: Optional[str] = None
    status: Optional[str] = None
    timestamp: Optional[datetime] = None
    summary: str


class DashboardOverviewResponse(BaseModel):
    is_configured: bool
    connected_page_name: Optional[str] = None
    connected_page_id: Optional[str] = None
    total_accessible_posts: int
    total_image_posts: int
    total_text_only_posts: int
    total_downloaded_posters: int
    total_downloaded_bytes: int
    duplicate_images_detected: int
    failed_downloads: int
    pending_attachments: int
    latest_activity: LatestActivityItem
    images_by_month: List[MonthlyCountPoint]
    posts_by_year: List[YearlyPostsPoint]
    format_distribution: List[FormatDistributionPoint]
    download_stats: DownloadOutcomeStats
    active_job: Optional["DownloadJobResponse"] = None


# --- Posts -------------------------------------------------------------------


class PostItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fb_post_id: str
    stable_uid: str
    caption: Optional[str] = None
    created_time: Optional[datetime] = None
    publication_year: Optional[int] = None
    publication_month: Optional[int] = None
    permalink_url: Optional[str] = None
    status_type: Optional[str] = None
    has_images: bool
    is_text_only: bool
    image_count: int
    downloaded_count: int
    download_status: str
    thumbnail_image_id: Optional[int] = None
    thumbnail_url: Optional[str] = None


class PaginatedPostsResponse(BaseModel):
    items: List[PostItemResponse]
    total: int
    page: int
    page_size: int
    counts: Dict[str, int]


# --- Gallery & Images --------------------------------------------------------


class DownloadedImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    relative_path: str
    fb_post_id: str
    fb_attachment_id: Optional[str] = None
    caption: Optional[str] = None
    publication_date: Optional[datetime] = None
    publication_year: Optional[int] = None
    publication_month: Optional[int] = None
    facebook_post_url: Optional[str] = None
    download_date: datetime
    width: int
    height: int
    image_format: str
    mime_type: str
    file_size: int
    sha256_hash: str
    download_status: str
    image_url: str
    download_url: str


class GalleryFilterMeta(BaseModel):
    years: List[int]
    months: List[int]
    formats: List[str]


class PaginatedImagesResponse(BaseModel):
    items: List[DownloadedImageResponse]
    total: int
    page: int
    page_size: int
    filters: GalleryFilterMeta


class BulkImageIdsRequest(BaseModel):
    image_ids: List[int] = Field(min_length=1)


class BulkDeleteRequest(BaseModel):
    image_ids: List[int] = Field(min_length=1)
    delete_files_from_disk: bool = True
    confirm: bool = False


# --- Downloader Engine -------------------------------------------------------


class StartDownloadRequest(BaseModel):
    max_posts_limit: Optional[int] = Field(default=None, ge=1, le=50000)
    fetch_high_res: bool = True
    posts_endpoint: Optional[str] = None


class DownloadJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_uid: str
    status: str
    graph_api_version: str
    pages_fetched: int
    total_posts_scanned: int
    image_posts_found: int
    text_only_posts_skipped: int
    total_images_found: int
    images_downloaded: int
    duplicates_skipped: int
    failed_downloads: int
    bytes_downloaded: int
    max_posts_limit: Optional[int] = None
    fetch_high_res: bool
    current_phase: str
    current_item: Optional[str] = None
    coverage_summary: Optional[str] = None
    error_message: Optional[str] = None
    has_checkpoint: bool = False
    started_at: Optional[datetime] = None
    paused_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class DownloadErrorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: Optional[int] = None
    fb_post_id: Optional[str] = None
    error_type: str
    error_code: Optional[str] = None
    error_message: str
    retry_count: int
    resolved: bool
    created_at: datetime


# --- Duplicates --------------------------------------------------------------


class DuplicateRecordResponse(BaseModel):
    id: int
    sha256_hash: str
    duplicate_type: str
    status: str
    duplicate_fb_post_id: Optional[str] = None
    duplicate_fb_attachment_id: Optional[str] = None
    duplicate_post_url: Optional[str] = None
    notes: Optional[str] = None
    detected_at: datetime
    original_image: DownloadedImageResponse


class DuplicateSummaryResponse(BaseModel):
    total_duplicates: int
    unique_duplicate_hashes: int
    exact_images: int
    duplicate_attachments: int
    existing_files: int
    latest_report_path: Optional[str] = None
    items: List[DuplicateRecordResponse]


class DuplicateCleanupRequest(BaseModel):
    duplicate_ids: List[int] = Field(min_length=1)
    action: str = Field(pattern="^(mark_reviewed|remove_records)$")
    confirm: bool = False


# --- Collections & Behance Portfolio Preparation -----------------------------


class CollectionCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: Optional[str] = None
    category: str = "Graphic Design"
    behance_project_title: Optional[str] = None
    behance_description_draft: Optional[str] = None
    behance_tags: Optional[str] = None


class CollectionUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = None
    behance_project_title: Optional[str] = None
    behance_description_draft: Optional[str] = None
    behance_tags: Optional[str] = None


class CollectionAddImagesRequest(BaseModel):
    image_ids: List[int] = Field(min_length=1)


class CollectionReorderRequest(BaseModel):
    ordered_image_ids: List[int]


class CollectionImageItemResponse(BaseModel):
    id: int
    sort_order: int
    caption_override: Optional[str] = None
    added_at: datetime
    image: DownloadedImageResponse


class CollectionSummaryResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    category: str
    is_suggested: bool
    behance_project_title: Optional[str] = None
    behance_description_draft: Optional[str] = None
    behance_tags: Optional[str] = None
    image_count: int
    cover_image_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CollectionDetailResponse(CollectionSummaryResponse):
    items: List[CollectionImageItemResponse]


# --- Exports -----------------------------------------------------------------


class ExportCreateRequest(BaseModel):
    export_type: str = Field(
        pattern="^(all_zip|by_year|by_month|selected|with_csv|complete_archive|behance_portfolio)$"
    )
    year: Optional[int] = None
    month: Optional[int] = Field(default=None, ge=1, le=12)
    image_ids: Optional[List[int]] = None
    collection_id: Optional[int] = None


class ExportJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    export_uid: str
    export_type: str
    status: str
    total_files: int
    processed_files: int
    progress_percent: float
    output_filename: Optional[str] = None
    file_size: int
    error_message: Optional[str] = None
    download_url: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


# --- Settings ----------------------------------------------------------------


class AppSettingsUpdateRequest(BaseModel):
    meta_graph_api_version: Optional[str] = None
    download_timeout_seconds: Optional[int] = Field(default=None, ge=10, le=300)
    download_max_retries: Optional[int] = Field(default=None, ge=0, le=10)
    api_request_delay_seconds: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    fetch_high_res_photos: Optional[bool] = None
    posts_endpoint: Optional[str] = Field(default=None, pattern="^(published_posts|posts|feed)$")


class StorageDirectoryStats(BaseModel):
    name: str
    path: str
    file_count: int
    total_bytes: int


class SettingsOverviewResponse(BaseModel):
    settings: Dict[str, Any]
    archive_root: str
    database_path: str
    directories: List[StorageDirectoryStats]
    recent_logs: List[str]
