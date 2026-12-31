import React, { useEffect, useState } from 'react';
import { Check, Download, Palette, RefreshCw, Sparkles } from 'lucide-react';
import { api } from '../lib/api';
import type { BehanceProjectDetail, BehanceProjectSummary, NavSection } from '../types/api';

const TEMPLATES = [
  {
    id: 'landscape_cover',
    label: 'Landscape Portfolio Cover',
    desc: 'Editorial split layout pairing crisp studio typography with an undistorted hero poster.',
  },
  {
    id: 'campaign_preview',
    label: 'Campaign Preview',
    desc: 'Multi-poster showcase strip displaying up to 3 cohesive campaign graphics side by side.',
  },
  {
    id: 'brand_identity',
    label: 'Brand Identity Preview',
    desc: 'Focal artwork paired with a structured extracted HEX color swatch identity card.',
  },
  {
    id: 'multi_poster_composition',
    label: 'Multi-Poster Composition',
    desc: 'Balanced 2×2 studio grid framing up to 4 original posters with zero logo cropping.',
  },
];

const BACKDROPS = [
  { id: 'jsomtech_navy', label: 'JSOMTECH Navy (#002244)' },
  { id: 'deep_midnight', label: 'Deep Midnight Studio' },
  { id: 'palette_adaptive', label: 'Adaptive Extracted Palette' },
  { id: 'clean_studio', label: 'Clean Architectural Light' },
];

interface CoverDesignerPageProps {
  initialProjectId?: number | null;
  onNavigate: (section: NavSection, projectId?: number) => void;
}

