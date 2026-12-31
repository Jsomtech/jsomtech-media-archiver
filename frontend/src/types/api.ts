export interface CredentialSlotStatus {
  configured: boolean;
  source: 'database' | 'environment' | 'none';
  masked: string;
}

export interface ConnectionConfigStatus {
  app_id: CredentialSlotStatus;
  app_secret: CredentialSlotStatus;
  user_access_token: CredentialSlotStatus;
  page_id: CredentialSlotStatus;
  page_access_token: CredentialSlotStatus;
  graph_api_version: string;
  is_ready_for_download: boolean;
  facebook_page_url: string;
}

export interface TokenValidationResult {
  token_kind: 'user' | 'page';
  configured: boolean;
  valid: boolean;
  token_type?: string | null;
  owner_id?: string | null;
  owner_name?: string | null;
  expires_at?: string | null;
  is_never_expiring: boolean;
  granted_scopes: string[];
  missing_recommended_scopes: string[];
  message: string;
}

export interface PageProfileInfo {
  page_id: string;
  name?: string | null;
  username?: string | null;
  category?: string | null;
  about?: string | null;
  link?: string | null;
  picture_url?: string | null;
  fan_count?: number | null;
  followers_count?: number | null;
  last_synced_at?: string | null;
}

export interface DiscoveredPageItem {
  page_id: string;
  name: string;
  category?: string | null;
  link?: string | null;
  picture_url?: string | null;
  fan_count?: number | null;
  followers_count?: number | null;
  has_page_token: boolean;
}

export interface ConnectionTestResponse {
  connected: boolean;
  graph_api_version: string;
  app_credentials_configured: boolean;
  user_token: TokenValidationResult;
  page_token: TokenValidationResult;
  page_profile?: PageProfileInfo | null;
  api_coverage_notes: string[];
  checked_at: string;
}

