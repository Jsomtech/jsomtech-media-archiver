import React, { useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  Download,
  Edit3,
  FileArchive,
  FileText,
  FolderKanban,
  GitMerge,
  Plus,
  Save,
  Scissors,
  Sparkles,
  Trash2,
  Wand2,
  X,
} from 'lucide-react';
import { api, formatBytes } from '../lib/api';
import type {
  CollectionDetail,
  CollectionSummary,
  DownloadedImageItem,
  NavSection,
} from '../types/api';
import { ConfirmModal } from '../components/ConfirmModal';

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

interface CollectionsPageProps {
  onNavigate?: (section: NavSection, projectId?: number) => void;
}

export const CollectionsPage: React.FC<CollectionsPageProps> = ({ onNavigate }) => {
  const [collections, setCollections] = useState<CollectionSummary[]>([]);
  const [selected, setSelected] = useState<CollectionDetail | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [showEditMeta, setShowEditMeta] = useState(false);
  const [showMerge, setShowMerge] = useState(false);
  const [showSplit, setShowSplit] = useState(false);
  const [showPicker, setShowPicker] = useState(false);

  const [galleryChoices, setGalleryChoices] = useState<DownloadedImageItem[]>([]);
  const [pickerSelection, setPickerSelection] = useState<number[]>([]);

  // Create form
  const [newName, setNewName] = useState('');
  const [newCategory, setNewCategory] = useState('Social Media Campaigns');
  const [newDesc, setNewDesc] = useState('');

  // Rename / Edit Collection modal
  const [editName, setEditName] = useState('');
  const [editCategory, setEditCategory] = useState('Social Media Campaigns');
  const [editDesc, setEditDesc] = useState('');

  // Merge state
  const [mergeIds, setMergeIds] = useState<number[]>([]);
  const [mergeTargetName, setMergeTargetName] = useState('');
  const [mergeTargetCategory, setMergeTargetCategory] = useState('Social Media Campaigns');
  const [mergeDeleteSources, setMergeDeleteSources] = useState(false);

  // Split state
  const [splitNewName, setSplitNewName] = useState('');
  const [splitCategory, setSplitCategory] = useState('Advertising Posters');
  const [splitImageIds, setSplitImageIds] = useState<number[]>([]);

  // Behance draft editor
  const [behanceTitle, setBehanceTitle] = useState('');
  const [behanceDraft, setBehanceDraft] = useState('');
  const [behanceTags, setBehanceTags] = useState('');

  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);

  const notify = (text: string) => {
    setToast(text);
    setTimeout(() => setToast(null), 4500);
  };

  const loadCollections = async (keepSelectedId?: number) => {
    const list = await api.listCollections();
    setCollections(list);
    const targetId = keepSelectedId ?? selected?.id ?? list[0]?.id;
    if (targetId && list.some((c) => c.id === targetId)) {
      const detail = await api.getCollection(targetId);
      setSelected(detail);
      setBehanceTitle(detail.behance_project_title || '');
      setBehanceDraft(detail.behance_description_draft || '');
      setBehanceTags(detail.behance_tags || '');
    } else if (list[0]) {
      const detail = await api.getCollection(list[0].id);
      setSelected(detail);
      setBehanceTitle(detail.behance_project_title || '');
      setBehanceDraft(detail.behance_description_draft || '');
      setBehanceTags(detail.behance_tags || '');
    } else {
      setSelected(null);
    }
  };

  useEffect(() => {
    loadCollections().catch(() => {});
  }, []);

  const selectCollection = async (id: number) => {
    const detail = await api.getCollection(id);
    setSelected(detail);
    setBehanceTitle(detail.behance_project_title || '');
    setBehanceDraft(detail.behance_description_draft || '');
    setBehanceTags(detail.behance_tags || '');
  };

  const handleAutoGroup = async () => {
    setBusy(true);
    try {
      const res = await api.autoGroupSmartCollections();
      await loadCollections();
      notify(
        `Smart Collections analyzed ${res.total_posters_analyzed} poster(s): created ${res.collections_created} and updated ${res.collections_updated} smart collection(s).`
      );
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Smart auto-grouping failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setBusy(true);
    try {
      const created = await api.createCollection({
        name: newName.trim(),
        category: newCategory,
        description: newDesc.trim() || undefined,
      });
      setNewName('');
      setNewDesc('');
      setShowCreate(false);
      await loadCollections(created.id);
      notify(`Created collection "${created.name}".`);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to create collection.');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveRenameEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !editName.trim()) return;
    setBusy(true);
    try {
      const updated = await api.updateCollection(selected.id, {
        name: editName.trim(),
        category: editCategory,
        description: editDesc,
      });
      setSelected(updated);
      setShowEditMeta(false);
      await loadCollections(updated.id);
      notify(`Updated collection "${updated.name}".`);
    } finally {
      setBusy(false);
    }
  };

  const handleMerge = async (e: React.FormEvent) => {
    e.preventDefault();
    if (mergeIds.length < 2 || !mergeTargetName.trim()) return;
    setBusy(true);
    try {
      const merged = await api.mergeSmartCollections({
        source_collection_ids: mergeIds,
        target_name: mergeTargetName.trim(),
        target_category: mergeTargetCategory,
        delete_sources: mergeDeleteSources,
      });
      setShowMerge(false);
      setMergeIds([]);
      setMergeTargetName('');
      await loadCollections(merged.id);
      notify(`Merged collections into "${merged.name}" (${merged.image_count} posters).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Merge failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleSplit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || splitImageIds.length === 0 || !splitNewName.trim()) return;
    setBusy(true);
    try {
      const res = await api.splitSmartCollection({
        source_collection_id: selected.id,
        new_collection_name: splitNewName.trim(),
        new_category: splitCategory,
        image_ids_to_move: splitImageIds,
      });
      setShowSplit(false);
      setSplitImageIds([]);
      setSplitNewName('');
      await loadCollections(res.new_collection.id);
      notify(
        `Split ${res.new_collection.image_count} poster(s) into "${res.new_collection.name}".`
      );
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Split failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleBuildAIProject = async () => {
    if (!selected || selected.items.length === 0) return;
    setBusy(true);
    try {
      const built = await api.aiBuildBehanceProject({
        collection_id: selected.id,
        cover_template: 'landscape_cover',
      });
      notify(`Created Behance project "${built.title}"!`);
      if (onNavigate) onNavigate('ai_builder', built.id);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Could not build AI project from collection.');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveDraft = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const updated = await api.updateCollection(selected.id, {
        behance_project_title: behanceTitle,
        behance_description_draft: behanceDraft,
        behance_tags: behanceTags,
      });
      setSelected(updated);
      notify('Saved collection metadata draft.');
    } finally {
      setBusy(false);
    }
  };

  const handleAutoDraft = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const updated = await api.generateBehanceDraft(selected.id);
      setSelected(updated);
      setBehanceTitle(updated.behance_project_title || '');
      setBehanceDraft(updated.behance_description_draft || '');
      notify('Generated project title and description draft.');
    } finally {
      setBusy(false);
    }
  };

  const moveItem = async (index: number, delta: number) => {
    if (!selected) return;
    const nextIndex = index + delta;
    if (nextIndex < 0 || nextIndex >= selected.items.length) return;
    const ids = selected.items.map((it) => it.image.id);
    const [moved] = ids.splice(index, 1);
    ids.splice(nextIndex, 0, moved);
    const updated = await api.reorderCollection(selected.id, ids);
    setSelected(updated);
  };

  const removeItem = async (imageId: number) => {
    if (!selected) return;
    const updated = await api.removeImageFromCollection(selected.id, imageId);
    setSelected(updated);
    await loadCollections(selected.id);
  };

  const openPosterPicker = async () => {
    const res = await api.listGallery({ page: 1, page_size: 100 });
    setGalleryChoices(res.items);
    setPickerSelection([]);
    setShowPicker(true);
  };

  const addPickedImages = async () => {
    if (!selected || pickerSelection.length === 0) return;
    setBusy(true);
    try {
      const updated = await api.addImagesToCollection(selected.id, pickerSelection);
      setSelected(updated);
      setShowPicker(false);
      await loadCollections(selected.id);
      notify(`Added ${pickerSelection.length} poster(s) to "${selected.name}".`);
    } finally {
      setBusy(false);
    }
  };

  const handleExportBehanceZip = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const job = await api.exportCollectionZip(selected.id);
      notify(`Exporting collection ZIP (${job.export_uid})...`);
      for (let i = 0; i < 40; i++) {
        await new Promise((r) => setTimeout(r, 600));
        const st = await api.getExportStatus(job.id);
        if (st.status === 'completed' && st.download_url) {
          window.location.href = st.download_url;
          notify(`Downloaded ZIP: ${st.output_filename}`);
          return;
        }
        if (st.status === 'failed') {
          notify(`Export failed: ${st.error_message}`);
          return;
        }
      }
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteCollection = async () => {
    if (!selected) return;
    await api.deleteCollection(selected.id);
    setDeleteConfirmOpen(false);
    setSelected(null);
    await loadCollections();
    notify('Collection removed.');
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#002244] px-3 py-0.5 text-[11px] font-bold text-[#97F827]">
            SMART COLLECTIONS & CURATION
          </span>
          <h1 className="mt-1.5 text-2xl font-extrabold text-[#002244]">Project Collections</h1>
          <p className="text-sm text-slate-600">
            Auto-classify archived posters into 8 creative categories, then merge, split, rename, or launch AI Behance Projects.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleAutoGroup}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-xl bg-[#97F827] px-4 py-2.5 text-xs font-extrabold text-[#002244] shadow-sm hover:bg-[#a9ff47] disabled:opacity-60"
          >
            <Wand2 className="h-4 w-4" />
            Auto-Group Smart Collections
          </button>
          <button
            onClick={() => {
              setMergeIds([]);
              setMergeTargetName('');
              setShowMerge(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-xs font-bold text-[#002244] hover:bg-slate-50"
          >
            <GitMerge className="h-4 w-4" />
            Merge
          </button>
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-4 py-2.5 text-xs font-bold text-white hover:bg-[#1A2853]"
          >
            <Plus className="h-4 w-4 text-[#97F827]" />
            New Collection
          </button>
        </div>
      </div>

      {toast && (
        <div className="rounded-xl bg-[#002244] px-4 py-3 text-xs font-semibold text-[#97F827] shadow-md">
          {toast}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Collections List */}
        <div className="lg:col-span-4 space-y-2.5">
          {collections.map((c) => {
            const active = selected?.id === c.id;
            return (
              <button
                key={c.id}
                onClick={() => selectCollection(c.id)}
                className={`w-full text-left rounded-2xl border p-4 transition ${
                  active
                    ? 'border-[#002244] bg-[#002244] text-white shadow-elevated'
                    : 'border-slate-200 bg-white text-[#002244] hover:border-[#1A2853]/40 shadow-card'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <FolderKanban
                        className={`h-4 w-4 shrink-0 ${active ? 'text-[#97F827]' : 'text-[#1A2853]'}`}
                      />
                      <span className="truncate font-bold text-sm">{c.name}</span>
                    </div>
                    <div className={`mt-1 text-[11px] font-semibold ${active ? 'text-[#97F827]' : 'text-slate-400'}`}>
                      {c.category}
                    </div>
                  </div>
                  <span
                    className={`shrink-0 rounded-lg px-2 py-0.5 text-xs font-bold tabular-nums ${
                      active ? 'bg-[#97F827] text-[#002244]' : 'bg-slate-100 text-slate-700'
                    }`}
                  >
                    {c.image_count}
                  </span>
                </div>
              </button>
            );
          })}
        </div>

        {/* Selected Collection Studio */}
        <div className="lg:col-span-8 space-y-6">
          {selected ? (
            <>
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-xl font-extrabold text-[#002244]">{selected.name}</h2>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">
                        {selected.category}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">{selected.description}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={handleBuildAIProject}
                      disabled={busy || selected.items.length === 0}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#97F827] px-3.5 py-2 text-xs font-extrabold text-[#002244] hover:bg-[#a9ff47] disabled:opacity-40"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      Build Behance Project (AI)
                    </button>
                    <button
                      onClick={openPosterPicker}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-3.5 py-2 text-xs font-bold text-white hover:bg-[#1A2853]"
                    >
                      <Plus className="h-3.5 w-3.5 text-[#97F827]" />
                      Add Posters
                    </button>
                    <button
                      onClick={() => {
                        setEditName(selected.name);
                        setEditCategory(selected.category);
                        setEditDesc(selected.description || '');
                        setShowEditMeta(true);
                      }}
                      className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50"
                      title="Rename / Edit Collection"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      Rename
                    </button>
                    {selected.items.length >= 2 && (
                      <button
                        onClick={() => {
                          setSplitImageIds([]);
                          setSplitNewName(`${selected.name} — Part 2`);
                          setSplitCategory(selected.category);
                          setShowSplit(true);
                        }}
                        className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50"
                        title="Split posters into new collection"
                      >
                        <Scissors className="h-3.5 w-3.5" />
                        Split
                      </button>
                    )}
                    <a
                      href={`/api/collections/${selected.id}/document`}
                      className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50"
                    >
                      <FileText className="h-3.5 w-3.5" />
                      Brief
                    </a>
                    <button
                      onClick={handleExportBehanceZip}
                      disabled={busy || selected.items.length === 0}
                      className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold text-[#002244] hover:bg-slate-50 disabled:opacity-40"
                    >
                      <FileArchive className="h-3.5 w-3.5" />
                      ZIP
                    </button>
                    {!selected.is_suggested && (
                      <button
                        onClick={() => setDeleteConfirmOpen(true)}
                        className="rounded-xl border border-rose-200 p-2 text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>

                {/* Quick Draft Section */}
                <div className="space-y-3 border-t border-slate-100 pt-4">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                      Collection Brief & Tags
                    </span>
                    <button
                      onClick={handleAutoDraft}
                      disabled={busy}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-semibold text-[#002244] hover:bg-slate-200"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      Auto-Draft
                    </button>
                  </div>
                  <input
                    type="text"
                    value={behanceTitle}
                    onChange={(e) => setBehanceTitle(e.target.value)}
                    placeholder="Behance Project Title"
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm font-semibold text-[#002244]"
                  />
                  <textarea
                    rows={3}
                    value={behanceDraft}
                    onChange={(e) => setBehanceDraft(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-700"
                  />
                  <div className="flex gap-3">
                    <input
                      type="text"
                      value={behanceTags}
                      onChange={(e) => setBehanceTags(e.target.value)}
                      placeholder="Tags (comma-separated)"
                      className="flex-1 rounded-xl border border-slate-200 px-3.5 py-2 text-xs"
                    />
                    <button
                      onClick={handleSaveDraft}
                      disabled={busy}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-white"
                    >
                      <Save className="h-3.5 w-3.5 text-[#97F827]" />
                      Save
                    </button>
                  </div>
                </div>
              </div>

              {/* Ordered Posters */}
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card">
                <h3 className="text-base font-bold text-[#002244] mb-4">
                  Collection Posters ({selected.items.length})
                </h3>
                {selected.items.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-10 text-center">
                    <p className="text-sm font-semibold text-slate-600">No posters in this collection yet.</p>
                    <button
                      onClick={openPosterPicker}
                      className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827]"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Select Posters
                    </button>
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {selected.items.map((item, idx) => (
                      <div key={item.id} className="flex items-center gap-4 rounded-xl border border-slate-200 p-3">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#002244] text-xs font-extrabold text-[#97F827]">
                          {String(idx + 1).padStart(2, '0')}
                        </div>
                        <img
                          src={item.image.image_url}
                          alt={item.image.filename}
                          className="h-16 w-16 shrink-0 rounded-lg object-cover border border-slate-200"
                        />
                        <div className="min-w-0 flex-1">
                          <div className="truncate font-mono text-xs font-bold text-[#002244]">
                            {item.image.filename}
                          </div>
                          <div className="text-xs text-slate-500">
                            {item.image.width}×{item.image.height} • {item.image.image_format} •{' '}
                            {formatBytes(item.image.file_size)}
                          </div>
                        </div>
                        <div className="flex items-center gap-1">
                          <button
                            onClick={() => moveItem(idx, -1)}
                            disabled={idx === 0}
                            className="rounded-lg border border-slate-200 p-1.5 disabled:opacity-30"
                          >
                            <ArrowUp className="h-3.5 w-3.5" />
                          </button>
                          <button
                            onClick={() => moveItem(idx, 1)}
                            disabled={idx === selected.items.length - 1}
                            className="rounded-lg border border-slate-200 p-1.5 disabled:opacity-30"
                          >
                            <ArrowDown className="h-3.5 w-3.5" />
                          </button>
                          <a
                            href={item.image.download_url}
                            className="rounded-lg border border-slate-200 p-1.5"
                          >
                            <Download className="h-3.5 w-3.5" />
                          </a>
                          <button
                            onClick={() => removeItem(item.image.id)}
                            className="rounded-lg border border-rose-200 p-1.5 text-rose-600"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>
      </div>

      {/* Create Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/60 p-4 backdrop-blur-sm">
          <form onSubmit={handleCreate} className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-[#002244]">Create Smart Collection</h3>
            <input
              required
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Collection Name"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <select
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            >
              {SMART_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
            <textarea
              rows={3}
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              placeholder="Description"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowCreate(false)} className="rounded-xl border px-4 py-2 text-xs font-semibold">Cancel</button>
              <button type="submit" disabled={busy} className="rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827]">Create</button>
            </div>
          </form>
        </div>
      )}

      {/* Rename / Edit Modal */}
      {showEditMeta && selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/60 p-4 backdrop-blur-sm">
          <form onSubmit={handleSaveRenameEdit} className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-[#002244]">Rename & Edit Collection</h3>
            <input
              required
              type="text"
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm font-semibold"
            />
            <select
              value={editCategory}
              onChange={(e) => setEditCategory(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            >
              {SMART_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
            <textarea
              rows={3}
              value={editDesc}
              onChange={(e) => setEditDesc(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowEditMeta(false)} className="rounded-xl border px-4 py-2 text-xs font-semibold">Cancel</button>
              <button type="submit" disabled={busy} className="rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827]">Save Changes</button>
            </div>
          </form>
        </div>
      )}

      {/* Merge Collections Modal */}
      {showMerge && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/60 p-4 backdrop-blur-sm">
          <form onSubmit={handleMerge} className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-[#002244]">Merge Collections</h3>
            <p className="text-xs text-slate-500">Select 2 or more collections to combine into a unified portfolio collection.</p>
            <div className="max-h-48 overflow-y-auto space-y-1.5 border border-slate-100 rounded-xl p-2">
              {collections.map((c) => (
                <label key={c.id} className="flex items-center justify-between gap-2 rounded-lg p-2 hover:bg-slate-50 text-xs cursor-pointer">
                  <span className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={mergeIds.includes(c.id)}
                      onChange={() =>
                        setMergeIds((prev) =>
                          prev.includes(c.id) ? prev.filter((x) => x !== c.id) : [...prev, c.id]
                        )
                      }
                    />
                    <span className="font-semibold text-[#002244]">{c.name}</span>
                  </span>
                  <span className="text-slate-400">{c.image_count} posters</span>
                </label>
              ))}
            </div>
            <input
              required
              type="text"
              value={mergeTargetName}
              onChange={(e) => setMergeTargetName(e.target.value)}
              placeholder="Merged Collection Name"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <select
              value={mergeTargetCategory}
              onChange={(e) => setMergeTargetCategory(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            >
              {SMART_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
            <label className="flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
              <input
                type="checkbox"
                checked={mergeDeleteSources}
                onChange={(e) => setMergeDeleteSources(e.target.checked)}
              />
              Remove source collections after merging (original posters stay safe)
            </label>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowMerge(false)} className="rounded-xl border px-4 py-2 text-xs font-semibold">Cancel</button>
              <button type="submit" disabled={mergeIds.length < 2 || busy} className="rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827] disabled:opacity-40">
                Merge {mergeIds.length} Collections
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Split Collection Modal */}
      {showSplit && selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/60 p-4 backdrop-blur-sm">
          <form onSubmit={handleSplit} className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl space-y-4">
            <h3 className="text-base font-bold text-[#002244]">Split "{selected.name}"</h3>
            <p className="text-xs text-slate-500">Select posters to move into a new standalone collection.</p>
            <div className="grid grid-cols-3 gap-2 max-h-52 overflow-y-auto">
              {selected.items.map((item) => {
                const picked = splitImageIds.includes(item.image.id);
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() =>
                      setSplitImageIds((prev) =>
                        prev.includes(item.image.id)
                          ? prev.filter((x) => x !== item.image.id)
                          : [...prev, item.image.id]
                      )
                    }
                    className={`overflow-hidden rounded-xl border-2 ${
                      picked ? 'border-[#97F827] ring-2 ring-[#002244]' : 'border-slate-200'
                    }`}
                  >
                    <img src={item.image.image_url} alt={item.image.filename} className="aspect-square w-full object-cover" />
                  </button>
                );
              })}
            </div>
            <input
              required
              type="text"
              value={splitNewName}
              onChange={(e) => setSplitNewName(e.target.value)}
              placeholder="New Split Collection Name"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            />
            <select
              value={splitCategory}
              onChange={(e) => setSplitCategory(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm"
            >
              {SMART_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowSplit(false)} className="rounded-xl border px-4 py-2 text-xs font-semibold">Cancel</button>
              <button type="submit" disabled={splitImageIds.length === 0 || busy} className="rounded-xl bg-[#002244] px-4 py-2 text-xs font-bold text-[#97F827] disabled:opacity-40">
                Move {splitImageIds.length} Poster(s)
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Poster Picker Modal */}
      {showPicker && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#001730]/70 p-4 backdrop-blur-sm">
          <div className="flex max-h-[85vh] w-full max-w-4xl flex-col rounded-2xl bg-white shadow-2xl overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
              <h3 className="text-base font-bold text-[#002244]">
                Select Posters ({pickerSelection.length} selected)
              </h3>
              <button onClick={() => setShowPicker(false)}><X className="h-5 w-5 text-slate-400" /></button>
            </div>
            <div className="flex-1 overflow-y-auto p-5">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {galleryChoices.map((img) => {
                  const checked = pickerSelection.includes(img.id);
                  return (
                    <button
                      key={img.id}
                      type="button"
                      onClick={() =>
                        setPickerSelection((prev) =>
                          prev.includes(img.id) ? prev.filter((x) => x !== img.id) : [...prev, img.id]
                        )
                      }
                      className={`overflow-hidden rounded-xl border-2 text-left ${
                        checked ? 'border-[#97F827] ring-2 ring-[#002244]' : 'border-slate-200'
                      }`}
                    >
                      <img src={img.image_url} alt={img.filename} className="aspect-square w-full object-cover" />
                      <div className="truncate bg-white px-2 py-1.5 font-mono text-[10px] text-[#002244]">{img.filename}</div>
                    </button>
                  );
                })}
              </div>
            </div>
            <div className="flex justify-end gap-3 border-t border-slate-100 px-6 py-4">
              <button onClick={() => setShowPicker(false)} className="rounded-xl border px-4 py-2 text-xs font-semibold">Cancel</button>
              <button onClick={addPickedImages} disabled={pickerSelection.length === 0 || busy} className="rounded-xl bg-[#002244] px-5 py-2 text-xs font-bold text-[#97F827] disabled:opacity-40">
                Add {pickerSelection.length} Poster(s)
              </button>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={deleteConfirmOpen}
        title="Delete Portfolio Collection?"
        description="This removes the collection grouping only. Original archived posters remain untouched."
        confirmLabel="Delete Collection"
        danger
        onConfirm={handleDeleteCollection}
        onCancel={() => setDeleteConfirmOpen(false)}
      />
    </div>
  );
};
