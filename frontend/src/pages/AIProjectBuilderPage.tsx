import React, { useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Eye,
  FileEdit,
  Layers,
  Palette,
  Save,
  Send,
  Sparkles,
} from 'lucide-react';
import { api } from '../lib/api';
import type {
  BehanceProjectDetail,
  BehanceProjectSummary,
  BehanceShowcaseSection,
  CollectionSummary,
  DownloadedImageItem,
  NavSection,
} from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

const SMART_CATEGORIES = [
  'Brand Identity',
  'Social Media Campaigns',
  'Advertising Posters',
  'Event Graphics',
  'Promotional Designs',
  'Digital Products',
  'UI/UX Designs',
  'Other Creative Work',
];

const LAYOUT_OPTIONS: Array<{ value: BehanceShowcaseSection['layout']; label: string }> = [
  { value: 'full_width', label: 'Full-Width Showcase' },
  { value: 'two_up_grid', label: 'Two-Up Editorial Grid' },
  { value: 'three_up_grid', label: 'Three-Up Studio Grid' },
  { value: 'device_mockup', label: 'Mobile / Social Device Mockup' },
  { value: 'billboard_mockup', label: 'Billboard / Display Mockup' },
  { value: 'before_after', label: 'Before & After Comparison' },
  { value: 'palette_plate', label: 'Color Palette Plate' },
];

interface AIProjectBuilderPageProps {
  initialProjectId?: number | null;
  onNavigate: (section: NavSection, projectId?: number) => void;
}

