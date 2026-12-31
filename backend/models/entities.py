"""Complete SQLAlchemy 2.0 database schema (12 tables) with relationships and indexes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class FacebookAccount(Base):
    """Stores Meta App & User-level token validation metadata (secrets encrypted at rest)."""

    __tablename__ = "facebook_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    encrypted_app_secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_fb_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    user_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    encrypted_user_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    token_status: Mapped[str] = mapped_column(String(32), default="unconfigured", index=True)
    token_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    granted_scopes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON list
    last_validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    pages: Mapped[List["FacebookPage"]] = relationship(
        "FacebookPage", back_populates="account", cascade="all, delete-orphan"
    )


class FacebookPage(Base):
    """Stores connected Facebook Page metadata and encrypted Page Access Token."""

    __tablename__ = "facebook_pages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("facebook_accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    page_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    about: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    link: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    picture_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fan_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    followers_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    encrypted_page_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    token_status: Mapped[str] = mapped_column(String(32), default="unconfigured", index=True)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    granted_scopes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    api_coverage_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    account: Mapped[Optional["FacebookAccount"]] = relationship("FacebookAccount", back_populates="pages")
    posts: Mapped[List["FacebookPost"]] = relationship(
        "FacebookPost", back_populates="page", cascade="all, delete-orphan"
    )
    download_jobs: Mapped[List["DownloadJob"]] = relationship(
        "DownloadJob", back_populates="page"
    )


class FacebookPost(Base):
    """Published posts retrieved from the Facebook Page via Meta Graph API."""

    __tablename__ = "facebook_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    page_db_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("facebook_pages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fb_post_id: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    stable_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    publication_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    publication_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    permalink_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    full_picture_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    has_images: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_text_only: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    image_count: Mapped[int] = mapped_column(Integer, default=0)
    downloaded_count: Mapped[int] = mapped_column(Integer, default=0)
    download_status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    raw_metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    page: Mapped["FacebookPage"] = relationship("FacebookPage", back_populates="posts")
    attachments: Mapped[List["FacebookAttachment"]] = relationship(
        "FacebookAttachment", back_populates="post", cascade="all, delete-orphan"
    )
    downloaded_images: Mapped[List["DownloadedImage"]] = relationship(
        "DownloadedImage", back_populates="post", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_posts_year_month", "publication_year", "publication_month"),
        Index("ix_posts_status_has_images", "download_status", "has_images"),
    )


class FacebookAttachment(Base):
    """Individual image attachments and carousel subattachments extracted from posts."""

    __tablename__ = "facebook_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_db_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("facebook_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fb_attachment_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    stable_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    attachment_index: Mapped[int] = mapped_column(Integer, default=1)
    media_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), default="photo")  # photo | carousel_item | full_picture
    image_url: Mapped[str] = mapped_column(Text, nullable=False)
    target_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    target_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expected_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    expected_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    download_status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    post: Mapped["FacebookPost"] = relationship("FacebookPost", back_populates="attachments")
    downloaded_image: Mapped[Optional["DownloadedImage"]] = relationship(
        "DownloadedImage", back_populates="attachment", uselist=False
    )

    __table_args__ = (
        Index("ix_attachments_post_status", "post_db_id", "download_status"),
    )


class DownloadedImage(Base):
    """Verified downloaded image posters archived on disk with SHA-256 and Pillow metadata."""

    __tablename__ = "downloaded_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_db_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("facebook_posts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    attachment_db_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("facebook_attachments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    relative_path: Mapped[str] = mapped_column(String(512), nullable=False)
    original_copy_rel_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    fb_post_id: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    fb_attachment_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    publication_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    publication_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    publication_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    facebook_post_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    download_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    width: Mapped[int] = mapped_column(Integer, default=0, index=True)
    height: Mapped[int] = mapped_column(Integer, default=0, index=True)
    image_format: Mapped[str] = mapped_column(String(32), default="JPEG", index=True)
    mime_type: Mapped[str] = mapped_column(String(64), default="image/jpeg")
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    download_status: Mapped[str] = mapped_column(String(32), default="downloaded", index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    post: Mapped[Optional["FacebookPost"]] = relationship("FacebookPost", back_populates="downloaded_images")
    attachment: Mapped[Optional["FacebookAttachment"]] = relationship(
        "FacebookAttachment", back_populates="downloaded_image"
    )
    duplicate_records: Mapped[List["DuplicateImage"]] = relationship(
        "DuplicateImage", back_populates="original_image", cascade="all, delete-orphan"
    )
    collection_links: Mapped[List["CollectionImage"]] = relationship(
        "CollectionImage", back_populates="image", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_images_year_month", "publication_year", "publication_month"),
        Index("ix_images_hash_deleted", "sha256_hash", "is_deleted"),
    )


class DownloadJob(Base):
    """Persistent bulk download job with checkpoints for pause/resume/interruption recovery."""

    __tablename__ = "download_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    page_db_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("facebook_pages.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    graph_api_version: Mapped[str] = mapped_column(String(32), default="v22.0")
    next_paging_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_processed_post_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    pages_fetched: Mapped[int] = mapped_column(Integer, default=0)
    total_posts_scanned: Mapped[int] = mapped_column(Integer, default=0)
    image_posts_found: Mapped[int] = mapped_column(Integer, default=0)
    text_only_posts_skipped: Mapped[int] = mapped_column(Integer, default=0)
    total_images_found: Mapped[int] = mapped_column(Integer, default=0)
    images_downloaded: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0)
    failed_downloads: Mapped[int] = mapped_column(Integer, default=0)
    bytes_downloaded: Mapped[int] = mapped_column(Integer, default=0)
    max_posts_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fetch_high_res: Mapped[bool] = mapped_column(Boolean, default=True)
    current_phase: Mapped[str] = mapped_column(String(64), default="initializing")
    current_item: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    coverage_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    paused_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    page: Mapped[Optional["FacebookPage"]] = relationship("FacebookPage", back_populates="download_jobs")
    errors: Mapped[List["DownloadError"]] = relationship(
        "DownloadError", back_populates="job", cascade="all, delete-orphan"
    )


class DownloadError(Base):
    """Granular record of temporary or permanent download / API errors."""

    __tablename__ = "download_errors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("download_jobs.id", ondelete="CASCADE"), nullable=True, index=True
    )
    post_db_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("facebook_posts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    attachment_db_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("facebook_attachments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    fb_post_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    image_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_type: Mapped[str] = mapped_column(String(64), default="download_error", index=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    job: Mapped[Optional["DownloadJob"]] = relationship("DownloadJob", back_populates="errors")


class DuplicateImage(Base):
    """Tracks SHA-256 exact duplicates, duplicate attachments, and previously archived files."""

    __tablename__ = "duplicate_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    original_image_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("downloaded_images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    duplicate_post_db_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("facebook_posts.id", ondelete="SET NULL"), nullable=True
    )
    duplicate_attachment_db_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("facebook_attachments.id", ondelete="SET NULL"), nullable=True
    )
    duplicate_fb_post_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    duplicate_fb_attachment_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    duplicate_source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duplicate_type: Mapped[str] = mapped_column(String(32), default="exact_image", index=True)
    status: Mapped[str] = mapped_column(String(32), default="detected", index=True)  # detected | reviewed | cleaned
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    report_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    original_image: Mapped["DownloadedImage"] = relationship(
        "DownloadedImage", back_populates="duplicate_records"
    )


class Collection(Base):
    """Behance Portfolio Preparation collections."""

    __tablename__ = "collections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(100), default="Graphic Design")
    is_suggested: Mapped[bool] = mapped_column(Boolean, default=False)
    behance_project_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    behance_description_draft: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    behance_tags: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # comma-separated
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    items: Mapped[List["CollectionImage"]] = relationship(
        "CollectionImage",
        back_populates="collection",
        cascade="all, delete-orphan",
        order_by="CollectionImage.sort_order",
    )


class CollectionImage(Base):
    """Ordered many-to-many join between Collections and DownloadedImages."""

    __tablename__ = "collection_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("downloaded_images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    caption_override: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    collection: Mapped["Collection"] = relationship("Collection", back_populates="items")
    image: Mapped["DownloadedImage"] = relationship("DownloadedImage", back_populates="collection_links")

    __table_args__ = (
        UniqueConstraint("collection_id", "image_id", name="uq_collection_image"),
    )


class ExportJob(Base):
    """Tracks streaming ZIP/CSV and Behance portfolio export jobs."""

    __tablename__ = "export_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    export_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    export_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    params_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    total_files: Mapped[int] = mapped_column(Integer, default=0)
    processed_files: Mapped[int] = mapped_column(Integer, default=0)
    progress_percent: Mapped[float] = mapped_column(Float, default=0.0)
    output_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    output_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AppSettings(Base):
    """Key-value configuration persisted in SQLite (secrets encrypted with SecretVault)."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# --- Behance Portfolio Automation Tables (Separate from Facebook Integration) -


