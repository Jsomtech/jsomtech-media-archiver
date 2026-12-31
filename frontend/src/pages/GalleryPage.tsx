import React, { useEffect, useState } from 'react';
import {
  Check,
  CheckSquare,
  Copy,
  Download,
  ExternalLink,
  FolderPlus,
  Grid,
  Images,
  LayoutGrid,
  Maximize2,
  Search,
  Square,
  Trash2,
  X,
} from 'lucide-react';
import { api, formatBytes, formatDate, formatDateTime } from '../lib/api';
import type { CollectionSummary, DownloadedImageItem, PaginatedImages } from '../types/api';
import { ConfirmModal } from '../components/ConfirmModal';

const MONTH_NAMES = [
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];

export const GalleryPage: React.FC = () => {
  const [data, setData] = useState<PaginatedImages | null>(null);
  const [collections, setCollections] = useState<CollectionSummary[]>([]);
  const [loading, setLoading] = useState(true);

  const [viewMode, setViewMode] = useState<'grid' | 'masonry'>('masonry');
  const [search, setSearch] = useState('');
  const [year, setYear] = useState<string>('');
  const [month, setMonth] = useState<string>('');
  const [orientation, setOrientation] = useState<string>('');
  const [minWidth, setMinWidth] = useState<string>('');
  const [sort, setSort] = useState('newest');
  const [page, setPage] = useState(1);

  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [lightboxImg, setLightboxImg] = useState<DownloadedImageItem | null>(null);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [downloadingBulk, setDownloadingBulk] = useState(false);
  const [collectionTarget, setCollectionTarget] = useState<string>('');
  const [toast, setToast] = useState<string | null>(null);

  const loadGallery = async () => {
    setLoading(true);
    try {
      const res = await api.listGallery({
        search: search.trim() || undefined,
        year: year ? Number(year) : undefined,
        month: month ? Number(month) : undefined,
        orientation: orientation || undefined,
        min_width: minWidth ? Number(minWidth) : undefined,
        sort,
        page,
        page_size: 36,
      });
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGallery();
  }, [search, year, month, orientation, minWidth, sort, page]);

  useEffect(() => {
    api.listCollections().then(setCollections).catch(() => {});
  }, []);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const selectAllOnPage = () => {
    if (!data) return;
    const ids = data.items.map((i) => i.id);
    const allSelected = ids.every((id) => selectedIds.includes(id));
    if (allSelected) {
      setSelectedIds((prev) => prev.filter((id) => !ids.includes(id)));
    } else {
      setSelectedIds((prev) => Array.from(new Set([...prev, ...ids])));
    }
  };

  const copyPostUrl = async (img: DownloadedImageItem) => {
    if (!img.facebook_post_url) return;
    await navigator.clipboard.writeText(img.facebook_post_url);
    setCopiedId(img.id);
    showToast('Copied original Facebook post URL.');
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleBulkDownload = async () => {
    if (selectedIds.length === 0) return;
    setDownloadingBulk(true);
    try {
      await api.bulkDownloadImages(selectedIds);
      showToast(`Downloaded ZIP with ${selectedIds.length} poster(s).`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Bulk download failed.');
    } finally {
      setDownloadingBulk(false);
    }
  };

  const handleBulkDelete = async () => {
    if (selectedIds.length === 0) return;
    setDeleting(true);
    try {
      const res = await api.bulkDeleteImages(selectedIds, true);
      setSelectedIds([]);
      setShowDeleteModal(false);
      showToast(`Deleted ${res.deleted_count} archived poster(s).`);
      loadGallery();
    } finally {
      setDeleting(false);
    }
  };

  const handleAddToCollection = async (idsToAdd: number[], colIdStr?: string) => {
    const cid = Number(colIdStr || collectionTarget);
    if (!cid || idsToAdd.length === 0) return;
    try {
      await api.addImagesToCollection(cid, idsToAdd);
      const colName = collections.find((c) => c.id === cid)?.name || 'collection';
      showToast(`Added ${idsToAdd.length} poster(s) to "${colName}".`);
      setCollectionTarget('');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to add to collection.');
    }
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">Image Gallery</h1>
          <p className="text-sm text-slate-600">
            Browse, preview, filter, and organize your archived JSOMTECH graphic posters.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
            <button
              onClick={() => setViewMode('grid')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                viewMode === 'grid'
                  ? 'bg-[#002244] text-white'
                  : 'text-slate-600 hover:text-[#002244]'
              }`}
            >
              <Grid className="h-3.5 w-3.5" />
              Grid
            </button>
            <button
              onClick={() => setViewMode('masonry')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                viewMode === 'masonry'
                  ? 'bg-[#002244] text-white'
                  : 'text-slate-600 hover:text-[#002244]'
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" />
              Masonry
            </button>
          </div>
        </div>
      </div>

      {toast && (
        <div className="rounded-xl bg-[#002244] px-4 py-2.5 text-xs font-semibold text-[#97F827] shadow-md">
          {toast}
        </div>
      )}

      {/* Search & Filters Bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-card space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
              placeholder="Search filename or caption..."
              className="w-full rounded-xl border border-slate-200 pl-10 pr-3 py-2 text-sm focus:border-[#002244] focus:outline-none"
            />
          </div>

          <select
            value={year}
            onChange={(e) => {
              setPage(1);
              setYear(e.target.value);
            }}
            className="rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700"
          >
            <option value="">All Years</option>
            {(data?.filters.years || []).map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>

          <select
            value={month}
            onChange={(e) => {
              setPage(1);
              setMonth(e.target.value);
            }}
            className="rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700"
          >
            <option value="">All Months</option>
            {MONTH_NAMES.map((m, i) => (
              <option key={m} value={i + 1}>
                {String(i + 1).padStart(2, '0')} — {m}
              </option>
            ))}
          </select>

          <select
            value={orientation}
            onChange={(e) => {
              setPage(1);
              setOrientation(e.target.value);
            }}
            className="rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700"
          >
            <option value="">All Dimensions</option>
            <option value="square">Square (1:1)</option>
            <option value="landscape">Landscape (W &gt; H)</option>
            <option value="portrait">Portrait (H &gt; W)</option>
          </select>

          <select
            value={sort}
            onChange={(e) => {
              setPage(1);
              setSort(e.target.value);
            }}
            className="rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700"
          >
            <option value="newest">Sort: Newest First</option>
            <option value="oldest">Sort: Oldest First</option>
            <option value="largest">Sort: Largest File</option>
            <option value="filename_asc">Sort: Filename A–Z</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100 text-xs text-slate-600">
          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex items-center gap-2">
              <span className="font-medium">Min Width (px):</span>
              <input
                type="number"
                min={0}
                step={100}
                value={minWidth}
                onChange={(e) => {
                  setPage(1);
                  setMinWidth(e.target.value);
                }}
                placeholder="e.g. 1080"
                className="w-24 rounded-lg border border-slate-200 px-2.5 py-1 text-xs"
              />
            </label>
            <button
              onClick={selectAllOnPage}
              disabled={!data || data.items.length === 0}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 font-semibold text-[#002244] hover:bg-slate-50 disabled:opacity-40"
            >
              <CheckSquare className="h-3.5 w-3.5" />
              Toggle Select Page
            </button>
          </div>
          <span>
            Showing <strong>{data?.items.length ?? 0}</strong> of{' '}
            <strong>{data?.total ?? 0}</strong> archived poster(s)
          </span>
        </div>
      </div>

      {/* Multi-Select Bulk Action Bar */}
      {selectedIds.length > 0 && (
        <div className="sticky top-16 z-20 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#002244] px-5 py-3.5 text-white shadow-elevated">
          <div className="flex items-center gap-3 text-sm font-bold">
            <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-[#97F827] px-2 text-xs font-extrabold text-[#002244]">
              {selectedIds.length}
            </span>
            <span>poster(s) selected</span>
            <button
              onClick={() => setSelectedIds([])}
              className="text-xs font-medium text-slate-300 underline hover:text-white"
            >
              Clear
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-1.5">
              <select
                value={collectionTarget}
                onChange={(e) => {
                  setCollectionTarget(e.target.value);
                  if (e.target.value) handleAddToCollection(selectedIds, e.target.value);
                }}
                className="rounded-xl bg-[#1A2853] border border-white/15 px-3 py-2 text-xs font-semibold text-white"
              >
                <option value="">+ Add to Behance Collection...</option>
                {collections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <button
              onClick={handleBulkDownload}
              disabled={downloadingBulk}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#97F827] px-3.5 py-2 text-xs font-extrabold text-[#002244] hover:bg-[#a9ff47] disabled:opacity-60"
            >
              <Download className="h-3.5 w-3.5" />
              {downloadingBulk ? 'Zipping...' : 'Bulk Download ZIP'}
            </button>
            <button
              onClick={() => setShowDeleteModal(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-rose-700"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete Selected
            </button>
          </div>
        </div>
      )}

      {/* Gallery Grid / Masonry */}
      {loading ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-14 text-center text-sm text-slate-500">
          Loading archived posters...
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-16 text-center shadow-card">
          <Images className="mx-auto h-12 w-12 text-slate-300" />
          <h3 className="mt-3 text-base font-bold text-[#002244]">No archived posters found</h3>
          <p className="mt-1 text-sm text-slate-500 max-w-md mx-auto">
            Download posters from your connected JSOMTECH Facebook Page in Bulk Downloader, or
            clear your active search filters.
          </p>
        </div>
      ) : (
        <div
          className={
            viewMode === 'masonry'
              ? 'masonry-grid'
              : 'grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'
          }
        >
          {data.items.map((img) => {
            const isSelected = selectedIds.includes(img.id);
            return (
              <div
                key={img.id}
                className={`${
                  viewMode === 'masonry' ? 'masonry-item' : ''
                } group overflow-hidden rounded-2xl border bg-white shadow-card transition hover:shadow-elevated ${
                  isSelected ? 'border-[#002244] ring-2 ring-[#97F827]' : 'border-slate-200'
                }`}
              >
                <div className="relative bg-slate-100">
                  <img
                    src={img.image_url}
                    alt={img.filename}
                    loading="lazy"
                    onClick={() => setLightboxImg(img)}
                    className={`w-full cursor-pointer object-cover ${
                      viewMode === 'grid' ? 'aspect-square' : 'h-auto'
                    }`}
                  />

                  {/* Select Checkbox */}
                  <button
                    onClick={() => toggleSelect(img.id)}
                    aria-label={`Select ${img.filename}`}
                    className={`absolute left-3 top-3 flex h-7 w-7 items-center justify-center rounded-lg shadow-sm transition ${
                      isSelected
                        ? 'bg-[#97F827] text-[#002244]'
                        : 'bg-[#002244]/75 text-white opacity-90 hover:bg-[#002244]'
                    }`}
                  >
                    {isSelected ? <Check className="h-4 w-4 stroke-[3]" /> : <Square className="h-4 w-4" />}
                  </button>

                  {/* Fullscreen Preview */}
                  <button
                    onClick={() => setLightboxImg(img)}
                    className="absolute right-3 top-3 flex h-7 w-7 items-center justify-center rounded-lg bg-[#002244]/75 text-white opacity-0 transition group-hover:opacity-100 hover:bg-[#002244]"
                    title="Full-screen preview"
                  >
                    <Maximize2 className="h-3.5 w-3.5" />
                  </button>

                  <span className="absolute bottom-2.5 right-2.5 rounded-md bg-[#002244]/85 px-2 py-0.5 text-[10px] font-bold text-[#97F827] backdrop-blur-sm">
                    {img.width}×{img.height} • {img.image_format}
                  </span>
                </div>

                <div className="p-3.5 space-y-2">
                  <div className="truncate font-mono text-xs font-bold text-[#002244]" title={img.filename}>
                    {img.filename}
                  </div>
                  <p className="line-clamp-2 text-xs text-slate-600 min-h-[2rem]">
                    {img.caption || <span className="italic text-slate-400">No caption</span>}
                  </p>
                  <div className="flex items-center justify-between text-[11px] text-slate-500 pt-1 border-t border-slate-100">
                    <span>{formatDate(img.publication_date)}</span>
                    <span>{formatBytes(img.file_size)}</span>
                  </div>
                  <div className="flex items-center gap-1.5 pt-1">
                    <a
                      href={img.download_url}
                      className="flex-1 inline-flex items-center justify-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1.5 text-[11px] font-semibold text-[#002244] hover:bg-[#002244] hover:text-white transition"
                    >
                      <Download className="h-3 w-3" />
                      Download
                    </a>
                    {img.facebook_post_url && (
                      <button
                        onClick={() => copyPostUrl(img)}
                        title="Copy original Facebook post URL"
                        className="inline-flex items-center justify-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 hover:bg-slate-50"
                      >
                        {copiedId === img.id ? (
                          <Check className="h-3 w-3 text-emerald-600" />
                        ) : (
                          <Copy className="h-3 w-3" />
                        )}
                        URL
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-slate-600">
          <span>
            Page <strong>{page}</strong> of <strong>{totalPages}</strong>
          </span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-semibold disabled:opacity-40"
            >
              Previous
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-semibold disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}

      {/* Full-Screen Preview Modal */}
      {lightboxImg && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/85 p-4 backdrop-blur-md">
          <div className="relative flex max-h-[92vh] w-full max-w-6xl flex-col lg:flex-row overflow-hidden rounded-2xl bg-white shadow-2xl">
            <button
              onClick={() => setLightboxImg(null)}
              className="absolute right-3 top-3 z-10 rounded-full bg-[#002244]/85 p-2 text-white hover:bg-[#002244]"
            >
              <X className="h-5 w-5" />
            </button>

            <div className="flex-1 bg-[#001730] flex items-center justify-center p-4 overflow-auto min-h-[300px]">
              <img
                src={lightboxImg.image_url}
                alt={lightboxImg.filename}
                className="max-h-[82vh] max-w-full rounded-lg object-contain shadow-2xl"
              />
            </div>

            <div className="w-full lg:w-96 shrink-0 overflow-y-auto p-6 space-y-4 bg-white border-t lg:border-t-0 lg:border-l border-slate-200">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-widest text-[#1A2853]">
                  Archived Poster Details
                </span>
                <h3 className="mt-1 break-all font-mono text-sm font-bold text-[#002244]">
                  {lightboxImg.filename}
                </h3>
              </div>

              <div className="rounded-xl bg-slate-50 p-3.5 text-xs text-slate-700 leading-relaxed max-h-40 overflow-y-auto">
                {lightboxImg.caption || <span className="italic text-slate-400">No original caption</span>}
              </div>

              <dl className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-lg bg-slate-50 p-2.5">
                  <dt className="text-slate-400">Dimensions</dt>
                  <dd className="font-bold text-[#002244]">
                    {lightboxImg.width} × {lightboxImg.height} px
                  </dd>
                </div>
                <div className="rounded-lg bg-slate-50 p-2.5">
                  <dt className="text-slate-400">Format & Size</dt>
                  <dd className="font-bold text-[#002244]">
                    {lightboxImg.image_format} • {formatBytes(lightboxImg.file_size)}
                  </dd>
                </div>
                <div className="rounded-lg bg-slate-50 p-2.5">
                  <dt className="text-slate-400">Published</dt>
                  <dd className="font-semibold text-slate-700">
                    {formatDateTime(lightboxImg.publication_date)}
                  </dd>
                </div>
                <div className="rounded-lg bg-slate-50 p-2.5">
                  <dt className="text-slate-400">Downloaded</dt>
                  <dd className="font-semibold text-slate-700">
                    {formatDateTime(lightboxImg.download_date)}
                  </dd>
                </div>
              </dl>

              <div className="text-[11px] space-y-1">
                <div className="text-slate-400 font-semibold">SHA-256 Digest</div>
                <div className="break-all rounded-lg bg-slate-100 p-2 font-mono text-[10px] text-slate-700">
                  {lightboxImg.sha256_hash}
                </div>
                <div className="text-slate-400 font-semibold pt-1">Archive Relative Path</div>
                <div className="break-all font-mono text-[10px] text-slate-600">
                  {lightboxImg.relative_path}
                </div>
              </div>

              {/* Quick Add to Collection */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  <FolderPlus className="inline h-3.5 w-3.5 mr-1" />
                  Add to Behance Collection
                </label>
                <select
                  defaultValue=""
                  onChange={(e) => {
                    if (e.target.value) {
                      handleAddToCollection([lightboxImg.id], e.target.value);
                      e.target.value = '';
                    }
                  }}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-[#002244]"
                >
                  <option value="">Choose a collection...</option>
                  {collections.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-2 pt-2">
                <a
                  href={lightboxImg.download_url}
                  className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#002244] px-4 py-2.5 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
                >
                  <Download className="h-4 w-4" />
                  Download Original File
                </a>
                {lightboxImg.facebook_post_url && (
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      onClick={() => copyPostUrl(lightboxImg)}
                      className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-[#002244] hover:bg-slate-50"
                    >
                      <Copy className="h-3.5 w-3.5" />
                      Copy FB URL
                    </button>
                    <a
                      href={lightboxImg.facebook_post_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-[#002244] hover:bg-slate-50"
                    >
                      Open Post
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={showDeleteModal}
        title={`Delete ${selectedIds.length} Archived Poster(s)?`}
        description="This permanently removes the selected poster files from your local JSOMTECH_MEDIA_ARCHIVE directory and marks them deleted in SQLite. You can re-archive them later if still published on Facebook."
        confirmLabel="Delete Permanently"
        danger
        busy={deleting}
        onConfirm={handleBulkDelete}
        onCancel={() => setShowDeleteModal(false)}
      />
    </div>
  );
};
