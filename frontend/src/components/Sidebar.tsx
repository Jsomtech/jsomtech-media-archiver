import React from 'react';
import {
  Activity,
  Award,
  Briefcase,
  Chrome,
  CopyCheck,
  DownloadCloud,
  ExternalLink,
  FileArchive,
  FolderKanban,
  Images,
  LayoutDashboard,
  Link2,
  Newspaper,
  Palette,
  Send,
  Settings,
  Sparkles,
  X,
} from 'lucide-react';
import type { NavSection } from '../types/api';

interface SidebarProps {
  active: NavSection;
  onNavigate: (section: NavSection) => void;
  isConfigured: boolean;
  isJobRunning: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

interface NavGroup {
  heading: string;
  items: Array<{
    id: NavSection;
    label: string;
    subtitle?: string;
    icon: React.ComponentType<{ className?: string }>;
  }>;
}

const NAV_GROUPS: NavGroup[] = [
  {
    heading: 'Facebook Archive',
    items: [
      { id: 'overview', label: 'Overview', icon: LayoutDashboard },
      { id: 'connection', label: 'Facebook Connection', icon: Link2 },
      { id: 'posts', label: 'All Posts', icon: Newspaper },
      { id: 'gallery', label: 'Image Gallery', icon: Images },
      { id: 'downloader', label: 'Bulk Downloader', icon: DownloadCloud },
      { id: 'duplicates', label: 'Duplicate Images', icon: CopyCheck },
    ],
  },
  {
    heading: 'Behance Studio',
    items: [
      { id: 'behance_portfolio', label: 'Behance Portfolio', subtitle: 'Hub', icon: Briefcase },
      { id: 'chrome_assistant', label: 'Chrome Upload', subtitle: '10-Step', icon: Chrome },
      { id: 'collections', label: 'Project Collections', subtitle: 'Smart', icon: FolderKanban },
      { id: 'ai_builder', label: 'AI Project Builder', icon: Sparkles },
      { id: 'cover_designer', label: 'Cover Designer', icon: Palette },
      { id: 'publishing_queue', label: 'Publishing Queue', icon: Send },
      { id: 'published_projects', label: 'Published Projects', icon: Award },
    ],
  },
  {
    heading: 'Output & System',
    items: [
      { id: 'exports', label: 'Export Center', icon: FileArchive },
      { id: 'settings', label: 'Settings', icon: Settings },
    ],
  },
];

export const Sidebar: React.FC<SidebarProps> = ({
  active,
  onNavigate,
  isConfigured,
  isJobRunning,
  mobileOpen,
  onCloseMobile,
}) => {
  const sidebarBody = (
    <div className="flex h-full flex-col bg-[#002244] text-white select-none">
      {/* Brand Header */}
      <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-[#1A2853] ring-1 ring-white/15 shadow-sm">
            <span className="text-lg font-extrabold tracking-tight text-white">J</span>
            <span className="absolute -right-1 -top-1 h-3 w-3 rounded-full bg-[#97F827] ring-2 ring-[#002244]" />
          </div>
          <div className="min-w-0">
            <div className="text-sm font-extrabold tracking-wide text-white leading-tight">
              JSOMTECH
            </div>
            <div className="text-[11px] font-semibold uppercase tracking-widest text-[#97F827]">
              MEDIA ARCHIVE
            </div>
          </div>
        </div>
        <button
          onClick={onCloseMobile}
          className="rounded-lg p-1.5 text-white/70 hover:bg-white/10 hover:text-white lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Live Status Pill */}
      <div className="px-4 pt-3.5 pb-1">
        <div className="flex items-center justify-between rounded-xl bg-[#1A2853]/90 px-3 py-2 text-xs ring-1 ring-white/10">
          <div className="flex items-center gap-2 min-w-0">
            <span
              className={`h-2.5 w-2.5 shrink-0 rounded-full ${
                isJobRunning
                  ? 'bg-[#97F827] animate-pulse'
                  : isConfigured
                    ? 'bg-emerald-400'
                    : 'bg-amber-400'
              }`}
            />
            <span className="truncate font-medium text-white/90">
              {isJobRunning
                ? 'Archiving Live...'
                : isConfigured
                  ? 'Meta API Connected'
                  : 'Meta Setup Needed'}
            </span>
          </div>
          {isJobRunning && <Activity className="h-3.5 w-3.5 text-[#97F827] animate-pulse" />}
        </div>
      </div>

      {/* Grouped Navigation */}
      <nav className="flex-1 space-y-4 overflow-y-auto px-3 py-3">
        {NAV_GROUPS.map((group) => (
          <div key={group.heading}>
            <div className="px-3 pb-1.5 text-[10px] font-bold uppercase tracking-widest text-slate-400/90">
              {group.heading}
            </div>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const isActive = active === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      onNavigate(item.id);
                      onCloseMobile();
                    }}
                    className={`group relative flex w-full items-center gap-3 rounded-xl px-3.5 py-2 text-left text-[13px] font-medium transition-all duration-150 ${
                      isActive
                        ? 'bg-[#1A2853] text-white shadow-sm ring-1 ring-[#97F827]/40'
                        : 'text-slate-300 hover:bg-white/5 hover:text-white'
                    }`}
                  >
                    {isActive && (
                      <span className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r-full bg-[#97F827]" />
                    )}
                    <Icon
                      className={`h-4 w-4 shrink-0 transition-colors ${
                        isActive ? 'text-[#97F827]' : 'text-slate-400 group-hover:text-white'
                      }`}
                    />
                    <span className="flex-1 truncate">{item.label}</span>
                    {item.subtitle && (
                      <span
                        className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold ${
                          isActive
                            ? 'bg-[#97F827]/20 text-[#97F827]'
                            : 'bg-white/10 text-slate-300'
                        }`}
                      >
                        {item.subtitle}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Footer Brand Attribution */}
      <div className="border-t border-white/10 p-4 text-xs text-slate-400">
        <p className="font-medium text-white/85 leading-snug">
          Your Creative History. Organized. Preserved. Accessible.
        </p>
        <div className="mt-2 flex items-center justify-between text-[11px]">
          <a
            href="https://jsomtech.com"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-[#97F827] hover:underline"
          >
            jsomtech.com
            <ExternalLink className="h-3 w-3" />
          </a>
          <a
            href="https://www.facebook.com/Jsomtech"
            target="_blank"
            rel="noreferrer"
            className="text-slate-300 hover:text-white hover:underline"
          >
            FB Page
          </a>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:block lg:w-64 shadow-xl">
        {sidebarBody}
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#001730]/70 backdrop-blur-sm"
            onClick={onCloseMobile}
          />
          <div className="relative z-10 w-72 max-w-[85vw] shadow-2xl">{sidebarBody}</div>
        </div>
      )}
    </>
  );
};
