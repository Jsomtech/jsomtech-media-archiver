import React, { useEffect, useState } from 'react';
import {
  Award,
  Calendar,
  ExternalLink,
  FileArchive,
  FolderKanban,
  Images,
  Link2,
  Search,
} from 'lucide-react';
import { api, formatDate } from '../lib/api';
import type { BehanceProjectSummary, NavSection } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

interface PublishedProjectsPageProps {
  onNavigate: (section: NavSection, projectId?: number) => void;
}

export const PublishedProjectsPage: React.FC<PublishedProjectsPageProps> = ({ onNavigate }) => {
  const [projects, setProjects] = useState<BehanceProjectSummary[]>([]);
  const [search, setSearch] = useState('');
  const [onlyLivePublished, setOnlyLivePublished] = useState(false);

  const [recordTarget, setRecordTarget] = useState<BehanceProjectSummary | null>(null);
  const [urlInput, setUrlInput] = useState('');
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    const list = await api.listBehanceProjects({
      status: onlyLivePublished ? 'published' : undefined,
      search: search.trim() || undefined,
    });
    setProjects(list);
  };

  useEffect(() => {
    load().catch(() => {});
  }, [search, onlyLivePublished]);

  const handleSaveUrl = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recordTarget) return;
    setError(null);
    try {
      await api.transitionBehanceProjectStatus(recordTarget.id, {
        target_status: 'published',
        explicit_approval: true,
        behance_project_url: urlInput.trim(),
      });
      setRecordTarget(null);
      setUrlInput('');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid Behance URL.');
    }
  };

  const publishedCount = projects.filter((p) => p.status === 'published').length;
  const exportedCount = projects.filter((p) => p.status === 'exported_for_manual_upload').length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">Published Projects & Portfolio Ledger</h1>
          <p className="text-sm text-slate-600">
            Permanent registry of JSOMTECH Behance projects — preventing duplicate publications and preserving source traceability.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search projects..."
              className="rounded-xl border border-slate-200 bg-white pl-9 pr-3 py-2 text-xs"
            />
          </div>
          <label className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-[#002244] cursor-pointer">
            <input
              type="checkbox"
              checked={onlyLivePublished}
              onChange={(e) => setOnlyLivePublished(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#002244]"
            />
            Published on Behance Only
          </label>
        </div>
      </div>

      {/* Summary Bar */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-2xl bg-[#002244] p-5 text-white shadow-card">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Published Live on Behance
          </div>
          <div className="mt-2 text-3xl font-extrabold text-[#97F827] tabular-nums">
            {publishedCount}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Exported Ready for Upload
          </div>
          <div className="mt-2 text-3xl font-extrabold text-[#002244] tabular-nums">
            {exportedCount}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Total Tracked Portfolio Projects
          </div>
          <div className="mt-2 text-3xl font-extrabold text-[#002244] tabular-nums">
            {projects.length}
          </div>
        </div>
      </div>

      {/* Portfolio Cards */}
      {projects.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-16 text-center shadow-card">
          <Award className="mx-auto h-12 w-12 text-slate-300" />
          <h3 className="mt-3 text-base font-bold text-[#002244]">No portfolio projects recorded yet</h3>
          <p className="mt-1 text-sm text-slate-500">
            Create a project with the AI Project Builder, export its Behance-ready ZIP, and record your live Behance URL here.
          </p>
          <button
            onClick={() => onNavigate('ai_builder')}
            className="mt-4 rounded-xl bg-[#002244] px-5 py-2.5 text-xs font-bold text-[#97F827]"
          >
            Open AI Project Builder
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((p) => (
            <div
              key={p.id}
              className="flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-card transition hover:shadow-elevated"
            >
              <div className="relative aspect-[1616/1264] bg-[#002244]">
                {p.cover_url ? (
                  <img src={p.cover_url} alt={p.title} className="h-full w-full object-cover" />
                ) : (
                  <div className="flex h-full items-center justify-center text-xs font-bold text-[#97F827]">
                    NO COVER GENERATED
                  </div>
                )}
                <div className="absolute left-3 top-3">
                  <StatusBadge status={p.status} />
                </div>
                <span className="absolute bottom-2.5 right-2.5 rounded-md bg-[#002244]/85 px-2.5 py-0.5 text-[10px] font-bold text-[#97F827]">
                  {p.category}
                </span>
              </div>

              <div className="flex flex-1 flex-col justify-between p-5 space-y-4">
                <div>
                  <h3 className="text-base font-extrabold text-[#002244] leading-snug">{p.title}</h3>
                  <div className="mt-2 space-y-1 text-xs text-slate-500">
                    <div className="flex items-center gap-1.5">
                      <Images className="h-3.5 w-3.5 text-[#1A2853]" />
                      <span>{p.image_count} original poster(s) used</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <FolderKanban className="h-3.5 w-3.5 text-[#1A2853]" />
                      <span>Source: {p.source_collection_name || 'Custom Selection'}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Calendar className="h-3.5 w-3.5 text-[#1A2853]" />
                      <span>
                        {p.published_at
                          ? `Published ${formatDate(p.published_at)}`
                          : `Updated ${formatDate(p.updated_at)}`}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-100">
                  {p.behance_project_url ? (
                    <a
                      href={p.behance_project_url}
                      target="_blank"
                      rel="noreferrer"
                      className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#002244] px-3 py-2 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
                    >
                      View on Behance
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  ) : (
                    <button
                      onClick={() => {
                        setRecordTarget(p);
                        setUrlInput('');
                        setError(null);
                      }}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                    >
                      <Link2 className="h-3.5 w-3.5" />
                      Record Behance URL
                    </button>
                  )}

                  {p.export_download_url && (
                    <a
                      href={p.export_download_url}
                      className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50"
                      title="Download Behance-Ready ZIP"
                    >
                      <FileArchive className="h-3.5 w-3.5" />
                      ZIP
                    </a>
                  )}
                  <button
                    onClick={() => onNavigate('ai_builder', p.id)}
                    className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                  >
                    Open
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Record Behance URL Modal */}
      {recordTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/70 p-4 backdrop-blur-sm">
          <form
            onSubmit={handleSaveUrl}
            className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl space-y-4"
          >
            <h3 className="text-base font-bold text-[#002244]">Record Published Behance Project</h3>
            <p className="text-xs text-slate-600">
              Enter the verified live Behance URL for <strong>{recordTarget.title}</strong>.
            </p>
            {error && (
              <div className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</div>
            )}
            <input
              required
              type="url"
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              placeholder="https://www.behance.net/gallery/..."
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRecordTarget(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827]"
              >
                Mark Published
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
