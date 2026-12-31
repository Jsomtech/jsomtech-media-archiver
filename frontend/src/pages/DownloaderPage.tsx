import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  DownloadCloud,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Square,
  Zap,
} from 'lucide-react';
import { api, formatBytes, formatDateTime } from '../lib/api';
import type { DownloadErrorItem, DownloadJob, NavSection } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

interface DownloaderPageProps {
  isConfigured: boolean;
  liveJob: DownloadJob | null;
  isRunning: boolean;
  onNavigate: (section: NavSection) => void;
  onRefreshState: () => void;
}

export const DownloaderPage: React.FC<DownloaderPageProps> = ({
  isConfigured,
  liveJob,
  isRunning,
  onNavigate,
  onRefreshState,
}) => {
  const [jobs, setJobs] = useState<DownloadJob[]>([]);
  const [errors, setErrors] = useState<DownloadErrorItem[]>([]);
  const [maxPostsLimit, setMaxPostsLimit] = useState<string>('');
  const [fetchHighRes, setFetchHighRes] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const loadHistory = async () => {
    try {
      const [j, e] = await Promise.all([api.listDownloadJobs(), api.listDownloadErrors(false)]);
      setJobs(j);
      setErrors(e);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadHistory();
  }, [liveJob?.status, liveJob?.images_downloaded]);

  const currentJob = liveJob || jobs[0] || null;
  const resumableJob =
    !isRunning &&
    currentJob &&
    ['paused', 'interrupted', 'failed'].includes(currentJob.status)
      ? currentJob
      : null;

  const progressPct =
    currentJob && currentJob.total_images_found > 0
      ? Math.min(
          100,
          Math.round(
            ((currentJob.images_downloaded +
              currentJob.duplicates_skipped +
              currentJob.failed_downloads) /
              currentJob.total_images_found) *
              100
          )
        )
      : currentJob?.status === 'completed'
        ? 100
        : 0;

  const runAction = async (fn: () => Promise<unknown>, okText: string) => {
    setBusyAction(true);
    setErrMsg(null);
    setFeedback(null);
    try {
      await fn();
      setFeedback(okText);
      onRefreshState();
      await loadHistory();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Operation failed.');
    } finally {
      setBusyAction(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">Bulk Poster Downloader</h1>
          <p className="text-sm text-slate-600">
            Automated Meta Graph API pagination, carousel extraction, Pillow verification, and SHA-256 deduplication.
          </p>
        </div>
        <button
          onClick={() => runAction(() => api.retryFailedDownloads(), 'Retry job launched for failed images.')}
          disabled={busyAction || isRunning}
          className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-bold text-[#002244] hover:bg-slate-50 disabled:opacity-50"
        >
          <RotateCcw className="h-4 w-4" />
          Retry Failed Downloads
        </button>
      </div>

      {/* Launch & Live Control Console */}
      <div className="rounded-2xl bg-[#002244] p-6 text-white shadow-elevated space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-[#97F827]">
              <Zap className="h-4 w-4" />
              Background Archiving Engine (Live SSE)
            </div>
            <h2 className="mt-1.5 text-xl font-extrabold">
              Archive All Accessible JSOMTECH Facebook Posters
            </h2>
            <p className="mt-1 text-xs sm:text-sm text-slate-300 max-w-2xl">
              Paginates official Meta Graph API <code className="font-mono">paging.next</code> cursors,
              preserves original quality in <code className="font-mono">Posters/YYYY/MM/</code> &{' '}
              <code className="font-mono">Original_Images/</code>, and skips text-only posts and SHA-256 duplicates.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {!isRunning ? (
              <>
                <button
                  onClick={() => {
                    if (!isConfigured) {
                      onNavigate('connection');
                      return;
                    }
                    runAction(
                      () =>
                        api.startDownload({
                          max_posts_limit: maxPostsLimit ? Number(maxPostsLimit) : null,
                          fetch_high_res: fetchHighRes,
                        }),
                      'Bulk poster archiving job started.'
                    );
                  }}
                  disabled={busyAction}
                  className="inline-flex items-center gap-2.5 rounded-xl bg-[#97F827] px-6 py-3.5 text-sm font-extrabold text-[#002244] shadow-lg hover:bg-[#a9ff47] disabled:opacity-60"
                >
                  <DownloadCloud className="h-5 w-5" />
                  {isConfigured ? 'DOWNLOAD ALL POSTERS' : 'CONFIGURE META CONNECTION'}
                </button>
                {resumableJob && (
                  <button
                    onClick={() =>
                      runAction(
                        () => api.resumeDownload(resumableJob.id),
                        `Resumed job ${resumableJob.job_uid} from saved checkpoint.`
                      )
                    }
                    disabled={busyAction}
                    className="inline-flex items-center gap-2 rounded-xl bg-white/15 px-5 py-3.5 text-sm font-bold text-white ring-1 ring-[#97F827]/50 hover:bg-white/20"
                  >
                    <Play className="h-4 w-4 text-[#97F827]" />
                    Resume {resumableJob.job_uid}
                  </button>
                )}
              </>
            ) : (
              <>
                <button
                  onClick={() => runAction(() => api.pauseDownload(), 'Pause requested — checkpoint will be saved.')}
                  disabled={busyAction}
                  className="inline-flex items-center gap-2 rounded-xl bg-amber-400 px-5 py-3 text-sm font-bold text-[#002244] hover:bg-amber-300"
                >
                  <Pause className="h-4 w-4" />
                  Pause
                </button>
                <button
                  onClick={() => runAction(() => api.cancelDownload(), 'Cancellation requested.')}
                  disabled={busyAction}
                  className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-5 py-3 text-sm font-bold text-white hover:bg-rose-700"
                >
                  <Square className="h-4 w-4" />
                  Cancel
                </button>
              </>
            )}
          </div>
        </div>

        {/* Options Row */}
        <div className="flex flex-wrap items-center gap-5 border-t border-white/10 pt-4 text-xs text-slate-200">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={fetchHighRes}
              onChange={(e) => setFetchHighRes(e.target.checked)}
              disabled={isRunning}
              className="h-4 w-4 rounded accent-[#97F827]"
            />
            <span>Inspect original maximum resolution via <code className="font-mono">/{'{photo_id}'}?fields=images</code></span>
          </label>
          <label className="inline-flex items-center gap-2">
            <span>Optional Post Cap (blank = all accessible):</span>
            <input
              type="number"
              min={1}
              value={maxPostsLimit}
              onChange={(e) => setMaxPostsLimit(e.target.value)}
              disabled={isRunning}
              placeholder="Unlimited"
              className="w-28 rounded-lg border border-white/20 bg-[#1A2853] px-2.5 py-1 text-xs text-white placeholder-slate-400"
            />
          </label>
        </div>

        {/* Live Progress Readout */}
        {currentJob && (
          <div className="rounded-xl bg-[#1A2853]/90 p-5 ring-1 ring-white/10 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="font-mono text-sm font-bold text-[#97F827]">{currentJob.job_uid}</span>
                <StatusBadge status={currentJob.status} />
                <span className="text-xs text-slate-300">
                  Graph API {currentJob.graph_api_version}
                </span>
              </div>
              <span className="text-xs font-semibold text-white tabular-nums">
                {progressPct}% processed
              </span>
            </div>

            <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#002244]">
              <div
                className={`h-full rounded-full transition-all duration-300 ${
                  currentJob.status === 'failed'
                    ? 'bg-rose-500'
                    : currentJob.status === 'paused' || currentJob.status === 'interrupted'
                      ? 'bg-amber-400'
                      : 'bg-[#97F827]'
                }`}
                style={{ width: `${Math.max(isRunning ? 4 : 0, progressPct)}%` }}
              />
            </div>

            <p className="text-xs text-slate-200 truncate">
              {isRunning && <RefreshCw className="inline h-3.5 w-3.5 mr-1.5 animate-spin text-[#97F827]" />}
              {currentJob.current_item || currentJob.current_phase}
            </p>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6 text-center">
              <StatPill label="API Pages" value={currentJob.pages_fetched} />
              <StatPill label="Posts Scanned" value={currentJob.total_posts_scanned} />
              <StatPill label="Image Posts" value={currentJob.image_posts_found} />
              <StatPill label="Downloaded" value={currentJob.images_downloaded} highlight />
              <StatPill label="Duplicates" value={currentJob.duplicates_skipped} />
              <StatPill label="Data Saved" value={formatBytes(currentJob.bytes_downloaded)} />
            </div>

            {currentJob.coverage_summary && (
              <p className="rounded-lg bg-[#002244]/70 p-3 text-xs text-slate-300 leading-relaxed">
                {currentJob.coverage_summary}
              </p>
            )}
          </div>
        )}
      </div>

      {feedback && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {feedback}
        </div>
      )}
      {errMsg && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {errMsg}
        </div>
      )}

      {/* Persistent Job History */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-card overflow-hidden">
        <div className="border-b border-slate-100 px-5 py-4">
          <h3 className="text-base font-bold text-[#002244]">Persistent Job History</h3>
        </div>
        {jobs.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">
            No download jobs recorded yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-100 text-left text-xs">
              <thead className="bg-slate-50 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Job ID</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Posts</th>
                  <th className="px-4 py-3">Downloaded</th>
                  <th className="px-4 py-3">Duplicates</th>
                  <th className="px-4 py-3">Failed</th>
                  <th className="px-4 py-3">Started</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((j) => (
                  <tr key={j.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono font-bold text-[#002244]">{j.job_uid}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={j.status} />
                    </td>
                    <td className="px-4 py-3 tabular-nums">{j.total_posts_scanned}</td>
                    <td className="px-4 py-3 font-bold text-emerald-700 tabular-nums">
                      {j.images_downloaded}
                    </td>
                    <td className="px-4 py-3 tabular-nums">{j.duplicates_skipped}</td>
                    <td className="px-4 py-3 text-rose-600 font-semibold tabular-nums">
                      {j.failed_downloads}
                    </td>
                    <td className="px-4 py-3 text-slate-500">{formatDateTime(j.started_at || j.created_at)}</td>
                    <td className="px-4 py-3 text-right">
                      {['paused', 'interrupted', 'failed'].includes(j.status) && !isRunning && (
                        <button
                          onClick={() =>
                            runAction(() => api.resumeDownload(j.id), `Resumed ${j.job_uid}.`)
                          }
                          className="inline-flex items-center gap-1 rounded-lg bg-[#002244] px-2.5 py-1 text-[11px] font-bold text-[#97F827] hover:bg-[#1A2853]"
                        >
                          <Play className="h-3 w-3" />
                          Resume
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Download Errors Log */}
      {errors.length > 0 && (
        <div className="rounded-2xl border border-rose-200 bg-white shadow-card overflow-hidden">
          <div className="flex items-center gap-2 border-b border-rose-100 bg-rose-50/70 px-5 py-3.5">
            <AlertTriangle className="h-4 w-4 text-rose-600" />
            <h3 className="text-sm font-bold text-rose-900">
              Recent Download & API Errors ({errors.length})
            </h3>
          </div>
          <div className="divide-y divide-slate-100 max-h-72 overflow-y-auto">
            {errors.map((e) => (
              <div key={e.id} className="px-5 py-3 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <span className="font-mono font-bold text-slate-700 mr-2">
                    {e.fb_post_id || e.error_type}
                  </span>
                  <span className="text-rose-700">{e.error_message}</span>
                </div>
                <div className="flex items-center gap-2 shrink-0 text-slate-400">
                  <StatusBadge status={e.resolved ? 'completed' : 'failed'} />
                  <span>{formatDateTime(e.created_at)}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

const StatPill: React.FC<{ label: string; value: string | number; highlight?: boolean }> = ({
  label,
  value,
  highlight,
}) => (
  <div className="rounded-xl bg-[#002244]/80 px-3 py-2.5 ring-1 ring-white/5">
    <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">{label}</div>
    <div
      className={`mt-0.5 text-base font-extrabold tabular-nums ${
        highlight ? 'text-[#97F827]' : 'text-white'
      }`}
    >
      {value}
    </div>
  </div>
);