export const CoverDesignerPage: React.FC<CoverDesignerPageProps> = ({
  initialProjectId,
  onNavigate,
}) => {
  const [projects, setProjects] = useState<BehanceProjectSummary[]>([]);
  const [project, setProject] = useState<BehanceProjectDetail | null>(null);

  const [template, setTemplate] = useState('landscape_cover');
  const [backgroundStyle, setBackgroundStyle] = useState('jsomtech_navy');
  const [headline, setHeadline] = useState('');
  const [subtitle, setSubtitle] = useState('');
  const [featuredIds, setFeaturedIds] = useState<number[]>([]);
  const [showPaletteBar, setShowPaletteBar] = useState(true);
  const [showBrandBadge, setShowBrandBadge] = useState(true);

  const [rendering, setRendering] = useState(false);
  const [cacheBuster, setCacheBuster] = useState(Date.now());
  const [notice, setNotice] = useState<string | null>(null);

  const loadProject = async (id: number) => {
    const detail = await api.getBehanceProject(id);
    setProject(detail);
    const cfg = detail.cover_config || {};
    setTemplate((cfg.template as string) || detail.cover_template || 'landscape_cover');
    setBackgroundStyle((cfg.background_style as string) || 'jsomtech_navy');
    setHeadline((cfg.headline as string) || detail.title);
    setSubtitle((cfg.subtitle as string) || detail.campaign_name || detail.category);
    setShowPaletteBar(cfg.show_palette_bar !== false);
    setShowBrandBadge(cfg.show_brand_badge !== false);
    setFeaturedIds(
      Array.isArray(cfg.featured_image_ids)
        ? (cfg.featured_image_ids as number[])
        : detail.images.map((i) => i.image.id)
    );
    setCacheBuster(Date.now());
  };

  useEffect(() => {
    api.listBehanceProjects().then((list) => {
      setProjects(list);
      const target = initialProjectId ?? list[0]?.id;
      if (target) loadProject(target);
    });
  }, [initialProjectId]);

  const handleRender = async () => {
    if (!project) return;
    setRendering(true);
    setNotice(null);
    try {
      const updated = await api.generateBehanceCover(project.id, {
        template,
        headline: headline.trim() || project.title,
        subtitle: subtitle.trim() || project.category,
        background_style: backgroundStyle,
        featured_image_ids: featuredIds.length > 0 ? featuredIds : undefined,
        show_palette_bar: showPaletteBar,
        show_brand_badge: showBrandBadge,
      });
      setProject(updated);
      setCacheBuster(Date.now());
      setNotice('Rendered Retina 1616×1264 and Standard 808×632 Behance covers cleanly.');
    } finally {
      setRendering(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#002244] px-3 py-0.5 text-[11px] font-bold text-[#97F827]">
            <Palette className="h-3 w-3" />
            RETINA COVER DESIGN GENERATOR
          </span>
          <h1 className="mt-1.5 text-2xl font-extrabold text-[#002244]">Behance Cover Designer</h1>
          <p className="text-sm text-slate-600">
            Generates exact Behance 808×632 ratio covers at 2× Retina (1616×1264 px) without distorting logos or typography.
          </p>
        </div>

        {projects.length > 0 && (
          <select
            value={project?.id || ''}
            onChange={(e) => e.target.value && loadProject(Number(e.target.value))}
            className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-[#002244] max-w-xs"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </select>
        )}
      </div>

      {!project ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-14 text-center shadow-card">
          <Palette className="mx-auto h-10 w-10 text-slate-300" />
          <h3 className="mt-3 text-base font-bold text-[#002244]">No Behance project selected</h3>
          <p className="mt-1 text-sm text-slate-500">
            Build a Behance project first in the AI Project Builder to design its Retina cover.
          </p>
          <button
            onClick={() => onNavigate('ai_builder')}
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#002244] px-5 py-2.5 text-xs font-bold text-[#97F827]"
          >
            <Sparkles className="h-4 w-4" />
            Go to AI Project Builder
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          {/* Controls Column */}
          <div className="xl:col-span-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-5">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                1. Choose Cover Template
              </label>
              <div className="grid grid-cols-1 gap-2">
                {TEMPLATES.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTemplate(t.id)}
                    className={`rounded-xl border p-3 text-left transition ${
                      template === t.id
                        ? 'border-[#002244] bg-[#002244] text-white'
                        : 'border-slate-200 hover:bg-slate-50 text-[#002244]'
                    }`}
                  >
                    <div className="text-xs font-bold flex items-center justify-between">
                      <span>{t.label}</span>
                      {template === t.id && <Check className="h-4 w-4 text-[#97F827]" />}
                    </div>
                    <p
                      className={`mt-0.5 text-[11px] ${
                        template === t.id ? 'text-slate-300' : 'text-slate-500'
                      }`}
                    >
                      {t.desc}
                    </p>
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Cover Headline</label>
                <input
                  type="text"
                  value={headline}
                  onChange={(e) => setHeadline(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm font-semibold"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Cover Subtitle</label>
                <input
                  type="text"
                  value={subtitle}
                  onChange={(e) => setSubtitle(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Backdrop Theme</label>
                <select
                  value={backgroundStyle}
                  onChange={(e) => setBackgroundStyle(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
                >
                  {BACKDROPS.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex flex-wrap gap-4 text-xs font-semibold text-slate-700">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showPaletteBar}
                  onChange={(e) => setShowPaletteBar(e.target.checked)}
                  className="h-4 w-4 accent-[#002244]"
                />
                Show Extracted Color Palette
              </label>
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showBrandBadge}
                  onChange={(e) => setShowBrandBadge(e.target.checked)}
                  className="h-4 w-4 accent-[#002244]"
                />
                Show JSOMTECH Studio Badge
              </label>
            </div>

            {/* Featured Poster Selector */}
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                Featured Posters (order determines focal slot)
              </label>
              <div className="flex gap-2 overflow-x-auto pb-1">
                {project.images.map((item) => {
                  const chosen = featuredIds.includes(item.image.id);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() =>
                        setFeaturedIds((prev) =>
                          prev.includes(item.image.id)
                            ? prev.filter((x) => x !== item.image.id)
                            : [...prev, item.image.id]
                        )
                      }
                      className={`relative h-16 w-16 shrink-0 overflow-hidden rounded-xl border-2 ${
                        chosen ? 'border-[#97F827] ring-2 ring-[#002244]' : 'border-slate-200 opacity-60'
                      }`}
                    >
                      <img
                        src={item.image.image_url}
                        alt={item.image.filename}
                        className="h-full w-full object-cover"
                      />
                      {chosen && (
                        <span className="absolute right-1 top-1 flex h-4 w-4 items-center justify-center rounded-full bg-[#97F827] text-[9px] font-extrabold text-[#002244]">
                          {featuredIds.indexOf(item.image.id) + 1}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            <button
              onClick={handleRender}
              disabled={rendering}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#97F827] px-5 py-3 text-sm font-extrabold text-[#002244] shadow-sm hover:bg-[#a9ff47] disabled:opacity-60"
            >
              <RefreshCw className={`h-4 w-4 ${rendering ? 'animate-spin' : ''}`} />
              {rendering ? 'Rendering Retina Cover...' : 'Generate Retina Cover (1616×1264)'}
            </button>
          </div>

          {/* Live Retina Cover Preview */}
          <div className="xl:col-span-7 space-y-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-[#002244]">Live Cover Preview</h3>
                  <p className="text-xs text-slate-500">
                    Exact Behance 808×632 aspect ratio • Original poster artwork proportionally contained (zero distortion)
                  </p>
                </div>
                {project.cover_url && (
                  <div className="flex gap-2">
                    <a
                      href={`/api/behance/projects/${project.id}/cover/image?size=retina`}
                      download
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-3.5 py-2 text-xs font-bold text-[#97F827]"
                    >
                      <Download className="h-3.5 w-3.5" />
                      1616×1264 Retina
                    </a>
                    <a
                      href={`/api/behance/projects/${project.id}/cover/image?size=standard`}
                      download
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-bold text-[#002244]"
                    >
                      <Download className="h-3.5 w-3.5" />
                      808×632 Standard
                    </a>
                  </div>
                )}
              </div>

              {notice && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-medium text-emerald-800">
                  {notice}
                </div>
              )}

              <div className="overflow-hidden rounded-2xl border border-slate-200 bg-[#001730] aspect-[1616/1264] flex items-center justify-center">
                {project.cover_url ? (
                  <img
                    src={`/api/behance/projects/${project.id}/cover/image?size=retina&t=${cacheBuster}`}
                    alt={project.title}
                    className="h-full w-full object-contain"
                  />
                ) : (
                  <span className="text-xs text-slate-400">
                    Click Generate Retina Cover to render preview.
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
