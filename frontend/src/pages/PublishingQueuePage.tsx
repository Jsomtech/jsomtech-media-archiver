import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  ExternalLink,
  Eye,
  FileArchive,
  Link2,
  Send,
  ShieldCheck,
  Terminal,
  Trash2,
  X,
} from 'lucide-react';
import { api, formatDateTime } from '../lib/api';
import type {
  BehanceProjectDetail,
  BehanceProjectSummary,
  BehancePublishLogItem,
  NavSection,
} from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

const WORKFLOW_TABS = [
  { key: 'all', label: 'All States' },
  { key: 'draft', label: 'Draft' },
  { key: 'ai_processing', label: 'AI Processing' },
  { key: 'ready_for_review', label: 'Ready for Review' },
  { key: 'approved', label: 'Approved' },
  { key: 'ready_for_behance_upload', label: 'Ready for Behance Upload' },
  { key: 'upload_in_progress', label: 'Upload in Progress' },
  { key: 'published', label: 'Published' },
  { key: 'failed', label: 'Failed' },
];

interface PublishingQueuePageProps {
  initialProjectId?: number | null;
  onNavigate: (section: NavSection, projectId?: number) => void;
}

export const PublishingQueuePage: React.FC<PublishingQueuePageProps> = ({
  initialProjectId,
  onNavigate,
}) => {
  const [projects, setProjects] = useState<BehanceProjectSummary[]>([]);
  const [logs, setLogs] = useState<BehancePublishLogItem[]>([]);
  const [filterStatus, setFilterStatus] = useState('all');

  const [previewProject, setPreviewProject] = useState<BehanceProjectDetail | null>(null);
  const [approvalChecked, setApprovalChecked] = useState(false);

  const [recordUrlProject, setRecordUrlProject] = useState<BehanceProjectSummary | null>(null);
  const [liveBehanceUrl, setLiveBehanceUrl] = useState('');

  const [busyId, setBusyId] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'warn' | 'err'; text: string; url?: string } | null>(null);

  const load = async () => {
    const [list, logItems] = await Promise.all([
      api.listBehanceProjects({ status: filterStatus }),
      api.listBehanceLogs(),
    ]);
    setProjects(list);
    setLogs(logItems);
  };

  useEffect(() => {
    load().catch(() => {});
  }, [filterStatus]);

  useEffect(() => {
    if (initialProjectId) {
      api.getBehanceProject(initialProjectId).then((d) => {
        setPreviewProject(d);
        setApprovalChecked(d.approved_by_user);
      });
    }
  }, [initialProjectId]);

  const openPreview = async (id: number) => {
    const detail = await api.getBehanceProject(id);
    setPreviewProject(detail);
    setApprovalChecked(detail.approved_by_user);
  };

  const handleApprove = async (proj: BehanceProjectDetail) => {
    if (!approvalChecked) {
      setFeedback({
        type: 'err',
        text: 'Please check the explicit approval confirmation box before approving.',
      });
      return;
    }
    setBusyId(proj.id);
    try {
      const updated = await api.transitionBehanceProjectStatus(proj.id, {
        target_status: 'approved',
        explicit_approval: true,
      });
      setPreviewProject(updated);
      await load();
      setFeedback({
        type: 'ok',
        text: `Explicit approval recorded for "${updated.title}". Ready for Behance export/publishing workflow.`,
      });
    } finally {
      setBusyId(null);
    }
  };

  const handlePublishOrExport = async (proj: BehanceProjectDetail) => {
    if (!approvalChecked && !proj.approved_by_user) {
      setFeedback({
        type: 'err',
        text: 'Explicit user approval is required before publishing or exporting.',
      });
      return;
    }
    setBusyId(proj.id);
    try {
      const res = await api.publishBehanceProject(proj.id, {
        explicit_approval: true,
        auto_export_package_if_api_unavailable: true,
      });
      setPreviewProject(res.project);
      await load();
      setFeedback({
        type: 'warn',
        text: res.message,
        url: res.export_download_url || undefined,
      });
    } catch (err) {
      setFeedback({
        type: 'err',
        text: err instanceof Error ? err.message : 'Publishing workflow error.',
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleRecordPublishedUrl = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recordUrlProject || !liveBehanceUrl.trim()) return;
    setBusyId(recordUrlProject.id);
    try {
      await api.transitionBehanceProjectStatus(recordUrlProject.id, {
        target_status: 'published',
        explicit_approval: true,
        behance_project_url: liveBehanceUrl.trim(),
      });
      setRecordUrlProject(null);
      setLiveBehanceUrl('');
      await load();
      setFeedback({
        type: 'ok',
        text: 'Recorded live Behance project URL and moved project to Published Projects.',
      });
    } catch (err) {
      setFeedback({
        type: 'err',
        text: err instanceof Error ? err.message : 'Invalid Behance project URL.',
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (id: number) => {
    await api.deleteBehanceProject(id);
    if (previewProject?.id === id) setPreviewProject(null);
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">Behance Publishing Queue</h1>
          <p className="text-sm text-slate-600">
            7-state approval & export pipeline. Projects never publish without explicit user preview & approval.
          </p>
        </div>
        <a
          href="https://www.behance.net/portfolio/editor"
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-2 rounded-xl bg-[#002244] px-4 py-2.5 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
        >
          Open Behance Project Editor
          <ExternalLink className="h-3.5 w-3.5" />
        </a>
      </div>

      {feedback && (
        <div
          className={`flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border px-4 py-3 text-xs font-medium ${
            feedback.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
              : feedback.type === 'warn'
                ? 'border-amber-200 bg-amber-50 text-amber-950'
                : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          <span>{feedback.text}</span>
          {feedback.url && (
            <a
              href={feedback.url}
              className="shrink-0 inline-flex items-center gap-1.5 rounded-lg bg-[#002244] px-3 py-1.5 font-bold text-[#97F827]"
            >
              <Download className="h-3.5 w-3.5" />
              Download Behance ZIP
            </a>
          )}
        </div>
      )}

      {/* 7-State Filter Bar */}
      <div className="flex flex-wrap gap-2">
        {WORKFLOW_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setFilterStatus(tab.key)}
            className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
              filterStatus === tab.key
                ? 'bg-[#002244] text-[#97F827]'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Queue List */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-card overflow-hidden">
        {projects.length === 0 ? (
          <div className="p-14 text-center">
            <Send className="mx-auto h-10 w-10 text-slate-300" />
            <h3 className="mt-3 text-base font-bold text-[#002244]">No projects in this queue state</h3>
            <p className="mt-1 text-sm text-slate-500">
              Build a project in the AI Project Builder to start the review and publishing workflow.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {projects.map((p) => (
              <div
                key={p.id}
                className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 p-4 sm:p-5 hover:bg-slate-50/70"
              >
                <div className="flex items-start gap-4 min-w-0">
                  <div className="h-20 w-24 shrink-0 overflow-hidden rounded-xl bg-[#002244] border border-slate-200">
                    {p.cover_url ? (
                      <img src={p.cover_url} alt={p.title} className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full items-center justify-center text-[10px] font-bold text-[#97F827]">
                        NO COVER
                      </div>
                    )}
                  </div>
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-slate-400">
                        {p.project_uid}
                      </span>
                      <StatusBadge status={p.status} />
                      {p.approved_by_user && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                          <ShieldCheck className="h-3 w-3" />
                          Approved
                        </span>
                      )}
                    </div>
                    <h3 className="text-sm font-bold text-[#002244]">{p.title}</h3>
                    <div className="text-xs text-slate-500">
                      {p.category} • {p.image_count} poster(s) • Source: {p.source_collection_name || 'Archive'}
                    </div>
                    {p.behance_project_url && (
                      <a
                        href={p.behance_project_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 hover:underline"
                      >
                        Live on Behance
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    onClick={() => onNavigate('chrome_assistant', p.id)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#97F827] px-3.5 py-2 text-xs font-extrabold text-[#002244] hover:bg-[#a9ff47]"
                  >
                    <Send className="h-3.5 w-3.5" />
                    Chrome Upload
                  </button>
                  <button
                    onClick={() => openPreview(p.id)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-3.5 py-2 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Preview & Approve
                  </button>
                  {p.export_download_url && (
                    <a
                      href={p.export_download_url}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50"
                    >
                      <FileArchive className="h-3.5 w-3.5" />
                      ZIP
                    </a>
                  )}
                  {p.status !== 'published' && (
                    <button
                      onClick={() => {
                        setRecordUrlProject(p);
                        setLiveBehanceUrl(p.behance_project_url || '');
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-100"
                    >
                      <Link2 className="h-3.5 w-3.5" />
                      Record Live URL
                    </button>
                  )}
                  <button
                    onClick={() => onNavigate('ai_builder', p.id)}
                    className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                  >
                    Edit
                  </button>
                  <button
                    onClick={() => handleDelete(p.id)}
                    className="rounded-xl border border-rose-200 p-2 text-rose-600 hover:bg-rose-50"
                    title="Delete project"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Persistent Behance Publishing Logs */}
      <div className="rounded-2xl border border-slate-200 bg-[#001730] p-5 text-slate-200 shadow-card">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#97F827] mb-3">
          <Terminal className="h-4 w-4" />
          Behance Publishing & Approval Audit Logs ({logs.length})
        </div>
        <div className="max-h-56 overflow-y-auto space-y-2 font-mono text-[11px]">
          {logs.length === 0 ? (
            <div className="text-slate-400">No publishing actions recorded yet.</div>
          ) : (
            logs.map((l) => (
              <div key={l.id} className="flex flex-wrap items-baseline gap-2 border-b border-white/5 pb-1.5">
                <span className="text-slate-400">{formatDateTime(l.created_at)}</span>
                <span className="font-bold text-[#97F827]">[{l.action}]</span>
                <span className="text-slate-200">{l.message}</span>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Full Pre-Publish Preview & Explicit Approval Modal */}
      {previewProject && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/80 p-4 backdrop-blur-sm">
          <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 bg-[#002244] px-6 py-4 text-white">
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs font-bold text-[#97F827]">
                  {previewProject.project_uid}
                </span>
                <h3 className="text-base font-bold">Complete Pre-Publish Preview & Approval</h3>
                <StatusBadge status={previewProject.status} />
              </div>
              <button onClick={() => setPreviewProject(null)} className="text-white/70 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-5">
              {previewProject.cover_url && (
                <img
                  src={previewProject.cover_url}
                  alt={previewProject.title}
                  className="w-full max-h-80 rounded-2xl object-contain bg-[#001730]"
                />
              )}
              <div>
                <h4 className="text-xl font-extrabold text-[#002244]">{previewProject.title}</h4>
                <p className="mt-1 text-xs text-slate-500">
                  {previewProject.brand_or_client} • {previewProject.category} •{' '}
                  {previewProject.images.length} poster(s) • Palette:{' '}
                  {previewProject.color_palette.join(', ')}
                </p>
              </div>
              <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-700 leading-relaxed">
                {previewProject.introduction}
              </p>

              <div className="grid grid-cols-3 sm:grid-cols-5 gap-2.5">
                {previewProject.images.map((item, i) => (
                  <div key={item.id} className="overflow-hidden rounded-xl border border-slate-200">
                    <img
                      src={item.image.image_url}
                      alt={item.image.filename}
                      className="aspect-square w-full object-cover"
                    />
                    <div className="bg-slate-50 px-2 py-1 text-[10px] font-bold text-[#002244]">
                      #{i + 1} • {item.image.width}×{item.image.height}
                    </div>
                  </div>
                ))}
              </div>

              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950 flex gap-3">
                <AlertTriangle className="h-5 w-5 shrink-0 text-amber-700" />
                <div>
                  <strong>Official Behance API Check:</strong> Adobe retired direct Behance project
                  publishing via public API. Clicking <em>Publish / Export Behance-Ready Package</em>{' '}
                  will never fake a publication — it compiles your approved Retina cover, 1400px
                  presentation plates, original posters, project copy, tags, and upload README into a
                  single Behance-ready ZIP package.
                </div>
              </div>

              <label className="flex items-start gap-3 rounded-xl border border-[#002244]/20 bg-[#002244]/5 p-4 cursor-pointer">
                <input
                  type="checkbox"
                  checked={approvalChecked}
                  onChange={(e) => setApprovalChecked(e.target.checked)}
                  className="mt-0.5 h-4 w-4 accent-[#002244]"
                />
                <span className="text-xs font-semibold text-[#002244]">
                  I have reviewed the cover artwork, poster sequence, palette, and project copy, and
                  explicitly approve this project for Behance publishing / Behance-ready export.
                </span>
              </label>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-3 border-t border-slate-100 bg-slate-50 px-6 py-4">
              <button
                onClick={() => handleApprove(previewProject)}
                disabled={!approvalChecked || busyId === previewProject.id}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#002244] bg-white px-4 py-2.5 text-xs font-bold text-[#002244] disabled:opacity-40"
              >
                <CheckCircle2 className="h-4 w-4" />
                Approve Project
              </button>
              <button
                onClick={() => handlePublishOrExport(previewProject)}
                disabled={(!approvalChecked && !previewProject.approved_by_user) || busyId === previewProject.id}
                className="inline-flex items-center gap-2 rounded-xl bg-[#97F827] px-5 py-2.5 text-xs font-extrabold text-[#002244] shadow-sm hover:bg-[#a9ff47] disabled:opacity-40"
              >
                <Send className="h-4 w-4" />
                {busyId === previewProject.id
                  ? 'Building Package...'
                  : 'Publish / Export Behance-Ready Package'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Record Live Behance URL Modal */}
      {recordUrlProject && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/70 p-4 backdrop-blur-sm">
          <form
            onSubmit={handleRecordPublishedUrl}
            className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl space-y-4"
          >
            <h3 className="text-base font-bold text-[#002244]">
              Record Published Behance URL
            </h3>
            <p className="text-xs text-slate-600">
              After uploading <strong>{recordUrlProject.title}</strong> at behance.net/portfolio/editor,
              paste your live Behance gallery URL below to mark it permanently published.
            </p>
            <input
              required
              type="url"
              value={liveBehanceUrl}
              onChange={(e) => setLiveBehanceUrl(e.target.value)}
              placeholder="https://www.behance.net/gallery/123456789/JSOMTECH-Campaign"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRecordUrlProject(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827]"
              >
                Save Published Project
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