export interface DownloadJob {
  id: number;
  job_uid: string;
  status: 'queued' | 'running' | 'paused' | 'completed' | 'cancelled' | 'failed' | 'interrupted';
  graph_api_version: string;
  pages_fetched: number;
  total_posts_scanned: number;
  image_posts_found: number;
  text_only_posts_skipped: number;
  total_images_found: number;
  images_downloaded: number;
  duplicates_skipped: number;
  failed_downloads: number;
  bytes_downloaded: number;
  max_posts_limit?: number | null;
  fetch_high_res: boolean;
  current_phase: string;
  current_item?: string | null;
  coverage_summary?: string | null;
  error_message?: string | null;
  has_checkpoint: boolean;
  started_at?: string | null;
  paused_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DownloadErrorItem {
  id: number;
  job_id?: number | null;
  fb_post_id?: string | null;
  error_type: string;
  error_code?: string | null;
  error_message: string;
  retry_count: number;
  resolved: boolean;
  created_at: string;
}

export interface DashboardOverview {
  is_configured: boolean;
  connected_page_name?: string | null;
  connected_page_id?: string | null;
  total_accessible_posts: number;
  total_image_posts: number;
  total_text_only_posts: number;
  total_downloaded_posters: number;
  total_downloaded_bytes: number;
  duplicate_images_detected: number;
  failed_downloads: number;
  pending_attachments: number;
  latest_activity: {
    job_uid?: string | null;
    status?: string | null;
    timestamp?: string | null;
    summary: string;
  };
  images_by_month: Array<{ month: string; downloaded: number; duplicates: number }>;
  posts_by_year: Array<{ year: string; total_posts: number; image_posts: number; text_only_posts: number }>;
  format_distribution: Array<{ format: string; count: number; bytes: number }>;
  download_stats: {
    downloaded: number;
    duplicates: number;
    failed: number;
    pending: number;
  };
  active_job?: DownloadJob | null;
}

export interface PostItem {
  id: number;
  fb_post_id: string;
  stable_uid: string;
  caption?: string | null;
  created_time?: string | null;
  publication_year?: number | null;
  publication_month?: number | null;
  permalink_url?: string | null;
  status_type?: string | null;
  has_images: boolean;
  is_text_only: boolean;
  image_count: number;
  downloaded_count: number;
  download_status: string;
  thumbnail_image_id?: number | null;
  thumbnail_url?: string | null;
}

export interface PaginatedPosts {
  items: PostItem[];
  total: number;
  page: number;
  page_size: number;
  counts: Record<string, number>;
}

export interface DownloadedImageItem {
  id: number;
  filename: string;
  relative_path: string;
  fb_post_id: string;
  fb_attachment_id?: string | null;
  caption?: string | null;
  publication_date?: string | null;
  publication_year?: number | null;
  publication_month?: number | null;
  facebook_post_url?: string | null;
  download_date: string;
  width: number;
  height: number;
  image_format: string;
  mime_type: string;
  file_size: number;
  sha256_hash: string;
  download_status: string;
  image_url: string;
  download_url: string;
}

export interface PaginatedImages {
  items: DownloadedImageItem[];
  total: number;
  page: number;
  page_size: number;
  filters: {
    years: number[];
    months: number[];
    formats: string[];
  };
}

export interface DuplicateRecord {
  id: number;
  sha256_hash: string;
  duplicate_type: string;
  status: string;
  duplicate_fb_post_id?: string | null;
  duplicate_fb_attachment_id?: string | null;
  duplicate_post_url?: string | null;
  notes?: string | null;
  detected_at: string;
  original_image: DownloadedImageItem;
}

export interface DuplicateSummary {
  total_duplicates: number;
  unique_duplicate_hashes: number;
  exact_images: number;
  duplicate_attachments: number;
  existing_files: number;
  latest_report_path?: string | null;
  items: DuplicateRecord[];
}

export interface CollectionSummary {
  id: number;
  name: string;
  slug: string;
  description?: string | null;
  category: string;
  is_suggested: boolean;
  behance_project_title?: string | null;
  behance_description_draft?: string | null;
  behance_tags?: string | null;
  image_count: number;
  cover_image_url?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CollectionImageItem {
  id: number;
  sort_order: number;
  caption_override?: string | null;
  added_at: string;
  image: DownloadedImageItem;
}

export interface CollectionDetail extends CollectionSummary {
  items: CollectionImageItem[];
}

export interface ExportJobItem {
  id: number;
  export_uid: string;
  export_type: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  total_files: number;
  processed_files: number;
  progress_percent: number;
  output_filename?: string | null;
  file_size: number;
  error_message?: string | null;
  download_url?: string | null;
  created_at: string;
  completed_at?: string | null;
}

export interface SettingsOverview {
  settings: Record<string, string>;
  archive_root: string;
  database_path: string;
  directories: Array<{
    name: string;
    path: string;
    file_count: number;
    total_bytes: number;
  }>;
  recent_logs: string[];
}

export type NavSection =
  | 'overview'
  | 'connection'
  | 'posts'
  | 'gallery'
  | 'downloader'
  | 'collections'
  | 'duplicates'
  | 'exports'
  | 'settings'
  | 'behance_portfolio'
  | 'chrome_assistant'
  | 'ai_builder'
  | 'cover_designer'
  | 'publishing_queue'
  | 'published_projects';

export type BehanceWorkflowStatus =
  | 'draft'
  | 'ai_processing'
  | 'ready_for_review'
  | 'approved'
  | 'ready_for_behance_upload'
  | 'upload_in_progress'
  | 'ready_to_publish'
  | 'published'
  | 'exported_for_manual_upload'
  | 'failed';

export interface BehanceCapabilityItem {
  feature: string;
  supported_via_official_api: boolean;
  mode: string;
  explanation: string;
}

export interface BehanceAccountStatus {
  connected: boolean;
  username?: string | null;
  display_name?: string | null;
  profile_url?: string | null;
  api_mode: string;
  connection_status: string;
  has_optional_api_token: boolean;
  masked_api_token: string;
  direct_api_publishing_supported: boolean;
  official_api_notice: string;
  capabilities: BehanceCapabilityItem[];
  last_checked_at?: string | null;
}

export interface BehanceShowcaseSection {
  section_id: string;
  heading: string;
  layout:
    | 'full_width'
    | 'two_up_grid'
    | 'three_up_grid'
    | 'device_mockup'
    | 'billboard_mockup'
    | 'before_after'
    | 'palette_plate'
    | 'text_only';
  narrative: string;
  image_ids: number[];
}

export interface BehanceProjectImageItem {
  id: number;
  sort_order: number;
  section_role: string;
  section_heading?: string | null;
  section_caption?: string | null;
  image: DownloadedImageItem;
}

export interface BehanceProjectSummary {
  id: number;
  project_uid: string;
  slug: string;
  source_collection_id?: number | null;
  source_collection_name?: string | null;
  title: string;
  category: string;
  campaign_name?: string | null;
  brand_or_client: string;
  visual_theme?: string | null;
  color_palette: string[];
  poster_dimensions_summary?: string | null;
  cover_template: string;
  cover_url?: string | null;
  status: BehanceWorkflowStatus;
  approved_by_user: boolean;
  approved_at?: string | null;
  behance_project_url?: string | null;
  published_at?: string | null;
  last_export_filename?: string | null;
  export_download_url?: string | null;
  last_exported_at?: string | null;
  image_count: number;
  created_at: string;
  updated_at: string;
}

export interface BehanceProjectDetail extends BehanceProjectSummary {
  related_materials: string[];
  introduction?: string | null;
  overview?: string | null;
  creative_objectives?: string | null;
  design_concept?: string | null;
  visual_direction?: string | null;
  showcase_sections: BehanceShowcaseSection[];
  final_presentation?: string | null;
  conclusion?: string | null;
  tags: string[];
  creative_fields: string[];
  ready_folder_path?: string | null;
  cover_config: Record<string, unknown>;
  last_error?: string | null;
  images: BehanceProjectImageItem[];
}

export interface ChromeStatusInfo {
  chrome_detected: boolean;
  chrome_path?: string | null;
  platform: string;
  uses_default_profile: boolean;
  target_url: string;
  extension_folder_path?: string | null;
  manual_instructions: string[];
}

export interface ChromeOpenResult {
  launched: boolean;
  method: string;
  chrome_detected: boolean;
  chrome_path?: string | null;
  url: string;
  uses_default_profile: boolean;
  message: string;
  manual_instructions: string[];
  project?: BehanceProjectDetail | null;
}

export interface PrepareUploadBundleResult {
  project: BehanceProjectDetail;
  zip_filename: string;
  zip_size_bytes: number;
  export_download_url: string;
  ready_folder_path: string;
  creative_fields: string[];
  plates_count: number;
  posters_count: number;
  validated_images_count: number;
  original_total_bytes: number;
  optimized_total_bytes: number;
  zip_integrity_ok: boolean;
  seamless_case_study_url?: string | null;
  seamless_case_study_bytes?: number;
  presentation_order: Array<{
    step: number;
    type: string;
    file: string;
    heading?: string;
    layout?: string;
    filename?: string;
    dimensions?: string;
  }>;
}

export interface BehancePublishLogItem {
  id: number;
  project_id?: number | null;
  project_title?: string | null;
  action: string;
  status: string;
  message: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface BehancePortfolioOverview {
  account: BehanceAccountStatus;
  total_projects: number;
  status_counts: Record<string, number>;
  total_posters_in_projects: number;
  total_archived_posters: number;
  recent_projects: BehanceProjectSummary[];
  recent_logs: BehancePublishLogItem[];
}

export interface BehancePublishAttemptResult {
  project: BehanceProjectDetail;
  direct_api_published: boolean;
  exported_for_manual_upload: boolean;
  message: string;
  export_download_url?: string | null;
  behance_editor_url: string;
}

export interface SmartAutoGroupResult {
  total_posters_analyzed: number;
  collections_created: number;
  collections_updated: number;
  groups: Array<{
    collection_id: number;
    name: string;
    category: string;
    matched_posters: number;
    newly_added: number;
  }>;
}
