import React, { useCallback, useEffect, useState } from 'react';
import { DownloadCloud, Menu, Sparkles } from 'lucide-react';
import { Sidebar } from './components/Sidebar';
import { OverviewPage } from './pages/OverviewPage';
import { ConnectionPage } from './pages/ConnectionPage';
import { PostsPage } from './pages/PostsPage';
import { GalleryPage } from './pages/GalleryPage';
import { DownloaderPage } from './pages/DownloaderPage';
import { CollectionsPage } from './pages/CollectionsPage';
import { DuplicatesPage } from './pages/DuplicatesPage';
import { ExportsPage } from './pages/ExportsPage';
import { SettingsPage } from './pages/SettingsPage';
import { BehancePortfolioPage } from './pages/BehancePortfolioPage';
import { ChromeUploadAssistantPage } from './pages/ChromeUploadAssistantPage';
import { AIProjectBuilderPage } from './pages/AIProjectBuilderPage';
import { CoverDesignerPage } from './pages/CoverDesignerPage';
import { PublishingQueuePage } from './pages/PublishingQueuePage';
import { PublishedProjectsPage } from './pages/PublishedProjectsPage';
import { api } from './lib/api';
import type { DownloadJob, NavSection } from './types/api';

const PAGE_TITLES: Record<NavSection, string> = {
  overview: 'Overview',
  connection: 'Facebook Connection',
  posts: 'All Posts',
  gallery: 'Image Gallery',
  downloader: 'Bulk Downloader',
  collections: 'Project Collections (Smart)',
  duplicates: 'Duplicate Images',
  exports: 'Export Center',
  settings: 'Settings',
  behance_portfolio: 'Behance Portfolio Hub',
  chrome_assistant: 'Chrome Behance Upload Assistant',
  ai_builder: 'AI Project Builder',
  cover_designer: 'Cover Designer',
  publishing_queue: 'Publishing Queue',
  published_projects: 'Published Projects',
};

const VALID_SECTIONS = new Set<NavSection>(Object.keys(PAGE_TITLES) as NavSection[]);

function getInitialSectionFromUrl(): NavSection {
  try {
    const param = new URLSearchParams(window.location.search).get('page') as NavSection | null;
    if (param && VALID_SECTIONS.has(param)) return param;
  } catch {
    // ignore
  }
  return 'overview';
}

