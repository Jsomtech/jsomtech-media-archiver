import React, { useEffect, useState } from 'react';
import {
  Award,
  Check,
  CheckCircle2,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  Chrome,
  Copy,
  Download,
  ExternalLink,
  FolderOpen,
  Image as ImageIcon,
  Layers,
  PackageCheck,
  Palette,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
  Square,
} from 'lucide-react';
import { api, formatBytes } from '../lib/api';
import type {
  BehanceProjectDetail,
  BehanceProjectSummary,
  ChromeOpenResult,
  ChromeStatusInfo,
  CollectionSummary,
  NavSection,
  PrepareUploadBundleResult,
} from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

const STEPS = [
  { num: 1, short: 'Select Project', title: 'STEP 1: Select a Project' },
  { num: 2, short: 'Title & Copy', title: 'STEP 2: Review Project Title, Description & Tags' },
  { num: 3, short: 'Cover Preview', title: 'STEP 3: Preview & Refine the Cover' },
  { num: 4, short: 'Presentation', title: 'STEP 4: Preview Presentation Images & Layout' },
  { num: 5, short: 'Export Files', title: 'STEP 5: Export, Optimize & Validate Project Files' },
  { num: 6, short: 'Open Chrome', title: 'STEP 6: Open Behance in Your Default Chrome Profile' },
  { num: 7, short: 'Checklist', title: 'STEP 7: Interactive Behance Upload Checklist' },
  { num: 8, short: 'Upload Guide', title: 'STEP 8: Manual Upload Workspace & Quick Copy Dock' },
  { num: 9, short: 'Confirm Done', title: 'STEP 9: Confirm Publishing Complete on Behance' },
  { num: 10, short: 'Save URL', title: 'STEP 10: Save Published Behance URL' },
];

const UPLOAD_CHECKLIST_ITEMS = [
  {
    id: 'login',
    label: 'Confirmed my Behance account is logged in inside Google Chrome (profile avatar visible).',
  },
  {
    id: 'plates',
    label: 'Uploaded ordered 1400px presentation plates (01_PRESENTATION_PLATES/) and/or optimized posters (02_OPTIMIZED_POSTERS/).',
  },
  {
    id: 'copy',
    label: 'Pasted project introduction, overview, concept, and conclusion text blocks cleanly.',
  },
  {
    id: 'cover',
    label: 'Uploaded Retina Cover (00_COVER/*_cover_1616x1264.jpg) in Behance Project Settings.',
  },
  {
    id: 'meta',
    label: 'Entered Project Title, selected Creative Fields, and pasted Behance Tags.',
  },
  {
    id: 'preview',
    label: 'Reviewed full Behance preview and clicked Publish manually on Behance.',
  },
];

interface ChromeUploadAssistantPageProps {
  initialProjectId?: number | null;
  onNavigate: (section: NavSection, projectId?: number) => void;
}

