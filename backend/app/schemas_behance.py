"""Pydantic v2 schemas for Behance Portfolio Automation upgrade."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas import DownloadedImageResponse

BEHANCE_PROJECT_STATES = (
    "draft",
    "ai_processing",
    "ready_for_review",
    "approved",
    "ready_for_behance_upload",
    "upload_in_progress",
    "ready_to_publish",
    "exported_for_manual_upload",
    "published",
    "failed",
)

SMART_CATEGORIES = [
    "Brand Identity",
    "Social Media Campaigns",
    "Advertising Posters",
    "Event Graphics",
    "Promotional Designs",
    "Digital Products",
    "UI/UX Designs",
    "Other Creative Work",
]


class BehanceCapabilityItem(BaseModel):
    feature: str
    supported_via_official_api: bool
    mode: str  # "official_api" | "automated_local" | "manual_upload_required"
    explanation: str


class BehanceAccountStatusResponse(BaseModel):
    connected: bool
    username: Optional[str] = None
    display_name: Optional[str] = None
    profile_url: Optional[str] = None
    api_mode: str
    connection_status: str
    has_optional_api_token: bool
    masked_api_token: str = ""
    direct_api_publishing_supported: bool
    official_api_notice: str
    capabilities: List[BehanceCapabilityItem]
    last_checked_at: Optional[datetime] = None


class BehanceAccountConnectRequest(BaseModel):
    username: Optional[str] = None
    display_name: Optional[str] = None
    profile_url: Optional[str] = None
    api_token: Optional[str] = None
    clear_api_token: bool = False


class BehanceShowcaseSection(BaseModel):
    section_id: str
    heading: str
    layout: str  # full_width | two_up_grid | three_up_grid | device_mockup | billboard_mockup | before_after | palette_plate | text_only
    narrative: str = ""
    image_ids: List[int] = Field(default_factory=list)


class BehanceProjectImageResponse(BaseModel):
    id: int
    sort_order: int
    section_role: str
    section_heading: Optional[str] = None
    section_caption: Optional[str] = None
    image: DownloadedImageResponse


class BehanceProjectSummaryResponse(BaseModel):
    id: int
    project_uid: str
    slug: str
    source_collection_id: Optional[int] = None
    source_collection_name: Optional[str] = None
    title: str
    category: str
    campaign_name: Optional[str] = None
    brand_or_client: str
    visual_theme: Optional[str] = None
    color_palette: List[str] = Field(default_factory=list)
    poster_dimensions_summary: Optional[str] = None
    cover_template: str
    cover_url: Optional[str] = None
    status: str
    approved_by_user: bool
    approved_at: Optional[datetime] = None
    behance_project_url: Optional[str] = None
    published_at: Optional[datetime] = None
    last_export_filename: Optional[str] = None
    export_download_url: Optional[str] = None
    last_exported_at: Optional[datetime] = None
    image_count: int
    created_at: datetime
    updated_at: datetime


class BehanceProjectDetailResponse(BehanceProjectSummaryResponse):
    related_materials: List[str] = Field(default_factory=list)
    introduction: Optional[str] = None
    overview: Optional[str] = None
    creative_objectives: Optional[str] = None
    design_concept: Optional[str] = None
    visual_direction: Optional[str] = None
    showcase_sections: List[BehanceShowcaseSection] = Field(default_factory=list)
    final_presentation: Optional[str] = None
    conclusion: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    creative_fields: List[str] = Field(default_factory=list)
    ready_folder_path: Optional[str] = None
    cover_config: Dict[str, Any] = Field(default_factory=dict)
    last_error: Optional[str] = None
    images: List[BehanceProjectImageResponse] = Field(default_factory=list)


class AIBuildProjectRequest(BaseModel):
    collection_id: Optional[int] = None
    image_ids: Optional[List[int]] = None
    custom_title: Optional[str] = None
    custom_category: Optional[str] = None
    custom_brand: Optional[str] = None
    cover_template: str = Field(
        default="landscape_cover",
        pattern="^(landscape_cover|campaign_preview|brand_identity|multi_poster_composition)$",
    )


class BehanceProjectUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    category: Optional[str] = None
    campaign_name: Optional[str] = None
    brand_or_client: Optional[str] = None
    visual_theme: Optional[str] = None
    color_palette: Optional[List[str]] = None
    introduction: Optional[str] = None
    overview: Optional[str] = None
    creative_objectives: Optional[str] = None
    design_concept: Optional[str] = None
    visual_direction: Optional[str] = None
    showcase_sections: Optional[List[BehanceShowcaseSection]] = None
    final_presentation: Optional[str] = None
    conclusion: Optional[str] = None
    tags: Optional[List[str]] = None
    ordered_image_ids: Optional[List[int]] = None


class CoverGenerateRequest(BaseModel):
    template: str = Field(
        default="landscape_cover",
        pattern="^(landscape_cover|campaign_preview|brand_identity|multi_poster_composition)$",
    )
    headline: Optional[str] = None
    subtitle: Optional[str] = None
    background_style: str = Field(
        default="jsomtech_navy",
        pattern="^(jsomtech_navy|deep_midnight|palette_adaptive|clean_studio)$",
    )
    featured_image_ids: Optional[List[int]] = None
    show_palette_bar: bool = True
    show_brand_badge: bool = True


class ProjectStatusTransitionRequest(BaseModel):
    target_status: str = Field(
        pattern="^(draft|ai_processing|ready_for_review|approved|ready_for_behance_upload|upload_in_progress|ready_to_publish|published|exported_for_manual_upload|failed)$"
    )
    explicit_approval: bool = False
    behance_project_url: Optional[str] = None
    note: Optional[str] = None


class ChromeStatusResponse(BaseModel):
    chrome_detected: bool
    chrome_path: Optional[str] = None
    platform: str
    uses_default_profile: bool
    target_url: str
    extension_folder_path: Optional[str] = None
    manual_instructions: List[str] = Field(default_factory=list)


class ChromeOpenRequest(BaseModel):
    target_url: str = "https://www.behance.net/portfolio/editor"


class ChromeOpenResponse(BaseModel):
    launched: bool
    method: str
    chrome_detected: bool
    chrome_path: Optional[str] = None
    url: str
    uses_default_profile: bool
    message: str
    manual_instructions: List[str] = Field(default_factory=list)
    project: Optional[BehanceProjectDetailResponse] = None


class PrepareUploadBundleRequest(BaseModel):
    explicit_approval: bool = False


class PrepareUploadBundleResponse(BaseModel):
    project: BehanceProjectDetailResponse
    zip_filename: str
    zip_size_bytes: int
    export_download_url: str
    ready_folder_path: str
    creative_fields: List[str]
    plates_count: int
    posters_count: int
    validated_images_count: int
    original_total_bytes: int
    optimized_total_bytes: int
    zip_integrity_ok: bool
    seamless_case_study_url: Optional[str] = None
    seamless_case_study_bytes: int = 0
    presentation_order: List[Dict[str, Any]] = Field(default_factory=list)


class BehancePublishAttemptRequest(BaseModel):
    explicit_approval: bool = False
    auto_export_package_if_api_unavailable: bool = True


class BehancePublishAttemptResponse(BaseModel):
    project: BehanceProjectDetailResponse
    direct_api_published: bool
    exported_for_manual_upload: bool
    message: str
    export_download_url: Optional[str] = None
    behance_editor_url: str = "https://www.behance.net/portfolio/editor"


class BehancePublishLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: Optional[int] = None
    project_title: Optional[str] = None
    action: str
    status: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SmartAutoGroupResponse(BaseModel):
    total_posters_analyzed: int
    collections_created: int
    collections_updated: int
    groups: List[Dict[str, Any]]


class MergeCollectionsRequest(BaseModel):
    source_collection_ids: List[int] = Field(min_length=2)
    target_name: str = Field(min_length=2, max_length=200)
    target_category: str = "Social Media Campaigns"
    delete_sources: bool = False


class SplitCollectionRequest(BaseModel):
    source_collection_id: int
    new_collection_name: str = Field(min_length=2, max_length=200)
    new_category: str = "Social Media Campaigns"
    image_ids_to_move: List[int] = Field(min_length=1)


class BehancePortfolioOverviewResponse(BaseModel):
    account: BehanceAccountStatusResponse
    total_projects: int
    status_counts: Dict[str, int]
    total_posters_in_projects: int
    total_archived_posters: int
    recent_projects: List[BehanceProjectSummaryResponse]
    recent_logs: List[BehancePublishLogResponse]
