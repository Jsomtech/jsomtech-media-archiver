import React, { useEffect, useState } from 'react';
import {
  Calendar,
  CheckSquare,
  Download,
  FileArchive,
  FileSpreadsheet,
  FolderTree,
  PackageCheck,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { api, formatBytes, formatDateTime } from '../lib/api';
import type { BehanceProjectSummary, DownloadedImageItem, ExportJobItem } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

const EXPORT_MODES = [
  {
    id: 'all_zip',
    badge: 'Option A',
    title: 'All Downloaded Images (Single ZIP)',
    description: 'Flat high-speed ZIP containing every archived poster file in original quality.',
    icon: FileArchive,
  },
  {
    id: 'by_year',
    badge: 'Option B',
    title: 'Images Grouped by Year',
    description: 'Organized into YYYY/ folders (filter to one year or export all years).',
    icon: Calendar,
  },
  {
    id: 'by_month',
    badge: 'Option C',
    title: 'Images Grouped by Month',
    description: 'Structured into YYYY/MM/ monthly folders matching your archive timeline.',
    icon: FolderTree,
  },
  {
    id: 'selected',
    badge: 'Option D',
    title: 'Selected Images Only',
    description: 'Pick specific posters below to bundle into a targeted ZIP package.',
    icon: CheckSquare,
  },
  {
    id: 'with_csv',
    badge: 'Option E',
    title: 'Images + Metadata CSV',
    description: 'Includes Images/ alongside Metadata/archive_metadata.csv with full dimensions & SHA-256.',
    icon: FileSpreadsheet,
  },
  {
    id: 'complete_archive',
    badge: 'Option F',
    title: 'Complete Archive Bundle',
    description: 'Full portable backup: Posters/YYYY/MM/, Metadata CSV + JSON, and Duplicate Reports.',
    icon: PackageCheck,
  },
];

export const ExportsPage: React.FC = () => {
  const [selectedMode, setSelectedMode] = useState('complete_archive');
  const [year, setYear] = useState<string>('');
  const [month, setMonth] = useState<string>('');
  const [availableYears, setAvailableYears] = useState<number[]>([]);
  const [pickableImages, setPickableImages] = useState<DownloadedImageItem[]>([]);
  const [pickedIds, setPickedIds] = useState<number[]>([]);

  const [exportsList, setExportsList] = useState<ExportJobItem[]>([]);
  const [behancePackages, setBehancePackages] = useState<BehanceProjectSummary[]>([]);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadExports = async () => {
    const [jobs, gallery, bProjs] = await Promise.all([
      api.listExports(),
      api.listGallery({ page: 1, page_size: 100 }),
      api.listBehanceProjects(),
    ]);
    setExportsList(jobs);
    setAvailableYears(gallery.filters.years);
    setPickableImages(gallery.items);
    setBehancePackages(bProjs.filter((p) => Boolean(p.export_download_url)));
  };

  useEffect(() => {
    loadExports().catch(() => {});
  }, []);

  // Poll active queued/running export jobs for smooth progress updates
  useEffect(() => {
    const hasActive = exportsList.some((e) => e.status === 'queued' || e.status === 'running');
    if (!hasActive) return;
    const timer = setInterval(() => {
      api.listExports().then(setExportsList).catch(() => {});
    }, 900);
    return () => clearInterval(timer);
  }, [exportsList]);

  const handleStartExport = async () => {
    setCreating(true);
    setError(null);
    try {
      const job = await api.createExport({
        export_type: selectedMode,
        year: year ? Number(year) : null,
        month: month ? Number(month) : null,
        image_ids: selectedMode === 'selected' ? pickedIds : null,
      });
      setExportsList((prev) => [job, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start export.');
    } finally {
      setCreating(false);
    }
  };

  const handleDeleteExport = async (id: number) => {
    await api.deleteExport(id);
    setExportsList((prev) => prev.filter((e) => e.id !== id));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">Export Center</h1>
          <p className="text-sm text-slate-600">
            Memory-safe streaming ZIP packaging and metadata CSV reports for backup & portfolio reuse.
          </p>
        </div>

        <a
          href="/api/exports/metadata/csv"
          className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#002244]/20 bg-white px-4 py-2.5 text-xs font-bold text-[#002244] shadow-sm hover:bg-slate-50"
        >
          <FileSpreadsheet className="h-4 w-4 text-[#1A2853]" />
          Download Metadata CSV Directly
        </a>
      </div>

      {/* 6 Export Option Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {EXPORT_MODES.map((mode) => {
          const Icon = mode.icon;
          const active = selectedMode === mode.id;
          return (
            <button
              key={mode.id}
              onClick={() => setSelectedMode(mode.id)}
              className={`text-left rounded-2xl border p-5 transition ${
                active
                  ? 'border-[#002244] bg-[#002244] text-white shadow-elevated'
                  : 'border-slate-200 bg-white text-[#002244] hover:border-[#1A2853]/40 shadow-card'
              }`}
            >
              <div className="flex items-center justify-between">
                <span
                  className={`rounded-md px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider ${
                    active ? 'bg-[#97F827] text-[#002244]' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {mode.badge}
                </span>
                <Icon className={`h-5 w-5 ${active ? 'text-[#97F827]' : 'text-[#1A2853]'}`} />
              </div>
              <h3 className="mt-3 text-sm font-bold">{mode.title}</h3>
              <p className={`mt-1 text-xs leading-relaxed ${active ? 'text-slate-300' : 'text-slate-500'}`}>
                {mode.description}
              </p>
            </button>
          );
        })}
      </div>

      {/* Contextual Export Parameters + Trigger */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-wrap items-center gap-4">
            {(selectedMode === 'by_year' || selectedMode === 'by_month') && (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Filter Year (optional)
                </label>
                <select
                  value={year}
                  onChange={(e) => setYear(e.target.value)}
                  className="rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                >
                  <option value="">All Years</option>
                  {availableYears.map((y) => (
                    <option key={y} value={y}>
                      {y}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {selectedMode === 'by_month' && (
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Filter Month (optional)
                </label>
                <select
                  value={month}
                  onChange={(e) => setMonth(e.target.value)}
                  className="rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                >
                  <option value="">All Months</option>
                  {Array.from({ length: 12 }, (_, idx) => idx + 1).map((m) => (
                    <option key={m} value={m}>
                      Month {String(m).padStart(2, '0')}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <button
            onClick={handleStartExport}
            disabled={creating || (selectedMode === 'selected' && pickedIds.length === 0)}
            className="inline-flex items-center gap-2 rounded-xl bg-[#97F827] px-6 py-3 text-sm font-extrabold text-[#002244] shadow-sm hover:bg-[#a9ff47] disabled:opacity-50"
          >
            <FileArchive className="h-4 w-4" />
            {creating ? 'Building ZIP Archive...' : 'Generate Streaming ZIP Export'}
          </button>
        </div>

        {/* Inline Poster Picker for Mode D */}
        {selectedMode === 'selected' && (
          <div className="border-t border-slate-100 pt-4">
            <div className="flex items-center justify-between mb-3 text-xs">
              <span className="font-bold text-[#002244]">
                Select Posters to Include ({pickedIds.length} selected)
              </span>
              {pickedIds.length > 0 && (
                <button
                  onClick={() => setPickedIds([])}
                  className="text-slate-500 underline"
                >
                  Clear Selection
                </button>
              )}
            </div>
            {pickableImages.length === 0 ? (
              <p className="text-xs text-slate-500">No archived images available yet.</p>
            ) : (
              <div className="grid grid-cols-3 sm:grid-cols-6 gap-2.5 max-h-64 overflow-y-auto pr-1">
                {pickableImages.map((img) => {
                  const chosen = pickedIds.includes(img.id);
                  return (
                    <button
                      key={img.id}
                      type="button"
                      onClick={() =>
                        setPickedIds((prev) =>
                          prev.includes(img.id)
                            ? prev.filter((x) => x !== img.id)
                            : [...prev, img.id]
                        )
                      }
                      className={`overflow-hidden rounded-xl border-2 ${
                        chosen ? 'border-[#97F827] ring-2 ring-[#002244]' : 'border-slate-200'
                      }`}
                    >
                      <img
                        src={img.image_url}
                        alt={img.filename}
                        className="aspect-square w-full object-cover"
                      />
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
            {error}
          </div>
        )}
      </div>

      {/* Behance-Ready Portfolio ZIP Packages */}
      {behancePackages.length > 0 && (
        <div className="rounded-2xl border border-[#002244]/20 bg-white shadow-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 bg-[#002244] px-5 py-3.5 text-white">
            <h3 className="text-sm font-bold text-[#97F827]">
              Behance-Ready Portfolio Upload Packages ({behancePackages.length})
            </h3>
            <span className="text-[11px] text-slate-300">
              Includes Retina Cover + 1400px Plates + Original Posters + Copy + README
            </span>
          </div>
          <div className="divide-y divide-slate-100">
            {behancePackages.map((bp) => (
              <div
                key={bp.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 sm:px-5"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-[#002244] truncate">{bp.title}</span>
                    <StatusBadge status={bp.status} />
                  </div>
                  <div className="text-xs text-slate-500 font-mono mt-0.5">
                    {bp.last_export_filename} • {bp.image_count} poster(s) • Exported{' '}
                    {formatDateTime(bp.last_exported_at)}
                  </div>
                </div>
                {bp.export_download_url && (
                  <a
                    href={bp.export_download_url}
                    className="shrink-0 inline-flex items-center gap-1.5 rounded-xl bg-[#97F827] px-4 py-2 text-xs font-extrabold text-[#002244] hover:bg-[#a9ff47]"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download Behance ZIP
                  </a>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Export Jobs & Direct Download List */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-card overflow-hidden">
        <div className="border-b border-slate-100 px-5 py-4">
          <h3 className="text-base font-bold text-[#002244]">Generated ZIP Archives</h3>
        </div>
        {exportsList.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-500">
            No ZIP exports generated yet. Choose an option above to create your first archive package.
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {exportsList.map((exp) => (
              <div
                key={exp.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 sm:px-5"
              >
                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-[#002244]">
                      {exp.output_filename || exp.export_uid}
                    </span>
                    <StatusBadge status={exp.status} />
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600">
                      {exp.export_type.replace(/_/g, ' ')}
                    </span>
                  </div>
                  {(exp.status === 'running' || exp.status === 'queued') && (
                    <div className="max-w-md space-y-1">
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-[#002244] transition-all"
                          style={{ width: `${Math.max(5, exp.progress_percent)}%` }}
                        />
                      </div>
                      <div className="text-[11px] text-slate-500 flex items-center gap-1.5">
                        <RefreshCw className="h-3 w-3 animate-spin" />
                        Packaging {exp.processed_files} / {exp.total_files} file(s) ({exp.progress_percent}%)
                      </div>
                    </div>
                  )}
                  <div className="text-xs text-slate-500">
                    {exp.total_files} file(s) • {formatBytes(exp.file_size)} • Created{' '}
                    {formatDateTime(exp.created_at)}
                  </div>
                  {exp.error_message && (
                    <div className="text-xs text-rose-600">{exp.error_message}</div>
                  )}
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {exp.status === 'completed' && exp.download_url && (
                    <a
                      href={exp.download_url}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download ZIP
                    </a>
                  )}
                  <button
                    onClick={() => handleDeleteExport(exp.id)}
                    className="rounded-xl border border-slate-200 p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    title="Delete export archive"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
