import React from 'react';

const STYLE_MAP: Record<string, string> = {
  completed: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  downloaded: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  valid: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  running: 'bg-[#97F827]/20 text-[#002244] ring-[#7AD615]/50',
  downloading: 'bg-[#97F827]/20 text-[#002244] ring-[#7AD615]/50',
  queued: 'bg-sky-50 text-sky-700 ring-sky-600/20',
  pending: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  paused: 'bg-amber-50 text-amber-800 ring-amber-600/25',
  interrupted: 'bg-orange-50 text-orange-800 ring-orange-600/25',
  partial: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  failed: 'bg-rose-50 text-rose-700 ring-rose-600/20',
  invalid: 'bg-rose-50 text-rose-700 ring-rose-600/20',
  cancelled: 'bg-slate-100 text-slate-600 ring-slate-500/20',
  text_only: 'bg-slate-100 text-slate-600 ring-slate-500/20',
  unconfigured: 'bg-slate-100 text-slate-600 ring-slate-500/20',
  duplicate: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  detected: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  reviewed: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  draft: 'bg-slate-100 text-slate-700 ring-slate-500/20',
  ai_processing: 'bg-purple-50 text-purple-700 ring-purple-600/25',
  ready_for_review: 'bg-amber-50 text-amber-800 ring-amber-600/25',
  approved: 'bg-sky-50 text-sky-800 ring-sky-600/25',
  ready_for_behance_upload: 'bg-[#97F827]/25 text-[#002244] ring-[#7AD615]/50',
  upload_in_progress: 'bg-indigo-50 text-indigo-800 ring-indigo-600/30',
  ready_to_publish: 'bg-[#97F827]/25 text-[#002244] ring-[#7AD615]/50',
  published: 'bg-emerald-50 text-emerald-800 ring-emerald-600/30',
  exported_for_manual_upload: 'bg-indigo-50 text-indigo-800 ring-indigo-600/25',
  profile_linked: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  not_connected: 'bg-slate-100 text-slate-600 ring-slate-500/20',
  success: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  warning: 'bg-amber-50 text-amber-800 ring-amber-600/25',
  error: 'bg-rose-50 text-rose-700 ring-rose-600/20',
  info: 'bg-sky-50 text-sky-700 ring-sky-600/20',
};

export const StatusBadge: React.FC<{ status: string; className?: string }> = ({
  status,
  className = '',
}) => {
  const normalized = (status || 'unknown').toLowerCase();
  const colors = STYLE_MAP[normalized] || 'bg-slate-100 text-slate-700 ring-slate-500/20';
  const label = normalized.replace(/_/g, ' ');
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ring-1 ring-inset ${colors} ${className}`}
    >
      {normalized === 'running' && (
        <span className="h-1.5 w-1.5 rounded-full bg-[#002244] animate-ping" />
      )}
      {label}
    </span>
  );
};
