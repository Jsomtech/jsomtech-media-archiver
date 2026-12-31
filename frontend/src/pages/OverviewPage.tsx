import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  Clock,
  CopyCheck,
  DownloadCloud,
  HardDrive,
  ImageIcon,
  Images,
  Link2,
  Newspaper,
  Play,
  RefreshCw,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, formatBytes, formatDateTime } from '../lib/api';
import type { DashboardOverview, NavSection } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

interface OverviewPageProps {
  onNavigate: (section: NavSection) => void;
  onStartDownloadNow: () => Promise<void>;
  refreshSignal: number;
}

const CHART_COLORS = ['#002244', '#1A2853', '#97F827', '#0EA5E9', '#64748B'];

export const OverviewPage: React.FC<OverviewPageProps> = ({
  onNavigate,
  onStartDownloadNow,
  refreshSignal,
}) => {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setError(null);
      const res = await api.getDashboardOverview();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [refreshSignal]);

  const handleHeroDownload = async () => {
    if (!data?.is_configured) {
      onNavigate('connection');
      return;
    }
    setStarting(true);
    try {
      await onStartDownloadNow();
      onNavigate('downloader');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start download.');
    } finally {
      setStarting(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="flex items-center gap-3 text-sm font-medium text-slate-500">
          <RefreshCw className="h-5 w-5 animate-spin text-[#002244]" />
          Loading archive telemetry...
        </div>
      </div>
    );
  }

  const outcomeData = data
    ? [
        { name: 'Downloaded', count: data.download_stats.downloaded, fill: '#002244' },
        { name: 'Duplicates', count: data.download_stats.duplicates, fill: '#1A2853' },
        { name: 'Pending', count: data.download_stats.pending, fill: '#F59E0B' },
        { name: 'Failed', count: data.download_stats.failed, fill: '#E11D48' },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-[#002244] via-[#1A2853] to-[#002244] p-6 sm:p-8 text-white shadow-elevated">
        <div className="pointer-events-none absolute -right-12 -top-12 h-56 w-56 rounded-full bg-[#97F827]/15 blur-3xl" />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-[#97F827] ring-1 ring-white/15">
              <span>JSOMTECH – Digital Solutions & Technology Innovation</span>
            </div>
            <h1 className="mt-3 text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              JSOMTECH MEDIA ARCHIVE
            </h1>
            <p className="mt-1.5 text-sm sm:text-base text-slate-200">
              Your Creative History. Organized. Preserved. Accessible.
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-slate-300">
              <span className="rounded-lg bg-white/10 px-2.5 py-1">
                Page:{' '}
                <strong className="text-white">
                  {data?.connected_page_name || data?.connected_page_id || 'Not connected'}
                </strong>
              </span>
              {data?.active_job && (
                <span className="inline-flex items-center gap-2 rounded-lg bg-white/10 px-2.5 py-1">
                  Latest Job: <strong className="text-[#97F827]">{data.active_job.job_uid}</strong>
                  <StatusBadge status={data.active_job.status} />
                </span>
              )}
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-3 shrink-0">
            <button
              onClick={handleHeroDownload}
              disabled={starting}
              className="inline-flex items-center justify-center gap-2.5 rounded-xl bg-[#97F827] px-6 py-3.5 text-sm font-extrabold tracking-wide text-[#002244] shadow-lg transition hover:bg-[#a9ff47] active:scale-[0.99] disabled:opacity-60"
            >
              <DownloadCloud className="h-5 w-5" />
              {starting
                ? 'STARTING ARCHIVE...'
                : data?.is_configured
                  ? 'DOWNLOAD ALL POSTERS'
                  : 'CONNECT META PAGE'}
            </button>
            <button
              onClick={() => onNavigate('exports')}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-white/10 px-5 py-3.5 text-sm font-semibold text-white ring-1 ring-white/20 transition hover:bg-white/15"
            >
              Export Center
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Clear Connection Setup Callout if Credentials Unavailable */}
      {data && !data.is_configured && (
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 rounded-2xl border border-amber-200 bg-amber-50/90 p-5 shadow-card">
          <div className="flex items-start gap-3.5">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-100 text-amber-700">
              <Link2 className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-amber-950">
                Meta Graph API Credentials Not Configured
              </h2>
              <p className="mt-0.5 text-xs sm:text-sm text-amber-800 leading-relaxed">
                This dashboard displays strictly real archived data from your local database.
                Configure your Meta Page ID and Page Access Token (or User Token to auto-discover
                your JSOMTECH Page) to begin archiving posters.
              </p>
            </div>
          </div>
          <button
            onClick={() => onNavigate('connection')}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-[#002244] px-4 py-2.5 text-xs font-bold text-white hover:bg-[#1A2853]"
          >
            Setup Facebook Connection
            <ArrowRight className="h-4 w-4 text-[#97F827]" />
          </button>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* 7 Overview Metric Cards */}
      {data && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            label="Total Accessible Posts"
            value={data.total_accessible_posts.toLocaleString()}
            hint={`${data.total_text_only_posts.toLocaleString()} text-only ignored`}
            icon={Newspaper}
            onClick={() => onNavigate('posts')}
          />
          <MetricCard
            label="Total Image Posts"
            value={data.total_image_posts.toLocaleString()}
            hint={`${data.pending_attachments.toLocaleString()} image(s) pending`}
            icon={ImageIcon}
            onClick={() => onNavigate('posts')}
          />
          <MetricCard
            label="Downloaded Posters"
            value={data.total_downloaded_posters.toLocaleString()}
            hint="Verified via Pillow & SHA-256"
            icon={Images}
            accent
            onClick={() => onNavigate('gallery')}
          />
          <MetricCard
            label="Downloaded Storage"
            value={formatBytes(data.total_downloaded_bytes)}
            hint="Organized by Year / Month"
            icon={HardDrive}
            onClick={() => onNavigate('settings')}
          />
          <MetricCard
            label="Duplicates Detected"
            value={data.duplicate_images_detected.toLocaleString()}
            hint="Prevented duplicate downloads"
            icon={CopyCheck}
            onClick={() => onNavigate('duplicates')}
          />
          <MetricCard
            label="Failed Downloads"
            value={data.failed_downloads.toLocaleString()}
            hint={data.failed_downloads > 0 ? 'Retry available in Downloader' : 'Zero active failures'}
            icon={AlertCircle}
            danger={data.failed_downloads > 0}
            onClick={() => onNavigate('downloader')}
          />
          <div className="sm:col-span-2 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-card flex flex-col justify-between">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <Clock className="h-4 w-4 text-[#1A2853]" />
                Latest Archive Activity
              </div>
              {data.latest_activity.status && (
                <StatusBadge status={data.latest_activity.status} />
              )}
            </div>
            <p className="mt-2.5 text-sm font-medium text-[#002244] leading-relaxed">
              {data.latest_activity.summary}
            </p>
            <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
              <span>
                {data.latest_activity.timestamp
                  ? formatDateTime(data.latest_activity.timestamp)
                  : 'Waiting for first archive sync'}
              </span>
              {data.active_job && (
                <button
                  onClick={() => onNavigate('downloader')}
                  className="inline-flex items-center gap-1 font-semibold text-[#002244] hover:underline"
                >
                  <Play className="h-3.5 w-3.5" />
                  Open Downloader
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 4 Recharts Analytics Cards */}
      {data && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          {/* Chart 1: Images Downloaded by Month */}
          <ChartCard
            title="Images Downloaded by Month"
            subtitle="Archived posters grouped by publication month (YYYY-MM)"
            empty={data.images_by_month.length === 0}
            emptyHint="Run the Bulk Downloader to visualize monthly poster volume."
          >
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={data.images_by_month}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#475569' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="downloaded" name="Posters" fill="#002244" radius={[6, 6, 0, 0]} />
                <Bar dataKey="duplicates" name="Duplicates" fill="#97F827" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>

          {/* Chart 2: Posts Retrieved by Year */}
          <ChartCard
            title="Posts Retrieved by Year"
            subtitle="Accessible published Facebook posts split by image vs text-only"
            empty={data.posts_by_year.length === 0}
            emptyHint="Historical yearly breakdown will populate after connecting and syncing posts."
          >
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={data.posts_by_year}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#475569' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="image_posts" name="Image Posts" stackId="a" fill="#1A2853" radius={[0, 0, 0, 0]} />
                <Bar dataKey="text_only_posts" name="Text-Only Posts" stackId="a" fill="#94A3B8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>

          {/* Chart 3: Image Format Distribution */}
          <ChartCard
            title="Image Format Distribution"
            subtitle="Actual file formats verified by Pillow inspection"
            empty={data.format_distribution.length === 0}
            emptyHint="Format distribution (JPEG, PNG, WEBP, GIF) appears once posters are archived."
          >
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie
                  data={data.format_distribution}
                  dataKey="count"
                  nameKey="format"
                  cx="50%"
                  cy="50%"
                  innerRadius={58}
                  outerRadius={95}
                  paddingAngle={3}
                  label={({ format, count }) => `${format} (${count})`}
                >
                  {data.format_distribution.map((entry, idx) => (
                    <Cell key={entry.format} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </ChartCard>

          {/* Chart 4: Download Success & Failure Statistics */}
          <ChartCard
            title="Download Success & Failure Statistics"
            subtitle="Overall archival integrity across downloaded, duplicate, pending, and failed items"
            empty={
              data.download_stats.downloaded === 0 &&
              data.download_stats.duplicates === 0 &&
              data.download_stats.failed === 0 &&
              data.download_stats.pending === 0
            }
            emptyHint="Live archival outcomes will appear here once a download job begins."
          >
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={outcomeData} layout="vertical" margin={{ left: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                <YAxis type="category" dataKey="name" tick={{ fontSize: 12, fill: '#002244' }} width={90} />
                <Tooltip />
                <Bar dataKey="count" name="Items" radius={[0, 6, 6, 0]}>
                  {outcomeData.map((item) => (
                    <Cell key={item.name} fill={item.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>
        </div>
      )}
    </div>
  );
};

const MetricCard: React.FC<{
  label: string;
  value: string;
  hint: string;
  icon: React.ComponentType<{ className?: string }>;
  accent?: boolean;
  danger?: boolean;
  onClick?: () => void;
}> = ({ label, value, hint, icon: Icon, accent, danger, onClick }) => (
  <button
    onClick={onClick}
    className={`group text-left rounded-2xl border p-5 shadow-card transition hover:shadow-md ${
      accent
        ? 'border-[#002244]/15 bg-[#002244] text-white'
        : 'border-slate-200/90 bg-white text-[#002244]'
    }`}
  >
    <div className="flex items-center justify-between">
      <span
        className={`text-xs font-semibold uppercase tracking-wider ${
          accent ? 'text-slate-300' : 'text-slate-500'
        }`}
      >
        {label}
      </span>
      <div
        className={`flex h-9 w-9 items-center justify-center rounded-xl ${
          accent
            ? 'bg-[#1A2853] text-[#97F827]'
            : danger
              ? 'bg-rose-50 text-rose-600'
              : 'bg-slate-100 text-[#002244] group-hover:bg-[#002244] group-hover:text-[#97F827]'
        } transition-colors`}
      >
        <Icon className="h-4 w-4" />
      </div>
    </div>
    <div className="mt-3 text-2xl sm:text-3xl font-extrabold tabular-nums tracking-tight">
      {value}
    </div>
    <p className={`mt-1.5 text-xs ${accent ? 'text-slate-300' : 'text-slate-500'}`}>{hint}</p>
  </button>
);

const ChartCard: React.FC<{
  title: string;
  subtitle: string;
  empty: boolean;
  emptyHint: string;
  children: React.ReactNode;
}> = ({ title, subtitle, empty, emptyHint, children }) => (
  <div className="rounded-2xl border border-slate-200/90 bg-white p-5 sm:p-6 shadow-card">
    <div className="mb-4">
      <h3 className="text-base font-bold text-[#002244]">{title}</h3>
      <p className="text-xs text-slate-500">{subtitle}</p>
    </div>
    {empty ? (
      <div className="flex h-[240px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-6 text-center">
        <p className="text-sm font-semibold text-slate-600">No archived data yet</p>
        <p className="mt-1 text-xs text-slate-500 max-w-xs">{emptyHint}</p>
      </div>
    ) : (
      children
    )}
  </div>
);
