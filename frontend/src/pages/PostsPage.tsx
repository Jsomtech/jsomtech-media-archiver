import React, { useEffect, useState } from 'react';
import {
  Calendar,
  ExternalLink,
  FileText,
  Image as ImageIcon,
  Layers,
  Search,
} from 'lucide-react';
import { api, formatDate } from '../lib/api';
import type { PaginatedPosts } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

const FILTERS = [
  { key: 'all', label: 'All Posts' },
  { key: 'image_posts', label: 'Image Posts' },
  { key: 'text_only', label: 'Text-Only' },
  { key: 'multiple_images', label: 'Multiple Images' },
  { key: 'downloaded', label: 'Downloaded' },
  { key: 'pending', label: 'Pending' },
  { key: 'failed', label: 'Failed' },
];

export const PostsPage: React.FC = () => {
  const [filterBy, setFilterBy] = useState('all');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<PaginatedPosts | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .listPosts({ filter_by: filterBy, search: search.trim() || undefined, page, page_size: 20 })
      .then(setData)
      .finally(() => setLoading(false));
  }, [filterBy, search, page]);

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#002244]">All Facebook Posts</h1>
          <p className="text-sm text-slate-600">
            Track every published JSOMTECH Facebook post retrieved via Meta Graph API.
          </p>
        </div>

        <div className="relative w-full sm:w-80">
          <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search captions or post ID..."
            className="w-full rounded-xl border border-slate-200 bg-white pl-10 pr-4 py-2 text-sm focus:border-[#002244] focus:outline-none focus:ring-2 focus:ring-[#002244]/15"
          />
        </div>
      </div>

      {/* Filter Pills */}
      <div className="flex flex-wrap gap-2">
        {FILTERS.map((f) => {
          const active = filterBy === f.key;
          const cnt = data?.counts?.[f.key] ?? 0;
          return (
            <button
              key={f.key}
              onClick={() => {
                setFilterBy(f.key);
                setPage(1);
              }}
              className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                active
                  ? 'bg-[#002244] text-white shadow-sm'
                  : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
              }`}
            >
              <span>{f.label}</span>
              <span
                className={`rounded-md px-1.5 py-0.5 text-[11px] tabular-nums ${
                  active ? 'bg-[#97F827] text-[#002244] font-bold' : 'bg-slate-100 text-slate-600'
                }`}
              >
                {cnt}
              </span>
            </button>
          );
        })}
      </div>

      {/* Posts Table / Cards */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-card">
        {loading ? (
          <div className="p-12 text-center text-sm text-slate-500">Loading posts...</div>
        ) : !data || data.items.length === 0 ? (
          <div className="p-14 text-center">
            <FileText className="mx-auto h-10 w-10 text-slate-300" />
            <h3 className="mt-3 text-base font-bold text-[#002244]">No posts match this filter</h3>
            <p className="mt-1 text-sm text-slate-500">
              Connect your Facebook Page and run the Bulk Downloader to archive published posts.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {data.items.map((post) => (
              <div
                key={post.id}
                className="flex flex-col sm:flex-row gap-4 p-4 sm:p-5 hover:bg-slate-50/70 transition"
              >
                {/* Thumbnail */}
                <div className="h-24 w-24 shrink-0 overflow-hidden rounded-xl bg-slate-100 border border-slate-200 flex items-center justify-center">
                  {post.thumbnail_url ? (
                    <img
                      src={post.thumbnail_url}
                      alt={post.fb_post_id}
                      className="h-full w-full object-cover"
                      loading="lazy"
                    />
                  ) : post.has_images ? (
                    <ImageIcon className="h-7 w-7 text-slate-400" />
                  ) : (
                    <FileText className="h-7 w-7 text-slate-300" />
                  )}
                </div>

                {/* Details */}
                <div className="min-w-0 flex-1 flex flex-col justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={post.download_status} />
                      <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                        {post.image_count > 1 ? (
                          <Layers className="h-3.5 w-3.5 text-[#1A2853]" />
                        ) : (
                          <ImageIcon className="h-3.5 w-3.5 text-slate-500" />
                        )}
                        {post.image_count} image{post.image_count === 1 ? '' : 's'}
                      </span>
                      <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                        <Calendar className="h-3.5 w-3.5" />
                        {formatDate(post.created_time)}
                      </span>
                      <span className="font-mono text-[11px] text-slate-400">
                        ID: {post.fb_post_id}
                      </span>
                    </div>
                    <p className="mt-2 line-clamp-2 text-sm text-slate-800 leading-relaxed">
                      {post.caption || <span className="italic text-slate-400">No caption text</span>}
                    </p>
                  </div>

                  <div className="mt-3 flex items-center justify-between gap-2">
                    <span className="text-xs text-slate-500">
                      Archived: <strong className="text-[#002244]">{post.downloaded_count}</strong> /{' '}
                      {post.image_count}
                    </span>
                    {post.permalink_url && (
                      <a
                        href={post.permalink_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-[#002244] hover:bg-slate-50"
                      >
                        Open on Facebook
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-slate-600">
          <span>
            Page <strong>{page}</strong> of <strong>{totalPages}</strong> ({data?.total} posts)
          </span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-semibold disabled:opacity-40"
            >
              Previous
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-semibold disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