export const AIProjectBuilderPage: React.FC<AIProjectBuilderPageProps> = ({
  initialProjectId,
  onNavigate,
}) => {
  const [projects, setProjects] = useState<BehanceProjectSummary[]>([]);
  const [collections, setCollections] = useState<CollectionSummary[]>([]);
  const [archivedImages, setArchivedImages] = useState<DownloadedImageItem[]>([]);

  // New AI Build inputs
  const [sourceMode, setSourceMode] = useState<'posters' | 'collection'>('posters');
  const [sourceCollectionId, setSourceCollectionId] = useState<string>('');
  const [pickedImageIds, setPickedImageIds] = useState<number[]>([]);
  const [customTitle, setCustomTitle] = useState('');
  const [customCategory, setCustomCategory] = useState('');
  const [coverTemplate, setCoverTemplate] = useState('landscape_cover');

  // Active loaded project
  const [activeProject, setActiveProject] = useState<BehanceProjectDetail | null>(null);
  const [viewTab, setViewTab] = useState<'editor' | 'preview'>('editor');

  // Editable project state
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('Social Media Campaigns');
  const [campaignName, setCampaignName] = useState('');
  const [brandOrClient, setBrandOrClient] = useState('JSOMTECH');
  const [visualTheme, setVisualTheme] = useState('');
  const [introduction, setIntroduction] = useState('');
  const [overview, setOverview] = useState('');
  const [creativeObjectives, setCreativeObjectives] = useState('');
  const [designConcept, setDesignConcept] = useState('');
  const [visualDirection, setVisualDirection] = useState('');
  const [finalPresentation, setFinalPresentation] = useState('');
  const [conclusion, setConclusion] = useState('');
  const [tagsText, setTagsText] = useState('');
  const [sections, setSections] = useState<BehanceShowcaseSection[]>([]);

  const [building, setBuilding] = useState(false);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  const hydrateEditor = (proj: BehanceProjectDetail) => {
    setActiveProject(proj);
    setTitle(proj.title);
    setCategory(proj.category);
    setCampaignName(proj.campaign_name || '');
    setBrandOrClient(proj.brand_or_client || 'JSOMTECH');
    setVisualTheme(proj.visual_theme || '');
    setIntroduction(proj.introduction || '');
    setOverview(proj.overview || '');
    setCreativeObjectives(proj.creative_objectives || '');
    setDesignConcept(proj.design_concept || '');
    setVisualDirection(proj.visual_direction || '');
    setFinalPresentation(proj.final_presentation || '');
    setConclusion(proj.conclusion || '');
    setTagsText(proj.tags.join(', '));
    setSections(proj.showcase_sections || []);
  };

  const loadBootstrap = async (openProjectId?: number | null) => {
    const [projs, cols, gal] = await Promise.all([
      api.listBehanceProjects(),
      api.listCollections(),
      api.listGallery({ page: 1, page_size: 100 }),
    ]);
    setProjects(projs);
    setCollections(cols);
    setArchivedImages(gal.items);
    if (gal.items.length > 0 && pickedImageIds.length === 0) {
      setPickedImageIds(gal.items.slice(0, Math.min(5, gal.items.length)).map((i) => i.id));
    }

    const target = openProjectId ?? projs[0]?.id;
    if (target) {
      const detail = await api.getBehanceProject(target);
      hydrateEditor(detail);
    }
  };

  useEffect(() => {
    loadBootstrap(initialProjectId).catch(() => {});
  }, [initialProjectId]);

  const handleAIBuild = async (e: React.FormEvent) => {
    e.preventDefault();
    setBuilding(true);
    setError(null);
    try {
      const payload: Record<string, unknown> = {
        cover_template: coverTemplate,
      };
      if (sourceMode === 'collection' && sourceCollectionId) {
        payload.collection_id = Number(sourceCollectionId);
      } else {
        payload.image_ids = pickedImageIds;
      }
      if (customTitle.trim()) payload.custom_title = customTitle.trim();
      if (customCategory) payload.custom_category = customCategory;

      const built = await api.aiBuildBehanceProject(payload);
      hydrateEditor(built);
      setCustomTitle('');
      const refreshed = await api.listBehanceProjects();
      setProjects(refreshed);
      setViewTab('preview');
      notify(`Built Behance project "${built.title}" with extracted color palette & Retina cover.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'AI Project Builder failed.');
    } finally {
      setBuilding(false);
    }
  };

  const handleSaveChanges = async () => {
    if (!activeProject) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await api.updateBehanceProject(activeProject.id, {
        title,
        category,
        campaign_name: campaignName,
        brand_or_client: brandOrClient,
        visual_theme: visualTheme,
        introduction,
        overview,
        creative_objectives: creativeObjectives,
        design_concept: designConcept,
        visual_direction: visualDirection,
        final_presentation: finalPresentation,
        conclusion,
        tags: tagsText
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
        showcase_sections: sections,
      });
      hydrateEditor(updated);
      const refreshed = await api.listBehanceProjects();
      setProjects(refreshed);
      notify('Saved manual edits to Behance project.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save changes.');
    } finally {
      setSaving(false);
    }
  };

  const movePoster = async (index: number, delta: number) => {
    if (!activeProject) return;
    const next = index + delta;
    if (next < 0 || next >= activeProject.images.length) return;
    const ordered = activeProject.images.map((i) => i.image.id);
    const [m] = ordered.splice(index, 1);
    ordered.splice(next, 0, m);
    const updated = await api.updateBehanceProject(activeProject.id, {
      ordered_image_ids: ordered,
    });
    hydrateEditor(updated);
  };

  const handleSendToReview = async () => {
    if (!activeProject) return;
    await handleSaveChanges();
    const updated = await api.transitionBehanceProjectStatus(activeProject.id, {
      target_status: 'ready_for_review',
    });
    hydrateEditor(updated);
    notify('Project moved to Ready for Review in Publishing Queue.');
  };

  const imageById = (id: number) =>
    activeProject?.images.find((x) => x.image.id === id)?.image || null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#002244] px-3 py-0.5 text-[11px] font-bold text-[#97F827]">
            <Sparkles className="h-3 w-3" />
            AI-POWERED PROJECT BUILDER
          </span>
          <h1 className="mt-1.5 text-2xl font-extrabold text-[#002244]">
            Behance Case-Study Generator & Layout Studio
          </h1>
          <p className="text-sm text-slate-600">
            Analyzes real poster colors, dimensions, and Facebook captions — zero invented claims or fake results.
          </p>
        </div>

        {projects.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              value={activeProject?.id || ''}
              onChange={(e) => {
                if (e.target.value) {
                  api.getBehanceProject(Number(e.target.value)).then(hydrateEditor);
                }
              }}
              className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-[#002244] max-w-xs"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  [{p.status}] {p.title}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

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

      {/* Generator Control Bar */}
      <form
        onSubmit={handleAIBuild}
        className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-bold text-[#002244] flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-[#1A2853]" />
            Build New Behance Project from Archived Posters
          </h2>
          <div className="inline-flex rounded-xl border border-slate-200 p-1 text-xs font-semibold">
            <button
              type="button"
              onClick={() => setSourceMode('posters')}
              className={`rounded-lg px-3 py-1 ${
                sourceMode === 'posters' ? 'bg-[#002244] text-white' : 'text-slate-600'
              }`}
            >
              Select Posters ({pickedImageIds.length})
            </button>
            <button
              type="button"
              onClick={() => setSourceMode('collection')}
              className={`rounded-lg px-3 py-1 ${
                sourceMode === 'collection' ? 'bg-[#002244] text-white' : 'text-slate-600'
              }`}
            >
              From Collection
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          {sourceMode === 'collection' ? (
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Source Collection
              </label>
              <select
                value={sourceCollectionId}
                onChange={(e) => setSourceCollectionId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              >
                <option value="">Choose a collection...</option>
                {collections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.image_count} posters)
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Initial Cover Template
              </label>
              <select
                value={coverTemplate}
                onChange={(e) => setCoverTemplate(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              >
                <option value="landscape_cover">Landscape Portfolio Cover</option>
                <option value="campaign_preview">Campaign Preview (3-Poster)</option>
                <option value="brand_identity">Brand Identity Spec Cover</option>
                <option value="multi_poster_composition">Multi-Poster Composition</option>
              </select>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Optional Custom Title
            </label>
            <input
              type="text"
              value={customTitle}
              onChange={(e) => setCustomTitle(e.target.value)}
              placeholder="Auto-detected if blank"
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Category Override
            </label>
            <select
              value={customCategory}
              onChange={(e) => setCustomCategory(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
            >
              <option value="">Auto-detect Category</option>
              {SMART_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={
                building ||
                (sourceMode === 'posters' && pickedImageIds.length === 0) ||
                (sourceMode === 'collection' && !sourceCollectionId)
              }
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#97F827] px-4 py-2.5 text-xs font-extrabold text-[#002244] shadow-sm hover:bg-[#a9ff47] disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" />
              {building ? 'Analyzing Posters...' : 'Analyze & Build Project'}
            </button>
          </div>
        </div>

        {/* Visual Poster Picker */}
        {sourceMode === 'posters' && (
          <div className="pt-2 border-t border-slate-100">
            {archivedImages.length === 0 ? (
              <p className="text-xs text-slate-500">
                No archived Facebook posters available yet. Run the Bulk Downloader first.
              </p>
            ) : (
              <div className="flex gap-2.5 overflow-x-auto pb-2">
                {archivedImages.map((img) => {
                  const chosen = pickedImageIds.includes(img.id);
                  return (
                    <button
                      key={img.id}
                      type="button"
                      onClick={() =>
                        setPickedImageIds((prev) =>
                          prev.includes(img.id) ? prev.filter((x) => x !== img.id) : [...prev, img.id]
                        )
                      }
                      className={`relative h-20 w-20 shrink-0 overflow-hidden rounded-xl border-2 transition ${
                        chosen ? 'border-[#97F827] ring-2 ring-[#002244]' : 'border-slate-200 opacity-75 hover:opacity-100'
                      }`}
                      title={img.filename}
                    >
                      <img src={img.image_url} alt={img.filename} className="h-full w-full object-cover" />
                      {chosen && (
                        <span className="absolute right-1 top-1 flex h-5 w-5 items-center justify-center rounded-full bg-[#97F827] text-[10px] font-extrabold text-[#002244]">
                          {pickedImageIds.indexOf(img.id) + 1}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </form>

      {/* Active Project Studio (Edit vs Live Agency Preview) */}
      {activeProject && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#002244] px-5 py-4 text-white shadow-elevated">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-mono text-xs font-bold text-[#97F827]">{activeProject.project_uid}</span>
              <span className="text-sm font-bold">{activeProject.title}</span>
              <StatusBadge status={activeProject.status} />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex rounded-xl bg-[#1A2853] p-1 text-xs font-bold">
                <button
                  onClick={() => setViewTab('editor')}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 ${
                    viewTab === 'editor' ? 'bg-[#97F827] text-[#002244]' : 'text-slate-200'
                  }`}
                >
                  <FileEdit className="h-3.5 w-3.5" />
                  Edit Copy & Layout
                </button>
                <button
                  onClick={() => setViewTab('preview')}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 ${
                    viewTab === 'preview' ? 'bg-[#97F827] text-[#002244]' : 'text-slate-200'
                  }`}
                >
                  <Eye className="h-3.5 w-3.5" />
                  Agency Presentation Preview
                </button>
              </div>
              <button
                onClick={() => onNavigate('cover_designer', activeProject.id)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-white/10 px-3.5 py-2 text-xs font-bold text-white hover:bg-white/20"
              >
                <Palette className="h-3.5 w-3.5 text-[#97F827]" />
                Cover Designer
              </button>
              <button
                onClick={handleSendToReview}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#97F827] px-3.5 py-2 text-xs font-extrabold text-[#002244] hover:bg-[#a9ff47]"
              >
                <Send className="h-3.5 w-3.5" />
                Ready for Review
              </button>
            </div>
          </div>

          {viewTab === 'editor' ? (
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
              {/* Left: 10-Section Copy & AI Detected Metadata Editor */}
              <div className="xl:col-span-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-5">
                {/* Extracted Metadata & Real Palette */}
                <div className="rounded-xl bg-slate-50 p-4 border border-slate-100 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-bold uppercase tracking-wider text-[#1A2853]">
                      Verified Visual & Campaign Analysis
                    </span>
                    <span className="text-xs text-slate-500">
                      {activeProject.poster_dimensions_summary}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {activeProject.color_palette.map((hx) => (
                      <div
                        key={hx}
                        className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-mono font-bold text-[#002244]"
                      >
                        <span
                          className="h-4 w-4 rounded-md border border-slate-300"
                          style={{ backgroundColor: hx }}
                        />
                        {hx}
                      </div>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div className="sm:col-span-2">
                    <label className="block text-xs font-bold text-slate-700 mb-1">Project Title</label>
                    <input
                      type="text"
                      value={title}
                      onChange={(e) => setTitle(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm font-bold text-[#002244]"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Campaign Name</label>
                    <input
                      type="text"
                      value={campaignName}
                      onChange={(e) => setCampaignName(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Brand or Client</label>
                    <input
                      type="text"
                      value={brandOrClient}
                      onChange={(e) => setBrandOrClient(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Design Category</label>
                    <select
                      value={category}
                      onChange={(e) => setCategory(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    >
                      {SMART_CATEGORIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Visual Theme</label>
                    <input
                      type="text"
                      value={visualTheme}
                      onChange={(e) => setVisualTheme(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                    />
                  </div>
                </div>

                {/* All Professional Behance Presentation Sections */}
                <div className="space-y-4 border-t border-slate-100 pt-4">
                  <TextAreaField label="1. Project Introduction" value={introduction} onChange={setIntroduction} />
                  <TextAreaField label="2. Project Overview" value={overview} onChange={setOverview} />
                  <TextAreaField label="3. Creative Objectives" value={creativeObjectives} onChange={setCreativeObjectives} rows={3} />
                  <TextAreaField label="4. Design Concept" value={designConcept} onChange={setDesignConcept} />
                  <TextAreaField label="5. Visual Direction" value={visualDirection} onChange={setVisualDirection} rows={3} />
                  <TextAreaField label="6. Final Presentation Intro" value={finalPresentation} onChange={setFinalPresentation} />
                  <TextAreaField label="7. Professional Conclusion" value={conclusion} onChange={setConclusion} />

                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">
                      Creative Tags (comma-separated)
                    </label>
                    <input
                      type="text"
                      value={tagsText}
                      onChange={(e) => setTagsText(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-medium"
                    />
                  </div>
                </div>

                <div className="flex justify-end pt-2 border-t border-slate-100">
                  <button
                    onClick={handleSaveChanges}
                    disabled={saving}
                    className="inline-flex items-center gap-2 rounded-xl bg-[#002244] px-5 py-2.5 text-xs font-bold text-[#97F827] hover:bg-[#1A2853]"
                  >
                    <Save className="h-4 w-4" />
                    {saving ? 'Saving...' : 'Save All Manual Edits'}
                  </button>
                </div>
              </div>

              {/* Right: Showcase Sections & Poster Order */}
              <div className="xl:col-span-4 space-y-5">
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card space-y-3">
                  <h3 className="text-sm font-bold text-[#002244] flex items-center gap-2">
                    <Layers className="h-4 w-4 text-[#1A2853]" />
                    Showcase Layout Sections ({sections.length})
                  </h3>
                  {sections.map((sec, idx) => (
                    <div key={sec.section_id} className="rounded-xl border border-slate-200 p-3 space-y-2 bg-slate-50/70">
                      <input
                        type="text"
                        value={sec.heading}
                        onChange={(e) => {
                          const next = [...sections];
                          next[idx] = { ...sec, heading: e.target.value };
                          setSections(next);
                        }}
                        className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-bold text-[#002244]"
                      />
                      <select
                        value={sec.layout}
                        onChange={(e) => {
                          const next = [...sections];
                          next[idx] = {
                            ...sec,
                            layout: e.target.value as BehanceShowcaseSection['layout'],
                          };
                          setSections(next);
                        }}
                        className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
                      >
                        {LAYOUT_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                      <textarea
                        rows={2}
                        value={sec.narrative}
                        onChange={(e) => {
                          const next = [...sections];
                          next[idx] = { ...sec, narrative: e.target.value };
                          setSections(next);
                        }}
                        className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-600"
                      />
                    </div>
                  ))}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card space-y-3">
                  <h3 className="text-sm font-bold text-[#002244]">
                    Poster Presentation Order ({activeProject.images.length})
                  </h3>
                  {activeProject.images.map((item, idx) => (
                    <div key={item.id} className="flex items-center gap-3 rounded-xl border border-slate-200 p-2">
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-[#002244] text-[10px] font-bold text-[#97F827]">
                        {idx + 1}
                      </span>
                      <img
                        src={item.image.image_url}
                        alt={item.image.filename}
                        className="h-12 w-12 shrink-0 rounded-lg object-cover"
                      />
                      <div className="min-w-0 flex-1">
                        <div className="truncate font-mono text-[11px] font-bold text-[#002244]">
                          {item.image.filename}
                        </div>
                        <div className="text-[10px] text-slate-500">
                          {item.image.width}×{item.image.height}
                        </div>
                      </div>
                      <div className="flex flex-col gap-1">
                        <button
                          onClick={() => movePoster(idx, -1)}
                          disabled={idx === 0}
                          className="rounded border border-slate-200 p-1 hover:bg-slate-50 disabled:opacity-30"
                        >
                          <ArrowUp className="h-3 w-3" />
                        </button>
                        <button
                          onClick={() => movePoster(idx, 1)}
                          disabled={idx === activeProject.images.length - 1}
                          className="rounded border border-slate-200 p-1 hover:bg-slate-50 disabled:opacity-30"
                        >
                          <ArrowDown className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            /* Agency-Grade Behance Presentation Layout Preview */
            <div className="mx-auto max-w-[1160px] overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl">
              {/* Hero Cover Banner */}
              <div className="bg-[#002244] text-white">
                {activeProject.cover_url && (
                  <img
                    src={activeProject.cover_url}
                    alt={activeProject.title}
                    className="w-full object-cover max-h-[580px]"
                  />
                )}
                <div className="p-8 sm:p-12 space-y-4">
                  <div className="flex flex-wrap items-center gap-3 text-xs font-bold uppercase tracking-widest text-[#97F827]">
                    <span>{brandOrClient}</span>
                    <span>•</span>
                    <span>{category}</span>
                    <span>•</span>
                    <span>{visualTheme}</span>
                  </div>
                  <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight">{title}</h2>
                  <p className="max-w-3xl text-base text-slate-200 leading-relaxed">{introduction}</p>
                </div>
              </div>

              {/* Narrative Editorial Grid */}
              <div className="grid grid-cols-1 gap-8 p-8 sm:p-12 md:grid-cols-2 border-b border-slate-100">
                <div>
                  <h3 className="text-xs font-extrabold uppercase tracking-widest text-[#1A2853]">
                    Project Overview
                  </h3>
                  <p className="mt-2.5 text-sm leading-relaxed text-slate-700 whitespace-pre-line">
                    {overview}
                  </p>
                </div>
                <div>
                  <h3 className="text-xs font-extrabold uppercase tracking-widest text-[#1A2853]">
                    Creative Objectives
                  </h3>
                  <p className="mt-2.5 text-sm leading-relaxed text-slate-700 whitespace-pre-line">
                    {creativeObjectives}
                  </p>
                </div>
                <div>
                  <h3 className="text-xs font-extrabold uppercase tracking-widest text-[#1A2853]">
                    Design Concept
                  </h3>
                  <p className="mt-2.5 text-sm leading-relaxed text-slate-700 whitespace-pre-line">
                    {designConcept}
                  </p>
                </div>
                <div>
                  <h3 className="text-xs font-extrabold uppercase tracking-widest text-[#1A2853]">
                    Visual Direction
                  </h3>
                  <p className="mt-2.5 text-sm leading-relaxed text-slate-700 whitespace-pre-line">
                    {visualDirection}
                  </p>
                </div>
              </div>

              {/* Dynamic Agency Showcase Plates */}
              <div className="space-y-12 p-8 sm:p-12 bg-[#F8FAFC]">
                {sections.map((sec) => {
                  const secImgs = sec.image_ids
                    .map(imageById)
                    .filter((x): x is DownloadedImageItem => Boolean(x));
                  const useRenderedPlate = [
                    'palette_plate',
                    'device_mockup',
                    'billboard_mockup',
                    'before_after',
                  ].includes(sec.layout);

                  return (
                    <section key={sec.section_id} className="space-y-4">
                      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-slate-200 pb-2.5">
                        <h3 className="text-lg font-extrabold text-[#002244]">{sec.heading}</h3>
                        <span className="rounded-md bg-[#002244]/5 px-2.5 py-0.5 text-[11px] font-bold uppercase text-[#1A2853]">
                          {sec.layout.replace(/_/g, ' ')}
                        </span>
                      </div>
                      {sec.narrative && (
                        <p className="max-w-3xl text-sm text-slate-600 leading-relaxed">
                          {sec.narrative}
                        </p>
                      )}

                      {useRenderedPlate ? (
                        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-card">
                          <img
                            src={`/api/behance/projects/${activeProject.id}/plates/${sec.section_id}`}
                            alt={sec.heading}
                            className="w-full h-auto object-contain"
                          />
                        </div>
                      ) : sec.layout === 'two_up_grid' ? (
                        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                          {secImgs.map((im) => (
                            <div
                              key={im.id}
                              className="overflow-hidden rounded-2xl bg-white p-4 shadow-card border border-slate-200 flex items-center justify-center"
                            >
                              <img
                                src={im.image_url}
                                alt={im.filename}
                                className="max-h-[620px] w-auto object-contain rounded-xl"
                              />
                            </div>
                          ))}
                        </div>
                      ) : sec.layout === 'three_up_grid' ? (
                        <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
                          {secImgs.map((im) => (
                            <div
                              key={im.id}
                              className="overflow-hidden rounded-2xl bg-white p-3 shadow-card border border-slate-200 flex items-center justify-center"
                            >
                              <img
                                src={im.image_url}
                                alt={im.filename}
                                className="max-h-[460px] w-auto object-contain rounded-xl"
                              />
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="space-y-6">
                          {secImgs.map((im) => (
                            <div
                              key={im.id}
                              className="overflow-hidden rounded-2xl bg-[#002244] p-6 sm:p-10 shadow-elevated flex items-center justify-center"
                            >
                              <img
                                src={im.image_url}
                                alt={im.filename}
                                className="max-h-[780px] w-auto object-contain rounded-xl shadow-2xl"
                              />
                            </div>
                          ))}
                        </div>
                      )}
                    </section>
                  );
                })}
              </div>

              {/* Final Presentation & Conclusion */}
              <div className="bg-[#002244] p-8 sm:p-12 text-white space-y-5">
                <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                  <div>
                    <h4 className="text-xs font-extrabold uppercase tracking-widest text-[#97F827]">
                      Final Presentation
                    </h4>
                    <p className="mt-2 text-sm text-slate-200 leading-relaxed">{finalPresentation}</p>
                  </div>
                  <div>
                    <h4 className="text-xs font-extrabold uppercase tracking-widest text-[#97F827]">
                      Conclusion
                    </h4>
                    <p className="mt-2 text-sm text-slate-200 leading-relaxed">{conclusion}</p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2 pt-4 border-t border-white/10">
                  {tagsText
                    .split(',')
                    .map((t) => t.trim())
                    .filter(Boolean)
                    .map((tag) => (
                      <span
                        key={tag}
                        className="rounded-full bg-[#1A2853] px-3 py-1 text-xs font-semibold text-[#97F827] ring-1 ring-white/15"
                      >
                        #{tag}
                      </span>
                    ))}
                </div>
                <div className="flex items-center justify-between pt-2 text-xs text-slate-300">
                  <span className="inline-flex items-center gap-1.5">
                    <CheckCircle2 className="h-4 w-4 text-[#97F827]" />
                    All artwork verified in original resolution via JSOMTECH MEDIA ARCHIVE
                  </span>
                  <button
                    onClick={() => onNavigate('publishing_queue', activeProject.id)}
                    className="rounded-xl bg-[#97F827] px-4 py-2 font-extrabold text-[#002244]"
                  >
                    Proceed to Publishing Queue
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

const TextAreaField: React.FC<{
  label: string;
  value: string;
  onChange: (v: string) => void;
  rows?: number;
}> = ({ label, value, onChange, rows = 3 }) => (
  <div>
    <label className="block text-xs font-bold text-slate-700 mb-1">{label}</label>
    <textarea
      rows={rows}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-700 leading-relaxed"
    />
  </div>
);
