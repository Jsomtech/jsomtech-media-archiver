import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  CopyCheck,
  Download,
  ExternalLink,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { api, formatBytes, formatDateTime } from '../lib/api';
import type { DuplicateSummary } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmModal } from '../components/ConfirmModal';

export const DuplicatesPage: React.FC = () => {
  const [data, setData] = useState<DuplicateSummary | null>(null);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [confirmAction, setConfirmAction] = useState<'mark_reviewed' | 'remove_records' | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const res = await api.listDuplicates();
    setData(res);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const toggle = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const executeCleanup = async () => {
    if (!confirmAction || selectedIds.length === 0) return;
    setBusy(true);
    try {
      await api.cleanupDuplicates(selectedIds, confirmAction);
      setSelectedIds([]);
      setConfirmAction(null);
      await load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">Duplicate Images (SHA-256)</h1>
          <p className="text-sm text-slate-600">
            Exact cryptographic duplicate detection. Original archived posters are never deleted automatically.
          </p>
        </div>
        <a
          href="/api/duplicates/report/csv"
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#002244] px-4 py-2.5 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
        >
          <Download className="h-4 w-4" />
          Download Duplicate Report CSV
        </a>
      </div>

      {/* Safety Notice */}
      <div className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-card text-xs text-slate-700">
        <ShieldAlert className="h-5 w-5 shrink-0 text-[#1A2853]" />
        <span>
          <strong>Zero-Data-Loss Policy:</strong> SHA-256 verification prevents duplicate files from
          being written twice while preserving the first original poster untouched. Manual cleanup
          below only marks entries reviewed or clears duplicate audit rows after your confirmation.
        </span>
      </div>

      {/* Summary Metrics */}
      {data && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <SummaryCard label="Total Detections" value={data.total_duplicates} />
          <SummaryCard label="Exact Image Matches" value={data.exact_images} />
          <SummaryCard label="Duplicate Attachments" value={data.duplicate_attachments} />
          <SummaryCard label="Unique SHA-256 Hashes" value={data.unique_duplicate_hashes} />
        </div>
      )}

      {/* Bulk Manual Cleanup Controls */}
      {selectedIds.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#002244] px-5 py-3.5 text-white">
          <span className="text-sm font-bold">{selectedIds.length} duplicate entry(s) selected</span>
          <div className="flex gap-2">
            <button
              onClick={() => setConfirmAction('mark_reviewed')}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#97F827] px-3.5 py-2 text-xs font-extrabold text-[#002244]"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Mark Reviewed
            </button>
            <button
              onClick={() => setConfirmAction('remove_records')}
              className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-bold text-white"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear Records
            </button>
          </div>
        </div>
      )}

      {/* Duplicate Table */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-card overflow-hidden">
        {!data || data.items.length === 0 ? (
          <div className="p-14 text-center">
            <CopyCheck className="mx-auto h-10 w-10 text-emerald-500" />
            <h3 className="mt-3 text-base font-bold text-[#002244]">No duplicate images detected</h3>
            <p className="mt-1 text-sm text-slate-500">
              Every archived poster currently has a unique SHA-256 signature.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {data.items.map((dup) => {
              const checked = selectedIds.includes(dup.id);
              return (
                <div
                  key={dup.id}
                  className="flex flex-col sm:flex-row sm:items-center gap-4 p-4 hover:bg-slate-50/70"
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggle(dup.id)}
                    className="h-4 w-4 rounded accent-[#002244]"
                  />
                  <img
                    src={dup.original_image.image_url}
                    alt={dup.original_image.filename}
                    className="h-16 w-16 shrink-0 rounded-xl object-cover border border-slate-200"
                  />
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={dup.status} />
                      <span className="rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                        {dup.duplicate_type.replace(/_/g, ' ')}
                      </span>
                      <span className="text-xs text-slate-400">
                        Detected {formatDateTime(dup.detected_at)}
                      </span>
                    </div>
                    <div className="text-xs text-[#002244]">
                      Original kept:{' '}
                      <span className="font-mono font-bold">{dup.original_image.filename}</span> (
                      {formatBytes(dup.original_image.file_size)})
                    </div>
                    <div className="text-xs text-slate-500">
                      Duplicate encountered on post{' '}
                      <span className="font-mono font-semibold text-slate-700">
                        {dup.duplicate_fb_post_id || 'n/a'}
                      </span>
                      {dup.notes ? ` — ${dup.notes}` : ''}
                    </div>
                    <div className="font-mono text-[10px] text-slate-400 truncate">
                      SHA-256: {dup.sha256_hash}
                    </div>
                  </div>
                  {dup.duplicate_post_url && (
                    <a
                      href={dup.duplicate_post_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-[#002244] hover:bg-slate-50 shrink-0"
                    >
                      View Post
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      <ConfirmModal
        open={confirmAction !== null}
        title={
          confirmAction === 'mark_reviewed'
            ? `Mark ${selectedIds.length} Duplicate(s) as Reviewed?`
            : `Clear ${selectedIds.length} Duplicate Audit Record(s)?`
        }
        description="Your original archived poster files remain untouched on disk. This action only updates the duplicate audit log and regenerates Duplicate_Reports/."
        confirmLabel={confirmAction === 'mark_reviewed' ? 'Mark Reviewed' : 'Clear Records'}
        danger={confirmAction === 'remove_records'}
        busy={busy}
        onConfirm={executeCleanup}
        onCancel={() => setConfirmAction(null)}
      />
    </div>
  );
};

const SummaryCard: React.FC<{ label: string; value: number }> = ({ label, value }) => (
  <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-card">
    <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</div>
    <div className="mt-2 text-2xl font-extrabold text-[#002244] tabular-nums">{value}</div>
  </div>
);
