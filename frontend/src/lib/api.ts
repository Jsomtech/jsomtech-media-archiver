import type {
  BehanceAccountStatus,
  BehancePortfolioOverview,
  BehanceProjectDetail,
  BehanceProjectSummary,
  BehancePublishAttemptResult,
  BehancePublishLogItem,
  ChromeOpenResult,
  ChromeStatusInfo,
  CollectionDetail,
  CollectionSummary,
  ConnectionConfigStatus,
  ConnectionTestResponse,
  DashboardOverview,
  DiscoveredPageItem,
  DownloadErrorItem,
  DownloadJob,
  DuplicateSummary,
  ExportJobItem,
  PageProfileInfo,
  PaginatedImages,
  PaginatedPosts,
  PrepareUploadBundleResult,
  SettingsOverview,
  SmartAutoGroupResult,
} from '../types/api';

const API_BASE = '/api';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        message = typeof errBody.detail === 'string' ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }

  return res.json() as Promise<T>;
}

export function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const exp = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const val = bytes / Math.pow(1024, exp);
  return `${val >= 100 ? val.toFixed(0) : val >= 10 ? val.toFixed(1) : val.toFixed(2)} ${units[exp]}`;
}

export function formatDate(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function formatDateTime(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export const api = {
  // Dashboard
  getDashboardOverview: () => request<DashboardOverview>('/dashboard/overview'),

  // Connection
  getConnectionStatus: () => request<ConnectionConfigStatus>('/connection/status'),
  getStoredPage: () => request<PageProfileInfo | null>('/connection/page'),
  saveCredentials: (payload: Record<string, unknown>) =>
    request<ConnectionConfigStatus>('/connection/credentials', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  testConnection: () =>
    request<ConnectionTestResponse>('/connection/test', { method: 'POST' }),
  discoverPages: () => request<DiscoveredPageItem[]>('/connection/discover-pages'),
  selectDiscoveredPage: (pageId: string) =>
    request<ConnectionConfigStatus>('/connection/select-page', {
      method: 'POST',
      body: JSON.stringify({ page_id: pageId }),
    }),

  // Posts
  listPosts: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    return request<PaginatedPosts>(`/posts?${qs.toString()}`);
  },

  // Gallery
  listGallery: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    return request<PaginatedImages>(`/gallery?${qs.toString()}`);
  },
  bulkDeleteImages: (imageIds: number[], deleteFilesFromDisk = true) =>
    request<{ deleted_count: number }>('/gallery/bulk-delete', {
      method: 'POST',
      body: JSON.stringify({
        image_ids: imageIds,
        delete_files_from_disk: deleteFilesFromDisk,
        confirm: true,
      }),
    }),
  bulkDownloadImages: async (imageIds: number[]) => {
    const res = await fetch(`${API_BASE}/gallery/bulk-download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ image_ids: imageIds }),
    });
    if (!res.ok) throw new Error('Failed to build bulk ZIP download.');
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `JSOMTECH_SELECTED_${imageIds.length}_POSTERS.zip`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  // Downloader
  getDownloaderStatus: () =>
    request<{ is_running: boolean; active_job_id: number | null; latest_job: DownloadJob | null }>(
      '/downloader/status'
    ),
  startDownload: (payload: { max_posts_limit?: number | null; fetch_high_res?: boolean }) =>
    request<DownloadJob>('/downloader/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  pauseDownload: () => request<DownloadJob>('/downloader/pause', { method: 'POST' }),
  resumeDownload: (jobId: number) =>
    request<DownloadJob>(`/downloader/resume/${jobId}`, { method: 'POST' }),
  cancelDownload: () => request<DownloadJob>('/downloader/cancel', { method: 'POST' }),
  retryFailedDownloads: () =>
    request<DownloadJob>('/downloader/retry-failed', { method: 'POST' }),
  listDownloadJobs: () => request<DownloadJob[]>('/downloader/jobs'),
  listDownloadErrors: (unresolvedOnly = false) =>
    request<DownloadErrorItem[]>(`/downloader/errors?unresolved_only=${unresolvedOnly}`),

  // Duplicates
  listDuplicates: () => request<DuplicateSummary>('/duplicates'),
  cleanupDuplicates: (duplicateIds: number[], action: 'mark_reviewed' | 'remove_records') =>
    request<{ affected: number; action: string }>('/duplicates/cleanup', {
      method: 'POST',
      body: JSON.stringify({ duplicate_ids: duplicateIds, action, confirm: true }),
    }),

  // Collections & Behance Preparation
  listCollections: () => request<CollectionSummary[]>('/collections'),
  getCollection: (id: number) => request<CollectionDetail>(`/collections/${id}`),
  createCollection: (payload: Record<string, unknown>) =>
    request<CollectionDetail>('/collections', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateCollection: (id: number, payload: Record<string, unknown>) =>
    request<CollectionDetail>(`/collections/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteCollection: (id: number) =>
    request<{ deleted: boolean }>(`/collections/${id}`, { method: 'DELETE' }),
  addImagesToCollection: (id: number, imageIds: number[]) =>
    request<CollectionDetail>(`/collections/${id}/images`, {
      method: 'POST',
      body: JSON.stringify({ image_ids: imageIds }),
    }),
  removeImageFromCollection: (id: number, imageId: number) =>
    request<CollectionDetail>(`/collections/${id}/images/${imageId}`, { method: 'DELETE' }),
  reorderCollection: (id: number, orderedImageIds: number[]) =>
    request<CollectionDetail>(`/collections/${id}/reorder`, {
      method: 'PUT',
      body: JSON.stringify({ ordered_image_ids: orderedImageIds }),
    }),
  generateBehanceDraft: (id: number) =>
    request<CollectionDetail>(`/collections/${id}/generate-draft`, { method: 'POST' }),
  exportCollectionZip: (id: number) =>
    request<ExportJobItem>(`/collections/${id}/export-zip`, { method: 'POST' }),

  // Exports
  listExports: () => request<ExportJobItem[]>('/exports'),
  getExportStatus: (id: number) => request<ExportJobItem>(`/exports/${id}`),
  createExport: (payload: {
    export_type: string;
    year?: number | null;
    month?: number | null;
    image_ids?: number[] | null;
    collection_id?: number | null;
  }) =>
    request<ExportJobItem>('/exports', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteExport: (id: number) =>
    request<{ deleted: boolean }>(`/exports/${id}`, { method: 'DELETE' }),

  // Settings
  getSettings: () => request<SettingsOverview>('/settings'),
  updateSettings: (payload: Record<string, unknown>) =>
    request<SettingsOverview>('/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // Behance Portfolio Automation (separate from Facebook integration)
  getBehanceOverview: () => request<BehancePortfolioOverview>('/behance/overview'),
  getBehanceAccount: () => request<BehanceAccountStatus>('/behance/account'),
  connectBehanceAccount: (payload: Record<string, unknown>) =>
    request<BehanceAccountStatus>('/behance/account', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  verifyBehanceAccount: () =>
    request<{
      account: BehanceAccountStatus;
      profile_reachable: boolean;
      profile_http_status?: number | null;
      profile_check_note: string;
      direct_api_publishing_supported: boolean;
      official_api_notice: string;
    }>('/behance/account/verify', { method: 'POST' }),
  autoGroupSmartCollections: () =>
    request<SmartAutoGroupResult>('/behance/smart-collections/auto-group', {
      method: 'POST',
    }),
  mergeSmartCollections: (payload: {
    source_collection_ids: number[];
    target_name: string;
    target_category: string;
    delete_sources: boolean;
  }) =>
    request<CollectionSummary>('/behance/smart-collections/merge', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  splitSmartCollection: (payload: {
    source_collection_id: number;
    new_collection_name: string;
    new_category: string;
    image_ids_to_move: number[];
  }) =>
    request<{ source_collection: CollectionSummary; new_collection: CollectionSummary }>(
      '/behance/smart-collections/split',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    ),
  listBehanceProjects: (params?: { status?: string; category?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.category) qs.set('category', params.category);
    if (params?.search) qs.set('search', params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<BehanceProjectSummary[]>(`/behance/projects${suffix}`);
  },
  aiBuildBehanceProject: (payload: Record<string, unknown>) =>
    request<BehanceProjectDetail>('/behance/projects/ai-build', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getBehanceProject: (id: number) => request<BehanceProjectDetail>(`/behance/projects/${id}`),
  updateBehanceProject: (id: number, payload: Record<string, unknown>) =>
    request<BehanceProjectDetail>(`/behance/projects/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteBehanceProject: (id: number) =>
    request<{ deleted: boolean }>(`/behance/projects/${id}`, { method: 'DELETE' }),
  generateBehanceCover: (id: number, payload: Record<string, unknown>) =>
    request<BehanceProjectDetail>(`/behance/projects/${id}/cover`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  transitionBehanceProjectStatus: (
    id: number,
    payload: {
      target_status: string;
      explicit_approval?: boolean;
      behance_project_url?: string;
      note?: string;
    }
  ) =>
    request<BehanceProjectDetail>(`/behance/projects/${id}/status`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  publishBehanceProject: (
    id: number,
    payload: { explicit_approval: boolean; auto_export_package_if_api_unavailable?: boolean }
  ) =>
    request<BehancePublishAttemptResult>(`/behance/projects/${id}/publish`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  exportBehanceProjectZip: (id: number) =>
    request<BehanceProjectDetail>(`/behance/projects/${id}/export`, { method: 'POST' }),
  listBehanceLogs: (projectId?: number) =>
    request<BehancePublishLogItem[]>(
      projectId ? `/behance/logs?project_id=${projectId}` : '/behance/logs'
    ),

  // Chrome Behance Upload Assistant (Windows default profile)
  getChromeStatus: () => request<ChromeStatusInfo>('/behance/chrome/status'),
  openChromeEditor: (targetUrl = 'https://www.behance.net/portfolio/editor') =>
    request<ChromeOpenResult>('/behance/chrome/open-editor', {
      method: 'POST',
      body: JSON.stringify({ target_url: targetUrl }),
    }),
  prepareChromeUploadBundle: (projectId: number, explicitApproval = true) =>
    request<PrepareUploadBundleResult>(`/behance/projects/${projectId}/prepare-upload`, {
      method: 'POST',
      body: JSON.stringify({ explicit_approval: explicitApproval }),
    }),
  openChromeForProject: (
    projectId: number,
    targetUrl = 'https://www.behance.net/portfolio/editor'
  ) =>
    request<ChromeOpenResult>(`/behance/projects/${projectId}/open-chrome`, {
      method: 'POST',
      body: JSON.stringify({ target_url: targetUrl }),
    }),
  openExportFolderInExplorer: (projectId: number) =>
    request<{ opened: boolean; folder_path: string; message: string }>(
      `/behance/projects/${projectId}/open-export-folder`,
      { method: 'POST' }
    ),
  openExtensionFolderInExplorer: () =>
    request<{ opened: boolean; folder_path: string; message: string }>(
      '/behance/chrome/open-extension-folder',
      { method: 'POST' }
    ),
};
