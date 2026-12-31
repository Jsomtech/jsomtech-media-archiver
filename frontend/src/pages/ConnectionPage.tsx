import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  Info,
  KeyRound,
  RefreshCw,
  Save,
  Search,
  ShieldCheck,
  UserCheck,
  XCircle,
} from 'lucide-react';
import { api, formatDateTime } from '../lib/api';
import type {
  ConnectionConfigStatus,
  ConnectionTestResponse,
  DiscoveredPageItem,
  PageProfileInfo,
} from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

interface ConnectionPageProps {
  onStatusChanged: () => void;
}

export const ConnectionPage: React.FC<ConnectionPageProps> = ({ onStatusChanged }) => {
  const [status, setStatus] = useState<ConnectionConfigStatus | null>(null);
  const [storedPage, setStoredPage] = useState<PageProfileInfo | null>(null);
  const [testResult, setTestResult] = useState<ConnectionTestResponse | null>(null);
  const [discoveredPages, setDiscoveredPages] = useState<DiscoveredPageItem[]>([]);

  // Form fields (tokens remain write-only — never fetched back from server)
  const [appId, setAppId] = useState('');
  const [appSecret, setAppSecret] = useState('');
  const [userToken, setUserToken] = useState('');
  const [pageId, setPageId] = useState('');
  const [pageToken, setPageToken] = useState('');
  const [graphVersion, setGraphVersion] = useState('v22.0');

  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const load = async () => {
    const [cfg, page] = await Promise.all([api.getConnectionStatus(), api.getStoredPage()]);
    setStatus(cfg);
    setStoredPage(page);
    setAppId(cfg.app_id.masked || '');
    setPageId(cfg.page_id.masked || '');
    setGraphVersion(cfg.graph_api_version || 'v22.0');
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      const payload: Record<string, unknown> = {
        meta_app_id: appId.trim(),
        meta_page_id: pageId.trim(),
        meta_graph_api_version: graphVersion.trim(),
      };
      if (appSecret.trim()) payload.meta_app_secret = appSecret.trim();
      if (userToken.trim()) payload.meta_user_access_token = userToken.trim();
      if (pageToken.trim()) payload.meta_page_access_token = pageToken.trim();

      const updated = await api.saveCredentials(payload);
      setStatus(updated);
      // Clear raw secrets from browser memory immediately after saving encrypted on backend
      setAppSecret('');
      setUserToken('');
      setPageToken('');
      setFeedback({
        type: 'success',
        text: 'Credentials saved and encrypted securely on the backend. Raw secrets are never stored in the browser.',
      });
      onStatusChanged();
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to save credentials.',
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setFeedback(null);
    try {
      const res = await api.testConnection();
      setTestResult(res);
      if (res.page_profile) setStoredPage(res.page_profile);
      await load();
      onStatusChanged();
      setFeedback({
        type: res.connected ? 'success' : 'error',
        text: res.connected
          ? `Successfully connected to Facebook Page "${res.page_profile?.name || res.page_token.owner_id}" using Graph API ${res.graph_api_version}.`
          : res.page_token.message || 'Meta API connection check reported an issue.',
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Connection test failed.',
      });
    } finally {
      setTesting(false);
    }
  };

  const handleDiscover = async () => {
    setDiscovering(true);
    setFeedback(null);
    try {
      const pages = await api.discoverPages();
      setDiscoveredPages(pages);
      if (pages.length === 0) {
        setFeedback({
          type: 'error',
          text: 'No managed Facebook Pages returned by /me/accounts. Verify your User Access Token has pages_show_list permission.',
        });
      }
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Could not discover Pages.',
      });
    } finally {
      setDiscovering(false);
    }
  };

  const handleSelectPage = async (pid: string) => {
    setFeedback(null);
    try {
      const updated = await api.selectDiscoveredPage(pid);
      setStatus(updated);
      setPageId(pid);
      setFeedback({
        type: 'success',
        text: 'Selected Page ID and its official Page Access Token were saved securely on the backend.',
      });
      await handleTest();
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Could not connect selected Page.',
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">Facebook Connection</h1>
          <p className="text-sm text-slate-600">
            Backend-only Meta Graph API integration for{' '}
            <a
              href="https://www.facebook.com/Jsomtech"
              target="_blank"
              rel="noreferrer"
              className="font-semibold text-[#1A2853] hover:underline inline-flex items-center gap-1"
            >
              facebook.com/Jsomtech
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </p>
        </div>
        <button
          onClick={handleTest}
          disabled={testing}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#002244] px-5 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-[#1A2853] disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 text-[#97F827] ${testing ? 'animate-spin' : ''}`} />
          {testing ? 'Testing Meta Graph API...' : 'Test Meta Connection'}
        </button>
      </div>

      {feedback && (
        <div
          className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${
            feedback.type === 'success'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          {feedback.type === 'success' ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          ) : (
            <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Connected Page Profile Summary */}
      {storedPage && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            {storedPage.picture_url ? (
              <img
                src={storedPage.picture_url}
                alt={storedPage.name || 'Facebook Page'}
                className="h-14 w-14 rounded-2xl object-cover ring-2 ring-[#002244]/10"
              />
            ) : (
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#002244] text-xl font-extrabold text-[#97F827]">
                J
              </div>
            )}
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-[#002244]">
                  {storedPage.name || 'Connected Facebook Page'}
                </h2>
                <StatusBadge status={status?.is_ready_for_download ? 'valid' : 'unconfigured'} />
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                Page ID: <span className="font-mono font-semibold text-slate-700">{storedPage.page_id}</span>
                {storedPage.category ? ` • ${storedPage.category}` : ''}
                {storedPage.followers_count != null
                  ? ` • ${storedPage.followers_count.toLocaleString()} followers`
                  : ''}
              </p>
              {storedPage.last_synced_at && (
                <p className="text-xs text-slate-400 mt-0.5">
                  Last archive sync: {formatDateTime(storedPage.last_synced_at)}
                </p>
              )}
            </div>
          </div>
          {storedPage.link && (
            <a
              href={storedPage.link}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-[#002244] hover:bg-slate-50"
            >
              View Page on Facebook
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      )}

      {/* 3-Tier Credential Configuration Form */}
      <form onSubmit={handleSave} className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Card 1: Page Access Token & Page ID (Required for archiving) */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <span className="inline-flex items-center gap-1 rounded-md bg-[#002244] px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[#97F827]">
                1. Required for Archiving
              </span>
              <h3 className="mt-2 text-base font-bold text-[#002244] flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-[#1A2853]" />
                Page Access Token & ID
              </h3>
            </div>
            <StatusBadge status={status?.page_access_token.configured ? 'valid' : 'unconfigured'} />
          </div>
          <p className="text-xs text-slate-500 leading-relaxed">
            Scoped specifically to your JSOMTECH Facebook Page. Used exclusively by the Python
            backend to list published Page posts and download authorized images.
          </p>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              META_PAGE_ID
            </label>
            <input
              type="text"
              value={pageId}
              onChange={(e) => setPageId(e.target.value)}
              placeholder="e.g. 104556677889900"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-[#002244] focus:outline-none focus:ring-2 focus:ring-[#002244]/15"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-semibold text-slate-700">
                META_PAGE_ACCESS_TOKEN
              </label>
              {status?.page_access_token.configured && (
                <span className="text-[11px] font-mono text-emerald-700">
                  Saved ({status.page_access_token.masked})
                </span>
              )}
            </div>
            <input
              type="password"
              autoComplete="off"
              value={pageToken}
              onChange={(e) => setPageToken(e.target.value)}
              placeholder={
                status?.page_access_token.configured
                  ? 'Leave blank to keep existing encrypted token'
                  : 'Paste Page Access Token (EAA...)'
              }
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-[#002244] focus:outline-none focus:ring-2 focus:ring-[#002244]/15"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              META_GRAPH_API_VERSION
            </label>
            <input
              type="text"
              value={graphVersion}
              onChange={(e) => setGraphVersion(e.target.value)}
              placeholder="v22.0"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm font-mono focus:border-[#002244] focus:outline-none focus:ring-2 focus:ring-[#002244]/15"
            />
            <p className="mt-1 text-[11px] text-slate-400">
              Configurable to the current Meta Graph API version supported by your Meta App.
            </p>
          </div>
        </div>

        {/* Card 2: User Access Token (Page Discovery) */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-slate-600">
                2. User Authentication
              </span>
              <h3 className="mt-2 text-base font-bold text-[#002244] flex items-center gap-2">
                <UserCheck className="h-4 w-4 text-[#1A2853]" />
                User Access Token
              </h3>
            </div>
            <StatusBadge status={status?.user_access_token.configured ? 'valid' : 'unconfigured'} />
          </div>
          <p className="text-xs text-slate-500 leading-relaxed">
            Identifies your personal Meta admin account. Optional if you already have a Page Access
            Token, or use it below to auto-discover your Pages via <code className="font-mono">/me/accounts</code>.
          </p>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-semibold text-slate-700">
                META_USER_ACCESS_TOKEN
              </label>
              {status?.user_access_token.configured && (
                <span className="text-[11px] font-mono text-emerald-700">
                  Saved ({status.user_access_token.masked})
                </span>
              )}
            </div>
            <input
              type="password"
              autoComplete="off"
              value={userToken}
              onChange={(e) => setUserToken(e.target.value)}
              placeholder={
                status?.user_access_token.configured
                  ? 'Leave blank to keep existing encrypted token'
                  : 'Paste User Access Token (EAA...)'
              }
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-[#002244] focus:outline-none focus:ring-2 focus:ring-[#002244]/15"
            />
          </div>

          <button
            type="button"
            onClick={handleDiscover}
            disabled={discovering || !status?.user_access_token.configured}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-[#002244]/20 bg-slate-50 px-4 py-2.5 text-xs font-bold text-[#002244] hover:bg-slate-100 disabled:opacity-50"
          >
            <Search className="h-4 w-4" />
            {discovering ? 'Discovering Managed Pages...' : 'Discover My Facebook Pages'}
          </button>

          {discoveredPages.length > 0 && (
            <div className="space-y-2 pt-2 border-t border-slate-100">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Select Page to Connect
              </p>
              {discoveredPages.map((pg) => (
                <div
                  key={pg.page_id}
                  className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 p-2.5"
                >
                  <div className="min-w-0">
                    <div className="truncate text-xs font-bold text-[#002244]">{pg.name}</div>
                    <div className="text-[11px] font-mono text-slate-500">ID: {pg.page_id}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleSelectPage(pg.page_id)}
                    className="shrink-0 rounded-lg bg-[#002244] px-3 py-1.5 text-xs font-semibold text-[#97F827] hover:bg-[#1A2853]"
                  >
                    Connect
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Card 3: App ID & App Secret */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-slate-600">
                3. Security & Inspection
              </span>
              <h3 className="mt-2 text-base font-bold text-[#002244] flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-[#1A2853]" />
                App ID & App Secret
              </h3>
            </div>
            <StatusBadge
              status={
                status?.app_id.configured && status?.app_secret.configured
                  ? 'valid'
                  : 'unconfigured'
              }
            />
          </div>
          <p className="text-xs text-slate-500 leading-relaxed">
            Enables backend <code className="font-mono">/debug_token</code> scope & expiration
            inspection and HMAC-SHA256 <code className="font-mono">appsecret_proof</code> request signing.
          </p>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">META_APP_ID</label>
            <input
              type="text"
              value={appId}
              onChange={(e) => setAppId(e.target.value)}
              placeholder="e.g. 987654321012345"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-[#002244] focus:outline-none focus:ring-2 focus:ring-[#002244]/15"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-semibold text-slate-700">META_APP_SECRET</label>
              {status?.app_secret.configured && (
                <span className="text-[11px] font-mono text-emerald-700">
                  Saved ({status.app_secret.masked})
                </span>
              )}
            </div>
            <input
              type="password"
              autoComplete="off"
              value={appSecret}
              onChange={(e) => setAppSecret(e.target.value)}
              placeholder={
                status?.app_secret.configured
                  ? 'Leave blank to keep existing encrypted secret'
                  : 'Paste App Secret'
              }
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-[#002244] focus:outline-none focus:ring-2 focus:ring-[#002244]/15"
            />
          </div>

          <div className="pt-2">
            <button
              type="submit"
              disabled={saving}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#97F827] px-4 py-3 text-sm font-extrabold text-[#002244] shadow-sm hover:bg-[#a9ff47] disabled:opacity-60"
            >
              <Save className="h-4 w-4" />
              {saving ? 'Encrypting & Saving...' : 'Save Credentials Securely'}
            </button>
          </div>
        </div>
      </form>

      {/* Live Token Validation Results */}
      {testResult && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {[testResult.page_token, testResult.user_token].map((tok) => (
            <div
              key={tok.token_kind}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card"
            >
              <div className="flex items-center justify-between">
                <h4 className="text-sm font-bold text-[#002244] uppercase tracking-wide">
                  {tok.token_kind === 'page' ? 'Page Access Token Check' : 'User Access Token Check'}
                </h4>
                <StatusBadge
                  status={tok.valid ? 'valid' : tok.configured ? 'invalid' : 'unconfigured'}
                />
              </div>
              <p className="mt-2 text-sm text-slate-700">{tok.message}</p>
              <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-500">
                {tok.token_type && (
                  <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono">
                    Type: {tok.token_type}
                  </span>
                )}
                {tok.is_never_expiring ? (
                  <span className="rounded-lg bg-emerald-50 px-2.5 py-1 font-medium text-emerald-700">
                    Never-expiring token
                  </span>
                ) : tok.expires_at ? (
                  <span className="rounded-lg bg-slate-100 px-2.5 py-1">
                    Expires: {formatDateTime(tok.expires_at)}
                  </span>
                ) : null}
              </div>
              {tok.granted_scopes.length > 0 && (
                <div className="mt-3">
                  <div className="text-[11px] font-semibold text-slate-500 mb-1.5">
                    Granted Scopes
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {tok.granted_scopes.map((s) => (
                      <span
                        key={s}
                        className="rounded-md bg-[#002244]/5 px-2 py-0.5 font-mono text-[11px] text-[#002244]"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Official API Retrieval Coverage & Restrictions */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card">
        <div className="flex items-center gap-2.5">
          <Info className="h-5 w-5 text-[#1A2853]" />
          <h3 className="text-base font-bold text-[#002244]">
            Meta Graph API Retrieval Coverage & Access Restrictions
          </h3>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2 text-xs sm:text-sm text-slate-600 leading-relaxed">
          <div className="rounded-xl bg-slate-50 p-4 border border-slate-100">
            <div className="font-bold text-[#002244] mb-1.5">What This System Archives</div>
            <ul className="list-disc pl-4 space-y-1">
              <li>Published image posts and multi-image carousels from your connected Page.</li>
              <li>Highest-resolution image URLs exposed by official Graph API endpoints.</li>
              <li>Complete metadata: captions, publication timestamps, permalinks, dimensions, and SHA-256 hashes.</li>
            </ul>
          </div>
          <div className="rounded-xl bg-amber-50/60 p-4 border border-amber-100">
            <div className="font-bold text-amber-950 mb-1.5 flex items-center gap-1.5">
              <AlertTriangle className="h-4 w-4 text-amber-700" />
              Official API Boundaries
            </div>
            <ul className="list-disc pl-4 space-y-1 text-amber-900">
              <li>Only posts accessible to your Page token permissions (<code className="font-mono">pages_read_engagement</code>, <code className="font-mono">pages_show_list</code>) are returned.</li>
              <li>Deleted posts, third-party restricted reshares, or privacy-limited items cannot be fetched.</li>
              <li>Never bypasses Meta authentication, permissions, or rate limits; uses official exponential backoff.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};