export const App: React.FC = () => {
  const [section, setSection] = useState<NavSection>(getInitialSectionFromUrl);
  const [focusedBehanceProjectId, setFocusedBehanceProjectId] = useState<number | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isConfigured, setIsConfigured] = useState(false);
  const [isJobRunning, setIsJobRunning] = useState(false);
  const [liveJob, setLiveJob] = useState<DownloadJob | null>(null);
  const [refreshSignal, setRefreshSignal] = useState(0);

  const navigateTo = useCallback((nextSection: NavSection, projectId?: number) => {
    if (projectId !== undefined) {
      setFocusedBehanceProjectId(projectId);
    }
    setSection(nextSection);
    try {
      const url = new URL(window.location.href);
      if (nextSection === 'overview') {
        url.searchParams.delete('page');
      } else {
        url.searchParams.set('page', nextSection);
      }
      window.history.replaceState({}, '', url.toString());
    } catch {
      // ignore
    }
  }, []);

  const syncGlobalState = useCallback(async () => {
    try {
      const [conn, dl] = await Promise.all([
        api.getConnectionStatus(),
        api.getDownloaderStatus(),
      ]);
      setIsConfigured(conn.is_ready_for_download);
      setIsJobRunning(dl.is_running);
      setLiveJob(dl.latest_job);
      setRefreshSignal((s) => s + 1);
    } catch {
      // backend may still be starting
    }
  }, []);

  useEffect(() => {
    syncGlobalState();
  }, [syncGlobalState]);

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get('sse') === '0') return;
    const es = new EventSource('/api/downloader/stream');

    const handleJobPayload = (raw: string) => {
      try {
        const parsed = JSON.parse(raw);
        const job: DownloadJob | null =
          parsed.latest_job ?? parsed.job ?? (parsed.job_uid ? parsed : null);
        if (job) {
          setLiveJob(job);
          setIsJobRunning(job.status === 'running' || job.status === 'queued');
        }
        if (typeof parsed.is_running === 'boolean') {
          setIsJobRunning(parsed.is_running);
        }
      } catch {
        // ignore malformed frames
      }
    };

    es.addEventListener('snapshot', (e) => handleJobPayload((e as MessageEvent).data));
    es.addEventListener('job_started', (e) => handleJobPayload((e as MessageEvent).data));
    es.addEventListener('progress', (e) => handleJobPayload((e as MessageEvent).data));
    es.addEventListener('image_downloaded', (e) => {
      handleJobPayload((e as MessageEvent).data);
      setRefreshSignal((s) => s + 1);
    });
    es.addEventListener('duplicate_detected', (e) => handleJobPayload((e as MessageEvent).data));
    es.addEventListener('job_paused', (e) => {
      handleJobPayload((e as MessageEvent).data);
      setIsJobRunning(false);
      setRefreshSignal((s) => s + 1);
    });
    es.addEventListener('job_completed', (e) => {
      handleJobPayload((e as MessageEvent).data);
      setIsJobRunning(false);
      setRefreshSignal((s) => s + 1);
    });
    es.addEventListener('job_cancelled', (e) => {
      handleJobPayload((e as MessageEvent).data);
      setIsJobRunning(false);
      setRefreshSignal((s) => s + 1);
    });
    es.addEventListener('job_failed', (e) => {
      handleJobPayload((e as MessageEvent).data);
      setIsJobRunning(false);
      setRefreshSignal((s) => s + 1);
    });

    return () => {
      es.close();
    };
  }, []);

  const handleStartDownloadNow = async () => {
    const job = await api.startDownload({ fetch_high_res: true });
    setLiveJob(job);
    setIsJobRunning(true);
    setRefreshSignal((s) => s + 1);
  };

  return (
    <div className="min-h-screen bg-[#F4F6FA] text-[#002244]">
      <Sidebar
        active={section}
        onNavigate={(sec) => navigateTo(sec)}
        isConfigured={isConfigured}
        isJobRunning={isJobRunning}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="lg:pl-64 flex min-h-screen flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 sm:px-6 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-xl p-2 text-[#002244] hover:bg-slate-100 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <div className="text-sm font-bold text-[#002244]">{PAGE_TITLES[section]}</div>
              <div className="hidden sm:block text-[11px] text-slate-400">
                JSOMTECH MEDIA ARCHIVE • Facebook Archiving & Behance Portfolio Automation
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {isJobRunning && liveJob && (
              <button
                onClick={() => navigateTo('downloader')}
                className="hidden md:inline-flex items-center gap-2 rounded-full bg-[#002244] px-3.5 py-1.5 text-xs font-bold text-[#97F827]"
              >
                <span className="h-2 w-2 rounded-full bg-[#97F827] animate-ping" />
                {liveJob.images_downloaded} archived • Live
              </button>
            )}
            <button
              onClick={() => navigateTo('behance_portfolio')}
              className="hidden sm:inline-flex items-center gap-1.5 rounded-xl border border-[#002244]/20 bg-white px-3.5 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50 transition"
            >
              <Sparkles className="h-3.5 w-3.5 text-[#1A2853]" />
              Behance Studio
            </button>
            <button
              onClick={() => navigateTo(isConfigured ? 'downloader' : 'connection')}
              className="inline-flex items-center gap-2 rounded-xl bg-[#002244] px-3.5 py-2 text-xs font-bold text-white hover:bg-[#1A2853] transition"
            >
              <DownloadCloud className="h-4 w-4 text-[#97F827]" />
              <span className="hidden sm:inline">
                {isConfigured ? 'Download Posters' : 'Connect Page'}
              </span>
            </button>
          </div>
        </header>

        {/* Active Page Canvas */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1600px] w-full mx-auto">
          {section === 'overview' && (
            <OverviewPage
              onNavigate={(sec) => navigateTo(sec)}
              onStartDownloadNow={handleStartDownloadNow}
              refreshSignal={refreshSignal}
            />
          )}
          {section === 'connection' && <ConnectionPage onStatusChanged={syncGlobalState} />}
          {section === 'posts' && <PostsPage />}
          {section === 'gallery' && <GalleryPage />}
          {section === 'downloader' && (
            <DownloaderPage
              isConfigured={isConfigured}
              liveJob={liveJob}
              isRunning={isJobRunning}
              onNavigate={(sec) => navigateTo(sec)}
              onRefreshState={syncGlobalState}
            />
          )}
          {section === 'collections' && <CollectionsPage onNavigate={navigateTo} />}
          {section === 'duplicates' && <DuplicatesPage />}
          {section === 'exports' && <ExportsPage />}
          {section === 'settings' && <SettingsPage />}
          {section === 'behance_portfolio' && <BehancePortfolioPage onNavigate={navigateTo} />}
          {section === 'chrome_assistant' && (
            <ChromeUploadAssistantPage
              initialProjectId={focusedBehanceProjectId}
              onNavigate={navigateTo}
            />
          )}
          {section === 'ai_builder' && (
            <AIProjectBuilderPage
              initialProjectId={focusedBehanceProjectId}
              onNavigate={navigateTo}
            />
          )}
          {section === 'cover_designer' && (
            <CoverDesignerPage
              initialProjectId={focusedBehanceProjectId}
              onNavigate={navigateTo}
            />
          )}
          {section === 'publishing_queue' && (
            <PublishingQueuePage
              initialProjectId={focusedBehanceProjectId}
              onNavigate={navigateTo}
            />
          )}
          {section === 'published_projects' && <PublishedProjectsPage onNavigate={navigateTo} />}
        </main>
      </div>
    </div>
  );
};

export default App;
