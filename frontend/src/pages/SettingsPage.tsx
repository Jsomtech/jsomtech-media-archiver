import React, { useEffect, useState } from 'react';
import { Folder, HardDrive, RefreshCw, Save, Terminal } from 'lucide-react';
import { api, formatBytes } from '../lib/api';
import type { SettingsOverview } from '../types/api';

export const SettingsPage: React.FC = () => {
  const [data, setData] = useState<SettingsOverview | null>(null);
  const [graphVersion, setGraphVersion] = useState('v22.0');
  const [timeoutSec, setTimeoutSec] = useState('60');
  const [maxRetries, setMaxRetries] = useState('4');
  const [delaySec, setDelaySec] = useState('0.35');
  const [highRes, setHighRes] = useState(true);
  const [postsEndpoint, setPostsEndpoint] = useState('published_posts');

  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const load = async () => {
    const res = await api.getSettings();
    setData(res);
    setGraphVersion(res.settings.meta_graph_api_version || 'v22.0');
    setTimeoutSec(res.settings.download_timeout_seconds || '60');
    setMaxRetries(res.settings.download_max_retries || '4');
    setDelaySec(res.settings.api_request_delay_seconds || '0.35');
    setHighRes((res.settings.fetch_high_res_photos || 'true') === 'true');
    setPostsEndpoint(res.settings.posts_endpoint || 'published_posts');
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedNotice(null);
    try {
      const updated = await api.updateSettings({
        meta_graph_api_version: graphVersion.trim(),
        download_timeout_seconds: Number(timeoutSec),
        download_max_retries: Number(maxRetries),
        api_request_delay_seconds: Number(delaySec),
        fetch_high_res_photos: highRes,
        posts_endpoint: postsEndpoint,
      });
      setData(updated);
      setSavedNotice('Runtime settings saved successfully.');
    } catch (err) {
      setSavedNotice(err instanceof Error ? err.message : 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">Settings & Local Storage</h1>
          <p className="text-sm text-slate-600">
            Configure download behavior, inspect JSOMTECH_MEDIA_ARCHIVE folders, and review sanitized logs.
          </p>
        </div>
        <button
          onClick={() => load()}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {/* Runtime Configuration Form */}
      <form
        onSubmit={handleSave}
        className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-5"
      >
        <h2 className="text-base font-bold text-[#002244]">Engine & Meta Graph API Runtime</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Meta Graph API Version
            </label>
            <input
              type="text"
              value={graphVersion}
              onChange={(e) => setGraphVersion(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Page Posts Edge
            </label>
            <select
              value={postsEndpoint}
              onChange={(e) => setPostsEndpoint(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm font-mono"
            >
              <option value="published_posts">published_posts (Recommended)</option>
              <option value="posts">posts</option>
              <option value="feed">feed (is_published=true)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              HTTP Timeout (seconds)
            </label>
            <input
              type="number"
              min={10}
              max={300}
              value={timeoutSec}
              onChange={(e) => setTimeoutSec(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Max Retry Attempts
            </label>
            <input
              type="number"
              min={0}
              max={10}
              value={maxRetries}
              onChange={(e) => setMaxRetries(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Pagination Delay (seconds)
            </label>
            <input
              type="number"
              min={0}
              max={10}
              step={0.05}
              value={delaySec}
              onChange={(e) => setDelaySec(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
          </div>
          <div className="flex items-center pt-5">
            <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={highRes}
                onChange={(e) => setHighRes(e.target.checked)}
                className="h-4 w-4 rounded accent-[#002244]"
              />
              Fetch highest-resolution photo variants
            </label>
          </div>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-slate-100">
          <span className="text-xs font-medium text-emerald-700">{savedNotice || ''}</span>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#002244] px-5 py-2.5 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
          >
            <Save className="h-4 w-4" />
            {saving ? 'Saving...' : 'Save Settings'}
          </button>
        </div>
      </form>

      {/* Storage Directory Breakdown */}
      {data && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4">
          <div className="flex items-center gap-2">
            <HardDrive className="h-5 w-5 text-[#1A2853]" />
            <h2 className="text-base font-bold text-[#002244]">Local Archive Directory Structure</h2>
          </div>
          <div className="text-xs text-slate-500 space-y-1 font-mono bg-slate-50 p-3.5 rounded-xl">
            <div>Archive Root: {data.archive_root}</div>
            <div>SQLite DB: {data.database_path}</div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {data.directories.map((dir) => (
              <div
                key={dir.name}
                className="rounded-xl border border-slate-200 p-4 flex items-start gap-3"
              >
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#002244]/5 text-[#002244]">
                  <Folder className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <div className="font-mono text-xs font-bold text-[#002244]">{dir.name}/</div>
                  <div className="mt-1 text-xs text-slate-600 tabular-nums">
                    {dir.file_count} file(s) • <strong>{formatBytes(dir.total_bytes)}</strong>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Sanitized Application Logs */}
      <div className="rounded-2xl border border-slate-200 bg-[#001730] text-slate-200 p-5 shadow-card">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#97F827] mb-3">
          <Terminal className="h-4 w-4" />
          Sanitized Application Logs (Logs/app.log)
        </div>
        <div className="max-h-64 overflow-y-auto font-mono text-[11px] leading-relaxed space-y-1">
          {data && data.recent_logs.length > 0 ? (
            data.recent_logs.map((line, i) => (
              <div key={i} className="break-all text-slate-300">
                {line}
              </div>
            ))
          ) : (
            <div className="text-slate-400">
              No log lines written yet. All access tokens and secrets are automatically redacted from logs.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