export const ChromeUploadAssistantPage: React.FC<ChromeUploadAssistantPageProps> = ({
  initialProjectId,
  onNavigate,
}) => {
  const [step, setStep] = useState<number>(1);
  const [chromeInfo, setChromeInfo] = useState<ChromeStatusInfo | null>(null);
  const [projects, setProjects] = useState<BehanceProjectSummary[]>([]);
  const [collections, setCollections] = useState<CollectionSummary[]>([]);
  const [project, setProject] = useState<BehanceProjectDetail | null>(null);

  // Step 1 quick AI build from collection
  const [quickColId, setQuickColId] = useState<string>('');
  const [buildingFromCol, setBuildingFromCol] = useState(false);

  // Step 2 editable fields
  const [title, setTitle] = useState('');
  const [descriptionBlock, setDescriptionBlock] = useState('');
  const [tagsText, setTagsText] = useState('');
  const [savingCopy, setSavingCopy] = useState(false);

  // Step 3 cover quick switcher
  const [coverTemplate, setCoverTemplate] = useState('landscape_cover');
  const [renderingCover, setRenderingCover] = useState(false);
  const [coverTick, setCoverTick] = useState(Date.now());

  // Step 4 preview mode (1-File Seamless Case Study vs Individual Plates)
  const [previewMode, setPreviewMode] = useState<'seamless' | 'plates'>('seamless');

  // Step 5 export bundle result
  const [approvalConfirmed, setApprovalConfirmed] = useState(true);
  const [preparingBundle, setPreparingBundle] = useState(false);
  const [bundleReport, setBundleReport] = useState<PrepareUploadBundleResult | null>(null);

  // Step 6 Chrome launch result
  const [launchingChrome, setLaunchingChrome] = useState(false);
  const [chromeLaunchResult, setChromeLaunchResult] = useState<ChromeOpenResult | null>(null);
  const [explorerNotice, setExplorerNotice] = useState<string | null>(null);

  // Step 7 checklist
  const [checkedItems, setCheckedItems] = useState<string[]>([]);

  // Step 9 & 10 publish confirmation
  const [publishConfirmed, setPublishConfirmed] = useState(false);
  const [publishedUrl, setPublishedUrl] = useState('');
  const [savingPublished, setSavingPublished] = useState(false);

  // Clipboard + global toast
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  const buildCombinedDescription = (p: BehanceProjectDetail) => {
    return [
      p.introduction ? `${p.introduction}` : '',
      p.overview ? `\nPROJECT OVERVIEW\n${p.overview}` : '',
      p.creative_objectives ? `\nCREATIVE OBJECTIVES\n${p.creative_objectives}` : '',
      p.design_concept ? `\nDESIGN CONCEPT\n${p.design_concept}` : '',
      p.visual_direction ? `\nVISUAL DIRECTION\n${p.visual_direction}` : '',
      p.conclusion ? `\nCONCLUSION\n${p.conclusion}` : '',
    ]
      .filter(Boolean)
      .join('\n')
      .trim();
  };

  const selectProject = async (id: number) => {
    setError(null);
    const detail = await api.getBehanceProject(id);
    setProject(detail);
    setTitle(detail.title);
    setDescriptionBlock(buildCombinedDescription(detail));
    setTagsText(detail.tags.join(', '));
    setCoverTemplate(detail.cover_template || 'landscape_cover');
    setPublishedUrl(detail.behance_project_url || '');
    setCoverTick(Date.now());
  };

  const bootstrap = async () => {
    const [ch, projs, cols] = await Promise.all([
      api.getChromeStatus(),
      api.listBehanceProjects(),
      api.listCollections(),
    ]);
    setChromeInfo(ch);
    setProjects(projs);
    setCollections(cols.filter((c) => c.image_count > 0));
    const targetId = initialProjectId ?? projs[0]?.id;
    if (targetId) {
      await selectProject(targetId);
    }
  };

  useEffect(() => {
    bootstrap().catch(() => {});
  }, [initialProjectId]);

  const copyText = async (key: string, text: string, label: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedKey(key);
    notify(`Copied ${label} to clipboard.`);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleQuickBuildCollection = async () => {
    if (!quickColId) return;
    setBuildingFromCol(true);
    setError(null);
    try {
      const built = await api.aiBuildBehanceProject({
        collection_id: Number(quickColId),
        cover_template: 'campaign_preview',
      });
      const updatedList = await api.listBehanceProjects();
      setProjects(updatedList);
      await selectProject(built.id);
      setStep(2);
      notify(`Prepared Behance project "${built.title}" from collection.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to prepare project.');
    } finally {
      setBuildingFromCol(false);
    }
  };

  const handleSaveStep2 = async () => {
    if (!project) return;
    setSavingCopy(true);
    setError(null);
    try {
      const updated = await api.updateBehanceProject(project.id, {
        title: title.trim(),
        introduction: descriptionBlock.trim(),
        tags: tagsText
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
      });
      setProject(updated);
      setProjects(await api.listBehanceProjects());
      notify('Saved title, description, and tags.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save changes.');
    } finally {
      setSavingCopy(false);
    }
  };

  const handleRegenerateCover = async (tmpl: string) => {
    if (!project) return;
    setCoverTemplate(tmpl);
    setRenderingCover(true);
    setError(null);
    try {
      const updated = await api.generateBehanceCover(project.id, {
        template: tmpl,
        headline: title.trim() || project.title,
        subtitle: project.campaign_name || project.category,
        background_style: 'jsomtech_navy',
      });
      setProject(updated);
      setCoverTick(Date.now());
      notify(`Rendered Retina 1616×1264 cover (${tmpl.replace(/_/g, ' ')}).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Cover generation failed.');
    } finally {
      setRenderingCover(false);
    }
  };

  const handlePrepareBundle = async () => {
    if (!project) return;
    setPreparingBundle(true);
    setError(null);
    try {
      const res = await api.prepareChromeUploadBundle(project.id, approvalConfirmed);
      setBundleReport(res);
      setProject(res.project);
      setProjects(await api.listBehanceProjects());
      notify(
        `Exported & validated ${res.validated_images_count} images + ZIP (${res.zip_filename}). Ready for Chrome upload!`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export & validation failed.');
    } finally {
      setPreparingBundle(false);
    }
  };

  const handleOpenChrome = async () => {
    setLaunchingChrome(true);
    setError(null);
    try {
      const res = project
        ? await api.openChromeForProject(project.id)
        : await api.openChromeEditor();
      setChromeLaunchResult(res);
      if (res.project) {
        setProject(res.project);
        setProjects(await api.listBehanceProjects());
      }
      notify(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not open Google Chrome.');
    } finally {
      setLaunchingChrome(false);
    }
  };

  const handleOpenExportFolder = async () => {
    if (!project) return;
    setError(null);
    try {
      const res = await api.openExportFolderInExplorer(project.id);
      setExplorerNotice(res.message);
      notify(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Run Step 5 first to create the export folder.');
    }
  };

  const handleOpenExtensionFolder = async () => {
    setError(null);
    try {
      const res = await api.openExtensionFolderInExplorer();
      notify(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not open extension folder.');
    }
  };

  const handleMarkPublished = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!project || !publishedUrl.trim()) return;
    setSavingPublished(true);
    setError(null);
    try {
      const updated = await api.transitionBehanceProjectStatus(project.id, {
        target_status: 'published',
        explicit_approval: true,
        behance_project_url: publishedUrl.trim(),
      });
      setProject(updated);
      setProjects(await api.listBehanceProjects());
      notify(`Saved live Behance URL! "${updated.title}" is now marked Published.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Please enter a valid https://www.behance.net/... URL.');
    } finally {
      setSavingPublished(false);
    }
  };

  const toggleChecklist = (id: string) => {
    setCheckedItems((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="rounded-2xl bg-gradient-to-br from-[#002244] via-[#1A2853] to-[#002244] p-6 text-white shadow-elevated">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-bold text-[#97F827] ring-1 ring-white/15">
              <Chrome className="h-3.5 w-3.5" />
              WINDOWS CHROME BEHANCE UPLOAD ASSISTANT
            </div>
            <h1 className="mt-2.5 text-2xl font-extrabold tracking-tight">
              10-Step Guided Behance Publishing Workflow
            </h1>
            <p className="mt-1 text-xs sm:text-sm text-slate-200 max-w-2xl">
              Opens official Behance Editor in your existing logged-in Google Chrome profile — never
              asks for Behance passwords, never touches browser cookies, and never automates prohibited publishing.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <div className="rounded-xl bg-[#001730]/80 px-3.5 py-2 text-xs ring-1 ring-white/15">
              <div className="text-[10px] uppercase tracking-wider text-slate-400">
                Windows Chrome Status
              </div>
              <div className="mt-0.5 font-bold text-[#97F827] flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {chromeInfo?.chrome_detected ? 'Google Chrome Detected (Default Profile)' : 'Manual Browser Fallback'}
              </div>
            </div>
            {project && <StatusBadge status={project.status} className="bg-white" />}
          </div>
        </div>

        {/* 10-Step Interactive Stepper Bar */}
        <div className="mt-5 grid grid-cols-2 gap-1.5 sm:grid-cols-5 lg:grid-cols-10">
          {STEPS.map((s) => {
            const isCurrent = step === s.num;
            const isDone = step > s.num;
            return (
              <button
                key={s.num}
                onClick={() => {
                  if (s.num > 1 && !project) return;
                  setStep(s.num);
                }}
                disabled={s.num > 1 && !project}
                className={`rounded-xl px-2 py-2 text-left transition ${
                  isCurrent
                    ? 'bg-[#97F827] text-[#002244] font-extrabold shadow-sm'
                    : isDone
                      ? 'bg-white/15 text-white hover:bg-white/20'
                      : 'bg-white/5 text-slate-300 hover:bg-white/10 disabled:opacity-40'
                }`}
              >
                <div className="text-[10px] font-bold opacity-80">STEP {s.num}</div>
                <div className="truncate text-[11px] font-bold">{s.short}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Persistent Quick Action Toolbar whenever a project is active */}
      {project && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-card">
          <div className="flex items-center gap-2 min-w-0">
            <span className="font-mono text-xs font-bold text-[#1A2853]">{project.project_uid}</span>
            <span className="truncate text-xs font-bold text-[#002244] max-w-xs">{title}</span>
            <StatusBadge status={project.status} />
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <CopyButton
              label="Copy Title"
              copied={copiedKey === 'title'}
              onClick={() => copyText('title', title, 'Project Title')}
            />
            <CopyButton
              label="Copy Description"
              copied={copiedKey === 'desc'}
              onClick={() => copyText('desc', descriptionBlock, 'Project Description')}
            />
            <CopyButton
              label="Copy Tags"
              copied={copiedKey === 'tags'}
              onClick={() => copyText('tags', tagsText, 'Behance Tags')}
            />
            <button
              onClick={handleOpenExportFolder}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-[#002244] hover:bg-slate-100"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Open Export Folder
            </button>
            {project.export_download_url && (
              <a
                href={project.export_download_url}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-[#002244] hover:bg-slate-100"
              >
                <Download className="h-3.5 w-3.5" />
                ZIP Download
              </a>
            )}
            <button
              onClick={handleOpenChrome}
              disabled={launchingChrome}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#002244] px-3 py-1.5 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
            >
              <Chrome className="h-3.5 w-3.5" />
              Open Behance
            </button>
          </div>
        </div>
      )}

      {toast && (
        <div className="rounded-xl bg-[#002244] px-4 py-3 text-xs font-semibold text-[#97F827] shadow-md">
          {toast}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
          {error}
        </div>
      )}

      {/* Active Step Workspace Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
          <h2 className="text-lg font-extrabold text-[#002244]">{STEPS[step - 1].title}</h2>
          <span className="text-xs font-bold text-slate-400">Step {step} of 10</span>
        </div>

        {/* STEP 1: Select a Project */}
        {step === 1 && (
          <div className="space-y-6">
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
                Existing Behance Portfolio Projects ({projects.length})
              </h3>
              {projects.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No Behance projects created yet. Generate one below from a Facebook Collection!
                </p>
              ) : (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {projects.map((p) => {
                    const active = project?.id === p.id;
                    return (
                      <button
                        key={p.id}
                        onClick={() => selectProject(p.id)}
                        className={`flex items-center gap-4 rounded-2xl border p-3.5 text-left transition ${
                          active
                            ? 'border-[#002244] bg-[#002244] text-white shadow-md'
                            : 'border-slate-200 bg-white hover:border-[#1A2853]/40'
                        }`}
                      >
                        <div className="h-16 w-20 shrink-0 overflow-hidden rounded-xl bg-[#001730]">
                          {p.cover_url ? (
                            <img src={p.cover_url} alt={p.title} className="h-full w-full object-cover" />
                          ) : (
                            <div className="flex h-full items-center justify-center text-[10px] font-bold text-[#97F827]">
                              COVER
                            </div>
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2">
                            <span className="truncate text-sm font-bold">{p.title}</span>
                          </div>
                          <div className={`mt-1 text-xs ${active ? 'text-slate-300' : 'text-slate-500'}`}>
                            {p.category} • {p.image_count} poster(s)
                          </div>
                          <div className="mt-1.5">
                            <StatusBadge status={p.status} />
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            {collections.length > 0 && (
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5 space-y-3">
                <div className="text-xs font-bold uppercase tracking-wider text-[#1A2853] flex items-center gap-1.5">
                  <Sparkles className="h-4 w-4" />
                  Or Build a New Project from Any Facebook Collection
                </div>
                <div className="flex flex-col sm:flex-row gap-3">
                  <select
                    value={quickColId}
                    onChange={(e) => setQuickColId(e.target.value)}
                    className="flex-1 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm"
                  >
                    <option value="">Select a Facebook poster collection...</option>
                    {collections.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.image_count} posters — {c.category})
                      </option>
                    ))}
                  </select>
                  <button
                    onClick={handleQuickBuildCollection}
                    disabled={!quickColId || buildingFromCol}
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#97F827] px-5 py-2.5 text-xs font-extrabold text-[#002244] hover:bg-[#a9ff47] disabled:opacity-50"
                  >
                    <Sparkles className="h-4 w-4" />
                    {buildingFromCol ? 'AI Processing...' : 'Build & Continue'}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* STEP 2: Review Title, Description, Creative Fields & Tags */}
        {step === 2 && project && (
          <div className="space-y-4">
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-xs font-bold text-slate-700">Project Title</label>
                <CopyButton
                  label="Copy Title"
                  copied={copiedKey === 'title2'}
                  onClick={() => copyText('title2', title, 'Project Title')}
                />
              </div>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-bold text-[#002244]"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-xs font-bold text-slate-700">
                  Full Project Description (Ready to Paste on Behance)
                </label>
                <CopyButton
                  label="Copy Description"
                  copied={copiedKey === 'desc2'}
                  onClick={() => copyText('desc2', descriptionBlock, 'Project Description')}
                />
              </div>
              <textarea
                rows={10}
                value={descriptionBlock}
                onChange={(e) => setDescriptionBlock(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-700 leading-relaxed"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-[#002244]">Recommended Behance Creative Fields</span>
                  <CopyButton
                    label="Copy Fields"
                    copied={copiedKey === 'fields'}
                    onClick={() =>
                      copyText('fields', project.creative_fields.join(', '), 'Creative Fields')
                    }
                  />
                </div>
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {project.creative_fields.map((cf) => (
                    <span
                      key={cf}
                      className="rounded-lg bg-[#002244] px-2.5 py-1 text-xs font-bold text-[#97F827]"
                    >
                      {cf}
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-xs font-bold text-slate-700">Behance Tags (comma-separated)</label>
                  <CopyButton
                    label="Copy Tags"
                    copied={copiedKey === 'tags2'}
                    onClick={() => copyText('tags2', tagsText, 'Behance Tags')}
                  />
                </div>
                <input
                  type="text"
                  value={tagsText}
                  onChange={(e) => setTagsText(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs font-medium"
                />
              </div>
            </div>

            <div className="flex justify-end">
              <button
                onClick={handleSaveStep2}
                disabled={savingCopy}
                className="inline-flex items-center gap-2 rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827]"
              >
                <Save className="h-3.5 w-3.5" />
                {savingCopy ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </div>
        )}

        {/* STEP 3: Preview Cover */}
        {step === 3 && project && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="lg:col-span-8">
              <div className="overflow-hidden rounded-2xl border border-slate-200 bg-[#001730] aspect-[1616/1264] flex items-center justify-center">
                {project.cover_url ? (
                  <img
                    src={`/api/behance/projects/${project.id}/cover/image?size=retina&t=${coverTick}`}
                    alt={project.title}
                    className="h-full w-full object-contain"
                  />
                ) : (
                  <span className="text-xs text-slate-400">No cover generated yet.</span>
                )}
              </div>
            </div>
            <div className="lg:col-span-4 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Switch Cover Composition (Zero Distortion)
              </div>
              {[
                ['landscape_cover', 'Landscape Portfolio Cover'],
                ['campaign_preview', 'Campaign Multi-Poster Preview'],
                ['brand_identity', 'Brand Identity & Color Swatches'],
                ['multi_poster_composition', '2×2 Studio Poster Grid'],
              ].map(([id, label]) => (
                <button
                  key={id}
                  onClick={() => handleRegenerateCover(id)}
                  disabled={renderingCover}
                  className={`w-full rounded-xl border px-3.5 py-2.5 text-left text-xs font-bold transition ${
                    coverTemplate === id
                      ? 'border-[#002244] bg-[#002244] text-[#97F827]'
                      : 'border-slate-200 text-[#002244] hover:bg-slate-50'
                  }`}
                >
                  {label}
                </button>
              ))}
              <button
                onClick={() => onNavigate('cover_designer', project.id)}
                className="w-full inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50"
              >
                <Palette className="h-3.5 w-3.5" />
                Open Full Cover Designer
              </button>
            </div>
          </div>
        )}

        {/* STEP 4: Preview Presentation Images */}
        {step === 4 && project && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-slate-600 max-w-2xl">
                Choose between uploading <strong>1 Single Seamless Agency Case Study</strong> (Title,
                Overview, Palette, Posters, Mockups &amp; Conclusion stitched into one 1400px file!) or{' '}
                <strong>Individual 1400px Showcase Plates</strong>.
              </p>
              <div className="flex items-center gap-2">
                <div className="inline-flex rounded-xl border border-slate-200 p-1 text-xs font-bold">
                  <button
                    type="button"
                    onClick={() => setPreviewMode('seamless')}
                    className={`rounded-lg px-3 py-1.5 ${
                      previewMode === 'seamless'
                        ? 'bg-[#002244] text-[#97F827]'
                        : 'text-slate-600'
                    }`}
                  >
                    1-File Seamless Case Study
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewMode('plates')}
                    className={`rounded-lg px-3 py-1.5 ${
                      previewMode === 'plates'
                        ? 'bg-[#002244] text-[#97F827]'
                        : 'text-slate-600'
                    }`}
                  >
                    Individual Plates ({project.showcase_sections.length})
                  </button>
                </div>
                <a
                  href={`/api/behance/projects/${project.id}/case-study/image`}
                  download
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download 1-File Image
                </a>
              </div>
            </div>

            {previewMode === 'seamless' ? (
              <div className="overflow-hidden rounded-2xl border border-slate-200 bg-[#001730] p-4 max-h-[680px] overflow-y-auto">
                <img
                  src={`/api/behance/projects/${project.id}/case-study/image?t=${coverTick}`}
                  alt={`Seamless Case Study — ${project.title}`}
                  className="mx-auto w-full max-w-[900px] rounded-xl shadow-2xl"
                />
              </div>
            ) : (
              <div className="space-y-6">
                {project.showcase_sections.map((sec, idx) => (
                  <div
                    key={sec.section_id}
                    className="overflow-hidden rounded-2xl border border-slate-200 bg-slate-50"
                  >
                    <div className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#002244] text-[10px] font-bold text-[#97F827]">
                          {idx + 1}
                        </span>
                        <span className="text-sm font-bold text-[#002244]">{sec.heading}</span>
                      </div>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-600">
                        {sec.layout.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <div className="p-4 flex justify-center">
                      <img
                        src={`/api/behance/projects/${project.id}/plates/${sec.section_id}`}
                        alt={sec.heading}
                        className="max-h-[460px] w-auto rounded-xl object-contain shadow-md"
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* STEP 5: Export, Optimize & Organize Project Files */}
        {step === 5 && project && (
          <div className="space-y-5">
            <label className="flex items-start gap-3 rounded-xl border border-[#002244]/20 bg-[#002244]/5 p-4 cursor-pointer">
              <input
                type="checkbox"
                checked={approvalConfirmed}
                onChange={(e) => setApprovalConfirmed(e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-[#002244]"
              />
              <span className="text-xs font-semibold text-[#002244]">
                I approve the cover, presentation images, title, and description, and want to optimize
                and export all validated files ready for Behance upload.
              </span>
            </label>

            <div className="flex flex-wrap gap-3">
              <button
                onClick={handlePrepareBundle}
                disabled={preparingBundle}
                className="inline-flex items-center gap-2 rounded-xl bg-[#97F827] px-6 py-3 text-sm font-extrabold text-[#002244] shadow-sm hover:bg-[#a9ff47] disabled:opacity-60"
              >
                {preparingBundle ? (
                  <RefreshCw className="h-4 w-4 animate-spin" />
                ) : (
                  <PackageCheck className="h-4 w-4" />
                )}
                {preparingBundle
                  ? 'Optimizing sRGB Images & Validating ZIP...'
                  : 'Export & Organize Project Files'}
              </button>

              {(bundleReport || project.export_download_url) && (
                <>
                  <button
                    onClick={handleOpenExportFolder}
                    className="inline-flex items-center gap-2 rounded-xl bg-[#002244] px-5 py-3 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
                  >
                    <FolderOpen className="h-4 w-4" />
                    Open Export Folder (Explorer)
                  </button>
                  <a
                    href={bundleReport?.export_download_url || project.export_download_url || '#'}
                    className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-3 text-xs font-bold text-[#002244] hover:bg-slate-50"
                  >
                    <Download className="h-4 w-4" />
                    Download ZIP Package
                  </a>
                </>
              )}
            </div>

            {bundleReport && (
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-5 space-y-3">
                <div className="flex items-center gap-2 text-sm font-bold text-emerald-900">
                  <ShieldCheck className="h-5 w-5 text-emerald-700" />
                  All Exported Images & ZIP Integrity Validated
                </div>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
                  <MiniMetric label="Validated Images" value={bundleReport.validated_images_count} />
                  <MiniMetric label="1400px Plates" value={bundleReport.plates_count} />
                  <MiniMetric label="Optimized Posters" value={formatBytes(bundleReport.optimized_total_bytes)} />
                  <MiniMetric label="ZIP Archive Size" value={formatBytes(bundleReport.zip_size_bytes)} />
                </div>
                <div className="rounded-xl bg-white p-3 font-mono text-[11px] text-slate-700 break-all border border-emerald-200/70">
                  <div>Ready Drag-and-Drop Folder: {bundleReport.ready_folder_path}</div>
                  <div>ZIP Package: {bundleReport.zip_filename} (CRC Validated: OK)</div>
                </div>
              </div>
            )}
            {explorerNotice && (
              <div className="text-xs font-medium text-slate-600">{explorerNotice}</div>
            )}
          </div>
        )}

        {/* STEP 6: Open Behance in Existing Chrome Profile */}
        {step === 6 && project && (
          <div className="space-y-5">
            {/* Local Chrome Companion Extension Setup Box */}
            <div className="rounded-2xl border border-[#002244]/20 bg-[#002244] p-5 text-white space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-sm font-extrabold text-[#97F827]">
                  <Sparkles className="h-4 w-4" />
                  1-Click Auto-Fill Inside Behance (JSOMTECH Chrome Extension)
                </div>
                <button
                  type="button"
                  onClick={handleOpenExtensionFolder}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#97F827] px-3 py-1.5 text-xs font-extrabold text-[#002244] hover:bg-[#a9ff47]"
                >
                  <FolderOpen className="h-3.5 w-3.5" />
                  Open chrome-extension Folder
                </button>
              </div>
              <p className="text-xs text-slate-200 leading-relaxed">
                Install the local companion extension <strong>once (15 seconds)</strong> so a floating{' '}
                <strong>JSOMTECH Draft Helper</strong> dock appears right inside Behance to auto-fill
                your 1-File Seamless Case Study, Retina Cover, Title &amp; Tags with 1 click:
              </p>
              <ol className="list-decimal pl-5 text-xs text-slate-200 space-y-1">
                <li>
                  Open <code className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[#97F827]">chrome://extensions</code> in your normal Chrome browser and turn ON <strong>Developer mode</strong> (top right).
                </li>
                <li>
                  Click <strong>Load unpacked</strong> and select:{' '}
                  <code className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-white break-all">
                    {chromeInfo?.extension_folder_path || 'jsomtech-media-archive\\chrome-extension'}
                  </code>
                </li>
                <li>
                  Now click <strong>Open Behance in Chrome</strong> below — the dock automatically selects <strong>{project.project_uid}</strong>! Click Button 1 (Auto-Fill Canvas) → Continue → Button 2 (Auto-Fill Cover, Title &amp; Tags) → click Publish!
                </li>
              </ol>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5 space-y-3">
              <div className="flex items-center gap-2.5 text-sm font-bold text-[#002244]">
                <Chrome className="h-5 w-5 text-[#1A2853]" />
                Default Windows Google Chrome Profile Integration
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">
                Clicking the button below opens{' '}
                <code className="font-mono font-bold text-[#002244]">
                  https://www.behance.net/portfolio/editor#jsomtech_project={project.id}
                </code>{' '}
                in a new tab of your <strong>existing logged-in Google Chrome profile</strong> — no
                empty guest window, no password prompts, no cookie extraction, and no CAPTCHA bypass.
              </p>
              {chromeInfo?.chrome_path && (
                <div className="rounded-lg bg-white px-3 py-2 font-mono text-[11px] text-slate-600 border border-slate-200">
                  Detected Chrome: {chromeInfo.chrome_path}
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-3">
              <button
                onClick={handleOpenChrome}
                disabled={launchingChrome}
                className="inline-flex items-center gap-2.5 rounded-xl bg-[#002244] px-6 py-3.5 text-sm font-extrabold text-[#97F827] shadow-md hover:bg-[#1A2853]"
              >
                <Chrome className="h-5 w-5" />
                {launchingChrome ? 'Opening Chrome...' : 'Open Behance in Chrome'}
                <ExternalLink className="h-4 w-4" />
              </button>
              <button
                onClick={handleOpenExportFolder}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-3.5 text-xs font-bold text-[#002244] hover:bg-slate-50"
              >
                <FolderOpen className="h-4 w-4" />
                Open Export Folder Side-by-Side
              </button>
            </div>

            {chromeLaunchResult && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900 space-y-1.5">
                <div className="font-bold">{chromeLaunchResult.message}</div>
                <div className="text-emerald-800">
                  Launch method: <code className="font-mono">{chromeLaunchResult.method}</code> •
                  Project status updated to <strong>Upload in progress</strong>.
                </div>
              </div>
            )}

            {chromeInfo && !chromeInfo.chrome_detected && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950 space-y-1">
                <div className="font-bold">Manual Chrome Instructions</div>
                <ul className="list-disc pl-4 space-y-1">
                  {chromeInfo.manual_instructions.map((m) => (
                    <li key={m}>{m}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {/* STEP 7: Interactive Upload Checklist */}
        {step === 7 && project && (
          <div className="space-y-4">
            <div className="flex items-center justify-between text-xs text-slate-600">
              <span>Check off each manual upload step inside Google Chrome:</span>
              <span className="font-bold text-[#002244]">
                {checkedItems.length} / {UPLOAD_CHECKLIST_ITEMS.length} completed
              </span>
            </div>
            <div className="space-y-2.5">
              {UPLOAD_CHECKLIST_ITEMS.map((item) => {
                const done = checkedItems.includes(item.id);
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => toggleChecklist(item.id)}
                    className={`flex w-full items-start gap-3 rounded-xl border p-3.5 text-left text-xs transition ${
                      done
                        ? 'border-emerald-200 bg-emerald-50 text-emerald-950'
                        : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    {done ? (
                      <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                    ) : (
                      <Square className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                    )}
                    <span className={done ? 'line-through opacity-80' : 'font-medium'}>
                      {item.label}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* STEP 8: Manual Upload Reference & Asset Order */}
        {step === 8 && project && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="lg:col-span-6 space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                <Layers className="h-4 w-4 text-[#1A2853]" />
                Exact Upload Asset Sequence
              </h3>
              <div className="space-y-2">
                <div className="rounded-xl border border-[#002244]/20 bg-[#002244]/5 p-3 text-xs">
                  <div className="font-bold text-[#002244]">Cover Image (Project Settings)</div>
                  <div className="font-mono text-[11px] text-slate-600 mt-0.5">
                    00_COVER/*_cover_1616x1264.jpg (2× Retina Behance Cover)
                  </div>
                </div>
                {project.showcase_sections.map((sec, idx) => (
                  <div key={sec.section_id} className="rounded-xl border border-slate-200 p-3 text-xs">
                    <div className="font-bold text-[#002244]">
                      Board {idx + 1}: {sec.heading}
                    </div>
                    <div className="font-mono text-[11px] text-slate-500 mt-0.5">
                      01_PRESENTATION_PLATES/{String(idx + 1).padStart(2, '0')}_*_{sec.section_id}_1400w.jpg
                    </div>
                  </div>
                ))}
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="font-bold text-[#002244] flex items-center gap-1.5">
                    <ImageIcon className="h-3.5 w-3.5" />
                    Individual Optimized Posters ({project.images.length})
                  </div>
                  <div className="font-mono text-[11px] text-slate-500 mt-0.5">
                    02_OPTIMIZED_POSTERS/01_... through {String(project.images.length).padStart(2, '0')}_...
                  </div>
                </div>
              </div>
            </div>

            <div className="lg:col-span-6 space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                One-Click Copy Dock for Behance Editor
              </h3>
              <div className="rounded-xl border border-slate-200 p-4 space-y-3 bg-slate-50/70">
                <CopyRow
                  label="Project Title"
                  preview={title}
                  copied={copiedKey === 'dock-title'}
                  onCopy={() => copyText('dock-title', title, 'Project Title')}
                />
                <CopyRow
                  label="Creative Fields"
                  preview={project.creative_fields.join(', ')}
                  copied={copiedKey === 'dock-fields'}
                  onCopy={() =>
                    copyText('dock-fields', project.creative_fields.join(', '), 'Creative Fields')
                  }
                />
                <CopyRow
                  label="Behance Tags"
                  preview={tagsText}
                  copied={copiedKey === 'dock-tags'}
                  onCopy={() => copyText('dock-tags', tagsText, 'Behance Tags')}
                />
                <CopyRow
                  label="Full Description"
                  preview={descriptionBlock.slice(0, 140) + '...'}
                  copied={copiedKey === 'dock-desc'}
                  onCopy={() => copyText('dock-desc', descriptionBlock, 'Full Description')}
                />
              </div>
            </div>
          </div>
        )}

        {/* STEP 9: Confirm Publishing Complete */}
        {step === 9 && project && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600 leading-relaxed">
              JSOMTECH MEDIA ARCHIVE never automates final publishing or marks projects published
              without your explicit confirmation. Once you have clicked <strong>Publish</strong> in
              your Chrome Behance tab, confirm below to proceed to Step 10.
            </p>
            <label className="flex items-start gap-3 rounded-2xl border-2 border-[#002244]/20 bg-[#002244]/5 p-5 cursor-pointer">
              <input
                type="checkbox"
                checked={publishConfirmed}
                onChange={(e) => setPublishConfirmed(e.target.checked)}
                className="mt-0.5 h-5 w-5 accent-[#002244]"
              />
              <span className="text-sm font-bold text-[#002244]">
                I confirm that I have manually uploaded the assets and published "{title}" on my
                Behance account in Google Chrome.
              </span>
            </label>
          </div>
        )}

        {/* STEP 10: Save Published Behance URL */}
        {step === 10 && project && (
          <form onSubmit={handleMarkPublished} className="space-y-5">
            {project.status === 'published' && project.behance_project_url ? (
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-6 space-y-3">
                <div className="flex items-center gap-2 text-base font-extrabold text-emerald-900">
                  <Award className="h-5 w-5 text-emerald-700" />
                  Published on Behance!
                </div>
                <p className="text-xs text-emerald-800">
                  Your live Behance project URL is permanently saved in the JSOMTECH portfolio ledger.
                </p>
                <div className="flex flex-wrap gap-3 pt-1">
                  <a
                    href={project.behance_project_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-4 py-2.5 text-xs font-bold text-[#97F827]"
                  >
                    Open Live Behance Project
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                  <button
                    type="button"
                    onClick={() => onNavigate('published_projects')}
                    className="rounded-xl border border-emerald-300 bg-white px-4 py-2.5 text-xs font-bold text-emerald-900"
                  >
                    View Published Projects Ledger
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1.5">
                    Published Behance Project URL
                  </label>
                  <input
                    required
                    type="url"
                    value={publishedUrl}
                    onChange={(e) => setPublishedUrl(e.target.value)}
                    placeholder="https://www.behance.net/gallery/123456789/JSOMTECH-Campaign"
                    className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm"
                  />
                </div>
                <button
                  type="submit"
                  disabled={!publishConfirmed || !publishedUrl.trim() || savingPublished}
                  className="inline-flex items-center gap-2 rounded-xl bg-[#97F827] px-6 py-3 text-sm font-extrabold text-[#002244] shadow-sm hover:bg-[#a9ff47] disabled:opacity-40"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {savingPublished ? 'Saving...' : 'Mark as Published'}
                </button>
                {!publishConfirmed && (
                  <p className="text-xs text-amber-700">
                    Return to Step 9 to check the publish confirmation box first.
                  </p>
                )}
              </>
            )}
          </form>
        )}

        {/* Step Navigation Footer */}
        <div className="flex items-center justify-between border-t border-slate-100 pt-4">
          <button
            onClick={() => setStep((s) => Math.max(1, s - 1))}
            disabled={step <= 1}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50 disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" />
            Previous Step
          </button>

          {step < 10 && (
            <button
              onClick={() => setStep((s) => Math.min(10, s + 1))}
              disabled={!project || (step === 9 && !publishConfirmed)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-5 py-2 text-xs font-bold text-[#97F827] hover:bg-[#1A2853] disabled:opacity-40"
            >
              Next: Step {step + 1}
              <ChevronRight className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

const CopyButton: React.FC<{ label: string; copied: boolean; onClick: () => void }> = ({
  label,
  copied,
  onClick,
}) => (
  <button
    type="button"
    onClick={onClick}
    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-bold transition ${
      copied
        ? 'border-emerald-300 bg-emerald-50 text-emerald-700'
        : 'border-slate-200 bg-white text-[#002244] hover:bg-slate-50'
    }`}
  >
    {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
    {copied ? 'Copied!' : label}
  </button>
);

const CopyRow: React.FC<{
  label: string;
  preview: string;
  copied: boolean;
  onCopy: () => void;
}> = ({ label, preview, copied, onCopy }) => (
  <div className="flex items-center justify-between gap-3 rounded-xl bg-white p-3 border border-slate-200">
    <div className="min-w-0">
      <div className="text-[11px] font-bold text-[#1A2853]">{label}</div>
      <div className="truncate text-xs text-slate-600">{preview}</div>
    </div>
    <CopyButton label="Copy" copied={copied} onClick={onCopy} />
  </div>
);

const MiniMetric: React.FC<{ label: string; value: string | number }> = ({ label, value }) => (
  <div className="rounded-xl bg-white p-3 border border-emerald-200/70">
    <div className="text-[10px] font-bold uppercase text-emerald-700">{label}</div>
    <div className="mt-0.5 text-sm font-extrabold text-[#002244] tabular-nums">{value}</div>
  </div>
);
