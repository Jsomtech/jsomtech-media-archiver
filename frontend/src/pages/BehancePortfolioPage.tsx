import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  Briefcase,
  CheckCircle2,
  ExternalLink,
  FolderKanban,
  Info,
  Palette,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { api, formatDateTime } from '../lib/api';
import type { BehancePortfolioOverview, NavSection } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

interface BehancePortfolioPageProps {
  onNavigate: (section: NavSection, projectId?: number) => void;
}

export const BehancePortfolioPage: React.FC<BehancePortfolioPageProps> = ({ onNavigate }) => {
  const [data, setData] = useState<BehancePortfolioOverview | null>(null);
  const [loading, setLoading] = useState(true);

  // Account form (separate from Facebook credentials!)
  const [username, setUsername] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [profileUrl, setProfileUrl] = useState('');
  const [apiToken, setApiToken] = useState('');

  const [saving, setSaving] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = async () => {
    try {
      const ov = await api.getBehanceOverview();
      setData(ov);
      setUsername(ov.account.username || '');
      setDisplayName(ov.account.display_name || 'JSOMTECH');
      setProfileUrl(ov.account.profile_url || '');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load().catch(() => setLoading(false));
  }, []);

  const handleSaveAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      await api.connectBehanceAccount({
        username: username.trim() || undefined,
        display_name: displayName.trim() || undefined,
        profile_url: profileUrl.trim() || undefined,
        api_token: apiToken.trim() || undefined,
      });
      setApiToken('');
      await load();
      setNotice({
        type: 'ok',
        text: 'Behance profile saved securely on the backend (strictly isolated from Facebook credentials).',
      });
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof Error ? err.message : 'Failed to save Behance account.',
      });
    } finally {
      setSaving(false);
    }
  };

  const handleVerify = async () => {
    setVerifying(true);
    setNotice(null);
    try {
      const res = await api.verifyBehanceAccount();
      await load();
      setNotice({
        type: 'ok',
        text: `${res.profile_check_note} Direct API publishing supported: No (Behance-Ready Export Workflow active).`,
      });
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof Error ? err.message : 'Verification failed.',
      });
    } finally {
      setVerifying(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="flex min-h-[45vh] items-center justify-center text-sm text-slate-500">
        Loading Behance Portfolio Studio...
      </div>
    );
  }

  const sc = data?.status_counts || {};

  return (
    <div className="space-y-6">
      {/* Agency Hero Header */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-[#002244] via-[#1A2853] to-[#002244] p-6 sm:p-8 text-white shadow-elevated">
        <div className="pointer-events-none absolute -right-12 -top-12 h-64 w-64 rounded-full bg-[#97F827]/15 blur-3xl" />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-bold text-[#97F827] ring-1 ring-white/15">
              <Briefcase className="h-3.5 w-3.5" />
              BEHANCE PORTFOLIO AUTOMATION STUDIO
            </span>
            <h1 className="mt-3 text-2xl sm:text-3xl font-extrabold tracking-tight">
              Transform Archived Posters Into Agency-Grade Behance Case Studies
            </h1>
            <p className="mt-2 text-sm text-slate-200 leading-relaxed">
              Analyze downloaded JSOMTECH Facebook posters, extract genuine HEX palettes, generate
              Retina 1616×1264 covers without logo distortion, and export complete Behance-ready
              publishing packages.
            </p>
          </div>
          <div className="flex flex-wrap gap-3 shrink-0">
            <button
              onClick={() => onNavigate('chrome_assistant')}
              className="inline-flex items-center gap-2 rounded-xl bg-[#97F827] px-5 py-3 text-sm font-extrabold text-[#002244] shadow-lg hover:bg-[#a9ff47]"
            >
              <Send className="h-4 w-4" />
              Chrome Upload Assistant
            </button>
            <button
              onClick={() => onNavigate('ai_builder')}
              className="inline-flex items-center gap-2 rounded-xl bg-white/10 px-5 py-3 text-sm font-bold text-white ring-1 ring-white/20 hover:bg-white/15"
            >
              <Sparkles className="h-4 w-4 text-[#97F827]" />
              AI Project Builder
            </button>
          </div>
        </div>
      </div>

      {/* KPI Strip */}
      {data && (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4 xl:grid-cols-6">
          <KpiBox label="Total Projects" value={data.total_projects} accent />
          <KpiBox label="Draft / Review" value={(sc.draft || 0) + (sc.ready_for_review || 0)} />
          <KpiBox label="Approved / Ready" value={(sc.approved || 0) + (sc.ready_to_publish || 0)} />
          <KpiBox label="Exported Ready" value={sc.exported_for_manual_upload || 0} />
          <KpiBox label="Published Live" value={sc.published || 0} highlight />
          <KpiBox
            label="Posters Curated"
            value={`${data.total_posters_in_projects}/${data.total_archived_posters}`}
          />
        </div>
      )}

      {/* Quick Studio Navigation Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StudioShortcut
          title="Smart Collections"
          desc="Auto-group posters across 8 creative categories, merge, split, or rename."
          icon={FolderKanban}
          onClick={() => onNavigate('collections')}
        />
        <StudioShortcut
          title="AI Project Builder"
          desc="Extract color palettes, craft 10-section case studies & preview layouts."
          icon={Sparkles}
          onClick={() => onNavigate('ai_builder')}
        />
        <StudioShortcut
          title="Cover Designer"
          desc="Compose Retina 1616×1264 & 808×632 covers with zero artwork distortion."
          icon={Palette}
          onClick={() => onNavigate('cover_designer')}
        />
        <StudioShortcut
          title="Published Projects"
          desc="Track live Behance gallery links, dates, categories, and export bundles."
          icon={Award}
          onClick={() => onNavigate('published_projects')}
        />
      </div>

      {/* Official Behance API Disclosure + Account Connection */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Account Form */}
        <form
          onSubmit={handleSaveAccount}
          className="xl:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4"
        >
          <div className="flex items-start justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-[#002244] flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-[#1A2853]" />
                Behance Account Connection
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Dedicated Behance integration — completely isolated from Meta/Facebook credentials.
              </p>
            </div>
            <StatusBadge status={data?.account.connection_status || 'not_connected'} />
          </div>

          {notice && (
            <div
              className={`rounded-xl border px-3.5 py-2.5 text-xs font-medium ${
                notice.type === 'ok'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  : 'border-rose-200 bg-rose-50 text-rose-800'
              }`}
            >
              {notice.text}
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Behance Username
            </label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. jsomtech"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Behance Profile URL
            </label>
            <input
              type="url"
              value={profileUrl}
              onChange={(e) => setProfileUrl(e.target.value)}
              placeholder="https://www.behance.net/jsomtech"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Studio Display Name
            </label>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="JSOMTECH"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-semibold text-slate-700">
                Optional Adobe/Behance API Token (Backend Encrypted)
              </label>
              {data?.account.has_optional_api_token && (
                <span className="font-mono text-[11px] text-emerald-700">
                  Saved ({data.account.masked_api_token})
                </span>
              )}
            </div>
            <input
              type="password"
              autoComplete="off"
              value={apiToken}
              onChange={(e) => setApiToken(e.target.value)}
              placeholder="Not required — Adobe retired public Behance API"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
          </div>

          <div className="flex flex-wrap gap-2 pt-2">
            <button
              type="submit"
              disabled={saving}
              className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-[#002244] px-4 py-2.5 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
            >
              <Save className="h-4 w-4" />
              {saving ? 'Saving...' : 'Save Behance Profile'}
            </button>
            <button
              type="button"
              onClick={handleVerify}
              disabled={verifying}
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-xs font-bold text-[#002244] hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${verifying ? 'animate-spin' : ''}`} />
              Check API & Profile
            </button>
          </div>

          {data?.account.profile_url && (
            <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-xs">
              <a
                href={data.account.profile_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-[#002244] hover:underline"
              >
                {data.account.profile_url}
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
              <a
                href="https://www.behance.net/portfolio/editor"
                target="_blank"
                rel="noreferrer"
                className="font-semibold text-[#1A2853] hover:underline"
              >
                Open Behance Editor
              </a>
            </div>
          )}
        </form>

        {/* Official API Capability Matrix */}
        <div className="xl:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4">
          <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
            <div className="text-xs text-amber-950 leading-relaxed">
              <div className="font-bold text-sm">Official Behance API Capability Disclosure</div>
              <p className="mt-1">{data?.account.official_api_notice}</p>
            </div>
          </div>

          <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 overflow-hidden">
            {(data?.account.capabilities || []).map((cap) => (
              <div
                key={cap.feature}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-4 py-3 text-xs bg-white"
              >
                <div className="flex items-start gap-2.5">
                  {cap.supported_via_official_api ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  ) : (
                    <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                  )}
                  <div>
                    <div className="font-bold text-[#002244]">{cap.feature}</div>
                    <div className="text-slate-500">{cap.explanation}</div>
                  </div>
                </div>
                <span
                  className={`shrink-0 rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                    cap.supported_via_official_api
                      ? 'bg-emerald-50 text-emerald-700'
                      : 'bg-rose-50 text-rose-700'
                  }`}
                >
                  {cap.mode.replace(/_/g, ' ')}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Recent Projects & Audit Logs */}
      {data && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          <div className="xl:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-card">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-[#002244]">Recent Behance Projects</h3>
              <button
                onClick={() => onNavigate('publishing_queue')}
                className="text-xs font-bold text-[#1A2853] hover:underline"
              >
                View All Queue
              </button>
            </div>
            {data.recent_projects.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-10 text-center">
                <Sparkles className="mx-auto h-8 w-8 text-slate-300" />
                <p className="mt-2 text-sm font-bold text-[#002244]">No Behance projects built yet</p>
                <p className="mt-1 text-xs text-slate-500">
                  Use the AI Project Builder to convert your downloaded JSOMTECH Facebook posters into a complete case study.
                </p>
                <button
                  onClick={() => onNavigate('ai_builder')}
                  className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827]"
                >
                  Launch AI Project Builder
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <div className="space-y-3">
                {data.recent_projects.map((proj) => (
                  <div
                    key={proj.id}
                    className="flex items-center gap-4 rounded-xl border border-slate-200 p-3 hover:bg-slate-50 transition"
                  >
                    <div className="h-16 w-20 shrink-0 overflow-hidden rounded-lg bg-[#002244] border border-slate-200">
                      {proj.cover_url ? (
                        <img
                          src={proj.cover_url}
                          alt={proj.title}
                          className="h-full w-full object-cover"
                        />
                      ) : (
                        <div className="flex h-full items-center justify-center text-[10px] font-bold text-[#97F827]">
                          COVER
                        </div>
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="truncate text-sm font-bold text-[#002244]">{proj.title}</span>
                        <StatusBadge status={proj.status} />
                      </div>
                      <div className="mt-1 text-xs text-slate-500">
                        {proj.category} • {proj.image_count} poster(s) • {proj.brand_or_client}
                      </div>
                    </div>
                    <button
                      onClick={() => onNavigate('ai_builder', proj.id)}
                      className="shrink-0 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-bold text-[#002244] hover:bg-white"
                    >
                      Open
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="xl:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-card">
            <div className="flex items-center gap-2 mb-4">
              <Info className="h-4 w-4 text-[#1A2853]" />
              <h3 className="text-base font-bold text-[#002244]">Behance Automation Logs</h3>
            </div>
            {data.recent_logs.length === 0 ? (
              <p className="text-xs text-slate-500 py-8 text-center">No Behance activity logged yet.</p>
            ) : (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {data.recent_logs.map((log) => (
                  <div
                    key={log.id}
                    className="rounded-xl border border-slate-100 bg-slate-50/80 p-3 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <StatusBadge status={log.status} />
                      <span className="text-[10px] text-slate-400">{formatDateTime(log.created_at)}</span>
                    </div>
                    <div className="font-semibold text-[#002244]">{log.action.replace(/_/g, ' ')}</div>
                    <p className="text-slate-600 leading-relaxed">{log.message}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

const KpiBox: React.FC<{ label: string; value: number | string; accent?: boolean; highlight?: boolean }> = ({
  label,
  value,
  accent,
  highlight,
}) => (
  <div
    className={`rounded-2xl border p-4 shadow-card ${
      accent
        ? 'border-[#002244] bg-[#002244] text-white'
        : 'border-slate-200 bg-white text-[#002244]'
    }`}
  >
    <div className={`text-[11px] font-semibold uppercase tracking-wider ${accent ? 'text-slate-300' : 'text-slate-500'}`}>
      {label}
    </div>
    <div
      className={`mt-1.5 text-2xl font-extrabold tabular-nums ${
        highlight ? 'text-emerald-600' : accent ? 'text-[#97F827]' : 'text-[#002244]'
      }`}
    >
      {value}
    </div>
  </div>
);

const StudioShortcut: React.FC<{
  title: string;
  desc: string;
  icon: React.ComponentType<{ className?: string }>;
  onClick: () => void;
}> = ({ title, desc, icon: Icon, onClick }) => (
  <button
    onClick={onClick}
    className="group text-left rounded-2xl border border-slate-200 bg-white p-5 shadow-card transition hover:border-[#002244] hover:shadow-md"
  >
    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#002244]/5 text-[#002244] group-hover:bg-[#002244] group-hover:text-[#97F827] transition">
      <Icon className="h-5 w-5" />
    </div>
    <h3 className="mt-3 text-sm font-bold text-[#002244]">{title}</h3>
    <p className="mt-1 text-xs text-slate-500 leading-relaxed">{desc}</p>
  </button>
);