class BehanceAccount(Base):
    """Stores Behance profile link, API capability status, and optional backend-only encrypted token."""

    __tablename__ = "behance_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    profile_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    api_mode: Mapped[str] = mapped_column(String(48), default="manual_export")
    connection_status: Mapped[str] = mapped_column(String(48), default="not_connected", index=True)
    encrypted_api_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    capability_summary_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class BehanceProject(Base):
    """Full Behance portfolio project managed through AI builder, cover designer, and publishing queue."""

    __tablename__ = "behance_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(220), unique=True, nullable=False, index=True)
    dedupe_signature: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    source_collection_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("collections.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_collection_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # AI-analyzed metadata (strictly grounded in real poster data)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(120), default="Social Media Campaigns", index=True)
    campaign_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    brand_or_client: Mapped[str] = mapped_column(String(200), default="JSOMTECH")
    visual_theme: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    color_palette_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    poster_dimensions_summary: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    related_materials_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Professional Behance Presentation Sections
    introduction: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    overview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    creative_objectives: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    design_concept: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    visual_direction: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    showcase_sections_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    final_presentation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    conclusion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Cover Design Generator output
    cover_template: Mapped[str] = mapped_column(String(64), default="landscape_cover")
    cover_relative_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    cover_config_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Publishing Workflow State Machine (7 exact states)
    # draft | ready_for_review | approved | ready_to_publish | published | exported_for_manual_upload | failed
    status: Mapped[str] = mapped_column(String(48), default="draft", index=True)
    approved_by_user: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Published / Exported Tracking
    behance_project_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_export_zip_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    last_export_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_exported_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    images: Mapped[List["BehanceProjectImage"]] = relationship(
        "BehanceProjectImage",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="BehanceProjectImage.sort_order",
    )
    logs: Mapped[List["BehancePublishLog"]] = relationship(
        "BehancePublishLog",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="BehancePublishLog.created_at.desc()",
    )


class BehanceProjectImage(Base):
    """Ordered posters assigned to a Behance project with layout showcase role."""

    __tablename__ = "behance_project_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("behance_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("downloaded_images.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    section_role: Mapped[str] = mapped_column(String(48), default="full_width")
    section_heading: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    section_caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["BehanceProject"] = relationship("BehanceProject", back_populates="images")
    image: Mapped["DownloadedImage"] = relationship("DownloadedImage")

    __table_args__ = (
        UniqueConstraint("project_id", "image_id", name="uq_behance_project_image"),
    )


class BehancePublishLog(Base):
    """Persistent audit log for Behance project builds, approvals, exports, and publish attempts."""

    __tablename__ = "behance_publish_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("behance_projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="info", index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    project: Mapped["Optional[BehanceProject]"] = relationship("BehanceProject", back_populates="logs")
