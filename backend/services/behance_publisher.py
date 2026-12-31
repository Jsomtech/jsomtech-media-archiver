"""Behance Publishing Workflow & Complete Behance-Ready Package Exporter.

Implements the exact 7-state publishing lifecycle, enforces explicit user approval,
never fabricates direct Behance API publishing, and produces a complete agency-grade
Behance upload ZIP package with covers, 1400px plates, original posters, copy, and README.
"""

from __future__ import annotations

import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image
from sqlalchemy.orm import Session

from backend.app.schemas_behance import BehanceShowcaseSection
from backend.app.security import safe_resolve_within, sanitize_filename_component
from backend.models.entities import BehanceProject, BehancePublishLog
from backend.services.behance_cover_generator import BehanceCoverGenerator
from backend.services.behance_integration import OFFICIAL_API_NOTICE, validate_behance_project_url
from backend.services.storage import ArchiveStorageService

BEHANCE_MAX_RETINA_WIDTH = 2800
BEHANCE_TARGET_MAX_BYTES = 9_500_000  # Safely under Behance's 10MB recommended file cap

CATEGORY_TO_CREATIVE_FIELDS: Dict[str, List[str]] = {
    "Brand Identity": ["Branding", "Graphic Design", "Typography"],
    "Social Media Campaigns": ["Graphic Design", "Advertising", "Art Direction"],
    "Advertising Posters": ["Advertising", "Graphic Design", "Typography"],
    "Event Graphics": ["Graphic Design", "Art Direction", "Typography"],
    "Promotional Designs": ["Advertising", "Graphic Design", "Branding"],
    "Digital Products": ["Digital Art", "UI/UX", "Graphic Design"],
    "UI/UX Designs": ["UI/UX", "Interaction Design", "Web Design"],
    "Other Creative Work": ["Graphic Design", "Art Direction", "Digital Art"],
}


def derive_creative_fields(category: str) -> List[str]:
    return CATEGORY_TO_CREATIVE_FIELDS.get(category, ["Graphic Design", "Branding", "Advertising"])


def optimize_image_for_behance(src_path: Path, dst_path: Path) -> Dict[str, Any]:
    """Optimize a poster for Behance sRGB display without damaging quality or distorting aspect ratio."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    orig_size = src_path.stat().st_size

    with Image.open(src_path) as raw:
        rgb = raw.convert("RGB")
        orig_w, orig_h = rgb.size
        # Cap width only if larger than Behance 2x Retina 2800px lightbox standard (never upscale)
        if orig_w > BEHANCE_MAX_RETINA_WIDTH:
            new_h = max(1, int(round(orig_h * (BEHANCE_MAX_RETINA_WIDTH / float(orig_w)))))
            rgb = rgb.resize((BEHANCE_MAX_RETINA_WIDTH, new_h), Image.Resampling.LANCZOS)

        out_w, out_h = rgb.size
        quality = 93
        while quality >= 78:
            rgb.save(dst_path, format="JPEG", quality=quality, optimize=True, progressive=True)
            if dst_path.stat().st_size <= BEHANCE_TARGET_MAX_BYTES:
                break
            quality -= 5

    # Validate written output strictly with Pillow .verify()
    with Image.open(dst_path) as verify_img:
        verify_img.verify()

    opt_size = dst_path.stat().st_size
    return {
        "filename": dst_path.name,
        "width": out_w,
        "height": out_h,
        "original_bytes": orig_size,
        "optimized_bytes": opt_size,
        "validated": True,
    }


def validate_exported_image_file(path: Path) -> Tuple[int, int]:
    """Validate that an exported image file exists and passes Pillow integrity verification."""
    if not path.exists() or path.stat().st_size < 64:
        raise ValueError(f"Exported image missing or empty: {path.name}")
    with Image.open(path) as img_check:
        img_check.verify()
    with Image.open(path) as img:
        return img.size


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _render_project_markdown(project: BehanceProject, palette: List[str], tags: List[str]) -> str:
    sections_raw = json.loads(project.showcase_sections_json or "[]")
    lines = [
        f"# {project.title}",
        "",
        f"**Brand / Studio:** {project.brand_or_client}  ",
        f"**Category:** {project.category}  ",
        f"**Campaign:** {project.campaign_name or project.title}  ",
        f"**Visual Theme:** {project.visual_theme or 'Structured Brand Design'}  ",
        f"**Color Palette:** {', '.join(palette)}  ",
        f"**Assets Included:** {len(project.images)} original high-resolution poster(s)  ",
        "",
        "---",
        "",
        "## Introduction",
        project.introduction or "",
        "",
        "## Project Overview",
        project.overview or "",
        "",
        "## Creative Objectives",
        project.creative_objectives or "",
        "",
        "## Design Concept",
        project.design_concept or "",
        "",
        "## Visual Direction",
        project.visual_direction or "",
        "",
        "## Design Showcase Sections",
    ]
    for idx, sec in enumerate(sections_raw, start=1):
        lines.append(f"### {idx}. {sec.get('heading', 'Showcase')} (`{sec.get('layout', 'full_width')}`)")
        if sec.get("narrative"):
            lines.append(sec["narrative"])
        lines.append("")

    lines.extend(
        [
            "## Final Presentation",
            project.final_presentation or "",
            "",
            "## Conclusion",
            project.conclusion or "",
            "",
            "## Behance Tags",
            ", ".join(tags),
        ]
    )
    return "\n".join(lines)


def _render_upload_readme(project: BehanceProject, tags: List[str]) -> str:
    return f"""# Behance Upload Guide — {project.title}

> Generated by **JSOMTECH MEDIA ARCHIVE — Behance Portfolio Automation**

## Why Manual Upload Is Used
{OFFICIAL_API_NOTICE}

## Package Contents
- `00_COVER/` — Official Behance Retina Cover (`1616×1264 px`) and standard cover (`808×632 px`) matching Behance's exact `808×632` ratio.
- `01_PRESENTATION_PLATES/` — Rendered `1400px`-wide Behance presentation plates (visual palette board, full-width showcases, device/display mockups, and multi-poster spreads).
- `02_ORIGINAL_POSTERS/` — Ordered original unmodified full-resolution posters (`01_...`, `02_...`) with zero cropping or logo distortion.
- `03_PROJECT_COPY/` — Ready-to-paste `PROJECT_DESCRIPTION.md`, `COPY_PASTE_SECTIONS.txt`, `TAGS.txt`, `PRESENTATION_ORDER.json`, and `PROJECT_METADATA.json`.

## Step-by-Step Publishing Instructions on Behance
1. Open **https://www.behance.net/portfolio/editor** while signed into your Adobe / Behance account.
2. Upload the presentation boards from `01_PRESENTATION_PLATES/` (and/or individual full-res posters from `02_ORIGINAL_POSTERS/`) following `03_PROJECT_COPY/PRESENTATION_ORDER.json`.
3. Paste text sections cleanly between visual blocks using `03_PROJECT_COPY/COPY_PASTE_SECTIONS.txt`.
4. Click **Continue / Settings**:
   - **Project Title:** `{project.title}`
   - **Cover Image:** Upload `00_COVER/*_cover_1616x1264.jpg`
   - **Creative Fields / Category:** `{project.category}`
   - **Project Tags:** `{", ".join(tags)}`
5. Click **Publish** on Behance.
6. Copy your live Behance project URL (`https://www.behance.net/gallery/...`) and paste it into **Published Projects** in JSOMTECH MEDIA ARCHIVE to record the published status permanently.
"""


class BehancePublisherService:
    """Controls the 7-state Behance publishing queue, approval gates, and ZIP export."""

    def __init__(
        self, storage: ArchiveStorageService, cover_gen: BehanceCoverGenerator
    ) -> None:
        self.storage = storage
        self.cover_gen = cover_gen

    def _resolve_project_poster_paths(self, project: BehanceProject) -> Dict[int, Path]:
        mapping: Dict[int, Path] = {}
        for link in sorted(project.images, key=lambda x: (x.sort_order, x.id)):
            img = link.image
            if not img or img.is_deleted:
                continue
            rel = img.original_copy_rel_path or img.relative_path
            try:
                p = self.storage.resolve_archive_file(rel)
                if p.exists():
                    mapping[img.id] = p
            except ValueError:
                continue
        return mapping

    def transition_status(
        self,
        db: Session,
        project: BehanceProject,
        *,
        target_status: str,
        explicit_approval: bool = False,
        behance_project_url: Optional[str] = None,
        note: Optional[str] = None,
    ) -> BehanceProject:
        """Enforce safe workflow transitions and explicit user approval gates."""
        if target_status in {"approved", "ready_to_publish", "ready_for_behance_upload"}:
            if not explicit_approval and not project.approved_by_user:
                raise ValueError(
                    "Explicit user approval (explicit_approval=true) is required before approving or marking ready for Behance upload."
                )
            project.approved_by_user = True
            project.approved_at = project.approved_at or utcnow()

        if target_status == "published":
            if not project.approved_by_user and not explicit_approval:
                raise ValueError("Project must be explicitly approved before recording it as published.")
            if not behance_project_url:
                raise ValueError(
                    "To record a project as 'published', provide the real live Behance Project URL "
                    "(e.g. https://www.behance.net/gallery/...). Publishing is never simulated."
                )
            validated_url = validate_behance_project_url(behance_project_url)
            project.behance_project_url = validated_url
            project.published_at = utcnow()
            project.approved_by_user = True
            project.approved_at = project.approved_at or utcnow()

        if target_status == "draft":
            project.approved_by_user = False
            project.approved_at = None

        prev = project.status
        project.status = target_status
        project.last_error = note if target_status == "failed" else None

        db.add(
            BehancePublishLog(
                project_id=project.id,
                action="status_changed",
                status="error" if target_status == "failed" else "success",
                message=(
                    f"Status transitioned: {prev} -> {target_status}."
                    + (f" URL: {project.behance_project_url}" if target_status == "published" else "")
                    + (f" Note: {note}" if note else "")
                ),
            )
        )
        db.commit()
        db.refresh(project)
        return project

    def get_ready_folder_rel_path(self, project: BehanceProject) -> str:
        safe_uid = sanitize_filename_component(project.project_uid, max_length=24)
        return f"Behance_Portfolio/Ready_To_Upload/{safe_uid}"

    def prepare_chrome_upload_package(
        self,
        db: Session,
        project: BehanceProject,
        *,
        target_status: str = "ready_for_behance_upload",
    ) -> Dict[str, Any]:
        """Optimize images, validate all exported files & ZIP, organize drag-and-drop folder & ZIP."""
        self.storage.ensure_structure()
        palette: List[str] = json.loads(project.color_palette_json or "[]")
        tags = [t.strip() for t in (project.tags or "").split(",") if t.strip()]
        creative_fields = derive_creative_fields(project.category)
        poster_map = self._resolve_project_poster_paths(project)
        ordered_links = [
            l for l in sorted(project.images, key=lambda x: (x.sort_order, x.id))
            if l.image and not l.image.is_deleted and l.image.id in poster_map
        ]
        ordered_paths = [poster_map[l.image.id] for l in ordered_links]

        if not ordered_paths:
            raise ValueError("Project has no available poster files on disk to export.")

        # Ensure high-resolution cover exists
        retina_cover: Optional[Path] = None
        std_cover: Optional[Path] = None
        if project.cover_relative_path:
            try:
                cand = self.storage.resolve_archive_file(project.cover_relative_path)
                if cand.exists():
                    retina_cover = cand
            except ValueError:
                retina_cover = None

        if retina_cover is None:
            retina_cover, std_cover = self.cover_gen.generate_cover(
                project_slug=project.slug,
                template=project.cover_template or "landscape_cover",
                headline=project.title,
                subtitle=project.campaign_name or project.category,
                category=project.category,
                palette=palette,
                poster_paths=ordered_paths,
            )
            project.cover_relative_path = retina_cover.relative_to(self.storage.archive_root).as_posix()
        else:
            cand_std = retina_cover.with_name(retina_cover.name.replace("1616x1264", "808x632"))
            std_cover = cand_std if cand_std.exists() else None

        # Validate covers
        validate_exported_image_file(retina_cover)
        if std_cover and std_cover.exists():
            validate_exported_image_file(std_cover)

        # Render & validate 1400px Behance showcase plates
        sections_raw = json.loads(project.showcase_sections_json or "[]")
        rendered_plates: List[Tuple[int, Path, Dict[str, object]]] = []
        for idx, sdict in enumerate(sections_raw, start=1):
            sec = BehanceShowcaseSection.model_validate(sdict)
            sec_paths = [poster_map[iid] for iid in sec.image_ids if iid in poster_map]
            plate_path = self.cover_gen.render_showcase_plate(
                project_slug=project.slug,
                section_id=sec.section_id,
                heading=sec.heading,
                layout=sec.layout,
                narrative=sec.narrative,
                palette=palette,
                poster_paths=sec_paths,
            )
            if plate_path and plate_path.exists():
                validate_exported_image_file(plate_path)
                rendered_plates.append((idx, plate_path, sec.model_dump()))

        # Render & validate 1-File Seamless Behance Case Study (1400px stitched presentation!)
        seamless_path = self.cover_gen.render_seamless_case_study(
            project_uid=project.project_uid,
            title=project.title,
            category=project.category,
            brand_or_client=project.brand_or_client,
            visual_theme=project.visual_theme or "Structured Brand Design",
            introduction=project.introduction or "",
            overview=project.overview or "",
            creative_objectives=project.creative_objectives or "",
            design_concept=project.design_concept or "",
            visual_direction=project.visual_direction or "",
            conclusion=project.conclusion or "",
            tags=tags,
            plate_paths=[p for _i, p, _m in rendered_plates],
        )
        validate_exported_image_file(seamless_path)

        # Build organized drag-and-drop folder on disk inside Behance_Portfolio/Ready_To_Upload/<uid>/
        ready_rel = self.get_ready_folder_rel_path(project)
        ready_dir = safe_resolve_within(self.storage.archive_root, ready_rel)
        if ready_dir.exists():
            shutil.rmtree(ready_dir)
        dir_cover = ready_dir / "00_COVER"
        dir_plates = ready_dir / "01_PRESENTATION_PLATES"
        dir_opt = ready_dir / "02_OPTIMIZED_POSTERS"
        dir_orig = ready_dir / "03_ORIGINAL_POSTERS"
        dir_copy = ready_dir / "04_PROJECT_COPY"
        for d in (dir_cover, dir_plates, dir_opt, dir_orig, dir_copy):
            d.mkdir(parents=True, exist_ok=True)

        # Top-level 2-file Express Drop (1 seamless case study + 1 Retina cover right at root!)
        shutil.copy2(seamless_path, ready_dir / "01_COMPLETE_CASE_STUDY_1400w.jpg")
        shutil.copy2(retina_cover, ready_dir / "02_COVER_1616x1264.jpg")

        shutil.copy2(retina_cover, dir_cover / "cover_1616x1264.jpg")
        if std_cover and std_cover.exists():
            shutil.copy2(std_cover, dir_cover / "cover_808x632.jpg")

        validated_images_count = 2 + (1 if (std_cover and std_cover.exists()) else 0)

        for idx, plate_path, sec_meta in rendered_plates:
            safe_sid = sanitize_filename_component(str(sec_meta.get("section_id") or idx), max_length=24)
            shutil.copy2(plate_path, dir_plates / f"{idx:02d}_{safe_sid}_1400w.jpg")
            validated_images_count += 1

        optimized_stats: List[Dict[str, Any]] = []
        original_total_bytes = 0
        optimized_total_bytes = 0

        for idx, link in enumerate(ordered_links, start=1):
            src_file = poster_map[link.image.id]
            validate_exported_image_file(src_file)
            shutil.copy2(src_file, dir_orig / f"{idx:02d}_{link.image.filename}")

            safe_stem = sanitize_filename_component(Path(link.image.filename).stem, max_length=32)
            opt_dst = dir_opt / f"{idx:02d}_{safe_stem}_behance.jpg"
            stat = optimize_image_for_behance(src_file, opt_dst)
            optimized_stats.append(stat)
            original_total_bytes += int(stat["original_bytes"])
            optimized_total_bytes += int(stat["optimized_bytes"])
            validated_images_count += 1

        # Build ZIP streaming from disk (keeps 02_ORIGINAL_POSTERS/ & 03_PROJECT_COPY/ compatible + adds optimized)
        timestamp = utcnow().strftime("%Y%m%d_%H%M%S")
        safe_slug = sanitize_filename_component(project.slug, max_length=32)
        zip_filename = f"BEHANCE_READY_{safe_slug}_{timestamp}.zip"
        out_zip = safe_resolve_within(self.storage.behance_packages_dir, zip_filename)
        tmp_zip = out_zip.with_suffix(".zip.tmp")

        presentation_order: List[Dict[str, Any]] = []
        desc_md = _render_project_markdown(project, palette, tags)
        copy_paste_txt = (
            f"TITLE:\n{project.title}\n\n"
            f"CREATIVE FIELDS:\n{', '.join(creative_fields)}\n\n"
            f"INTRODUCTION:\n{project.introduction or ''}\n\n"
            f"OVERVIEW:\n{project.overview or ''}\n\n"
            f"CREATIVE OBJECTIVES:\n{project.creative_objectives or ''}\n\n"
            f"DESIGN CONCEPT:\n{project.design_concept or ''}\n\n"
            f"VISUAL DIRECTION:\n{project.visual_direction or ''}\n\n"
            f"FINAL PRESENTATION:\n{project.final_presentation or ''}\n\n"
            f"CONCLUSION:\n{project.conclusion or ''}\n\n"
            f"TAGS:\n{', '.join(tags)}\n"
        )
        readme_md = _render_upload_readme(project, tags)

        with zipfile.ZipFile(tmp_zip, mode="w", allowZip64=True) as zf:
            # Top-level Express 1-File Seamless Case Study
            zf.write(
                seamless_path,
                arcname="01_COMPLETE_CASE_STUDY_1400w.jpg",
                compress_type=zipfile.ZIP_STORED,
            )

            # 00_COVER/
            zf.write(retina_cover, arcname="00_COVER/cover_1616x1264.jpg", compress_type=zipfile.ZIP_STORED)
            if std_cover and std_cover.exists():
                zf.write(std_cover, arcname="00_COVER/cover_808x632.jpg", compress_type=zipfile.ZIP_STORED)

            # 01_PRESENTATION_PLATES/
            for idx, plate_path, sec_meta in rendered_plates:
                safe_sid = sanitize_filename_component(str(sec_meta.get("section_id") or idx), max_length=24)
                arc = f"01_PRESENTATION_PLATES/{idx:02d}_{safe_sid}_1400w.jpg"
                zf.write(plate_path, arcname=arc, compress_type=zipfile.ZIP_STORED)
                presentation_order.append(
                    {
                        "step": idx,
                        "type": "presentation_plate",
                        "file": arc,
                        "heading": sec_meta.get("heading"),
                        "layout": sec_meta.get("layout"),
                    }
                )

            # 02_ORIGINAL_POSTERS/ & 02_OPTIMIZED_POSTERS/
            for idx, link in enumerate(ordered_links, start=1):
                disk_file = poster_map[link.image.id]
                arc = f"02_ORIGINAL_POSTERS/{idx:02d}_{link.image.filename}"
                zf.write(disk_file, arcname=arc, compress_type=zipfile.ZIP_STORED)

                safe_stem = sanitize_filename_component(Path(link.image.filename).stem, max_length=32)
                opt_file = dir_opt / f"{idx:02d}_{safe_stem}_behance.jpg"
                opt_arc = f"02_OPTIMIZED_POSTERS/{opt_file.name}"
                zf.write(opt_file, arcname=opt_arc, compress_type=zipfile.ZIP_STORED)

                presentation_order.append(
                    {
                        "step": len(rendered_plates) + idx,
                        "type": "original_poster",
                        "file": arc,
                        "optimized_file": opt_arc,
                        "filename": link.image.filename,
                        "dimensions": f"{link.image.width}x{link.image.height}",
                        "section_role": link.section_role,
                    }
                )

            # 03_PROJECT_COPY/
            meta_json = json.dumps(
                {
                    "project_uid": project.project_uid,
                    "title": project.title,
                    "category": project.category,
                    "creative_fields": creative_fields,
                    "campaign_name": project.campaign_name,
                    "brand_or_client": project.brand_or_client,
                    "visual_theme": project.visual_theme,
                    "color_palette": palette,
                    "tags": tags,
                    "source_collection": project.source_collection_name,
                    "validated_images": validated_images_count,
                    "exported_at": utcnow().isoformat(),
                },
                indent=2,
                ensure_ascii=False,
            )
            order_json = json.dumps(presentation_order, indent=2, ensure_ascii=False)

            zf.writestr("03_PROJECT_COPY/PROJECT_DESCRIPTION.md", desc_md.encode("utf-8"), zipfile.ZIP_DEFLATED)
            zf.writestr("03_PROJECT_COPY/COPY_PASTE_SECTIONS.txt", copy_paste_txt.encode("utf-8"), zipfile.ZIP_DEFLATED)
            zf.writestr("03_PROJECT_COPY/TAGS.txt", ("\n".join(tags)).encode("utf-8"), zipfile.ZIP_DEFLATED)
            zf.writestr("03_PROJECT_COPY/CREATIVE_FIELDS.txt", ("\n".join(creative_fields)).encode("utf-8"), zipfile.ZIP_DEFLATED)
            zf.writestr("03_PROJECT_COPY/PRESENTATION_ORDER.json", order_json.encode("utf-8"), zipfile.ZIP_DEFLATED)
            zf.writestr("03_PROJECT_COPY/PROJECT_METADATA.json", meta_json.encode("utf-8"), zipfile.ZIP_DEFLATED)
            zf.writestr("README_BEHANCE_UPLOAD.md", readme_md.encode("utf-8"), zipfile.ZIP_DEFLATED)

        # Write matching copy files into local drag-and-drop folder
        (dir_copy / "PROJECT_DESCRIPTION.md").write_text(desc_md, encoding="utf-8")
        (dir_copy / "COPY_PASTE_SECTIONS.txt").write_text(copy_paste_txt, encoding="utf-8")
        (dir_copy / "TAGS.txt").write_text("\n".join(tags), encoding="utf-8")
        (dir_copy / "CREATIVE_FIELDS.txt").write_text("\n".join(creative_fields), encoding="utf-8")
        (dir_copy / "PRESENTATION_ORDER.json").write_text(order_json, encoding="utf-8")
        (dir_copy / "PROJECT_METADATA.json").write_text(meta_json, encoding="utf-8")
        (ready_dir / "README_BEHANCE_UPLOAD.md").write_text(readme_md, encoding="utf-8")

        # Validate complete ZIP package integrity (CRC check across every entry!)
        with zipfile.ZipFile(tmp_zip, mode="r") as zcheck:
            bad_member = zcheck.testzip()
            if bad_member is not None:
                raise ValueError(f"ZIP integrity validation failed on member: {bad_member}")

        tmp_zip.replace(out_zip)

        project.last_export_zip_path = out_zip.relative_to(self.storage.archive_root).as_posix()
        project.last_export_filename = zip_filename
        project.last_exported_at = utcnow()
        if target_status and project.status != "published":
            project.status = target_status

        db.add(
            BehancePublishLog(
                project_id=project.id,
                action="exported_manual_package",
                status="success",
                message=(
                    f"Prepared & validated Behance upload folder and ZIP '{zip_filename}' "
                    f"({validated_images_count} Pillow-verified images, CRC-verified ZIP, "
                    f"optimized {original_total_bytes:,} B -> {optimized_total_bytes:,} B)."
                ),
            )
        )
        db.commit()
        db.refresh(project)
        return {
            "zip_path": out_zip,
            "zip_filename": zip_filename,
            "zip_size_bytes": out_zip.stat().st_size,
            "ready_folder_rel_path": ready_rel,
            "ready_folder_abs_path": str(ready_dir),
            "creative_fields": creative_fields,
            "plates_count": len(rendered_plates),
            "posters_count": len(ordered_links),
            "validated_images_count": validated_images_count,
            "original_total_bytes": original_total_bytes,
            "optimized_total_bytes": optimized_total_bytes,
            "zip_integrity_ok": True,
            "seamless_case_study_filename": "01_COMPLETE_CASE_STUDY_1400w.jpg",
            "seamless_case_study_bytes": seamless_path.stat().st_size,
            "presentation_order": presentation_order,
        }

    def export_behance_ready_package(
        self, db: Session, project: BehanceProject, *, mark_exported_status: bool = True
    ) -> Tuple[Path, str]:
        """Build a complete Behance-ready ZIP package (backward-compatible wrapper)."""
        res = self.prepare_chrome_upload_package(
            db,
            project,
            target_status="exported_for_manual_upload" if mark_exported_status else project.status,
        )
        return res["zip_path"], res["zip_filename"]

    def attempt_publish(
        self,
        db: Session,
        project: BehanceProject,
        *,
        explicit_approval: bool,
        auto_export_if_unavailable: bool = True,
    ) -> dict:
        """Honest publish workflow: enforces approval, reports official API limitation, exports ready ZIP."""
        if not explicit_approval and not project.approved_by_user:
            raise ValueError(
                "Publishing blocked: explicit user approval is required before publishing or exporting."
            )

        if explicit_approval and not project.approved_by_user:
            project.approved_by_user = True
            project.approved_at = utcnow()

        # Log the honest API check — NEVER simulate a fake Behance API publication!
        db.add(
            BehancePublishLog(
                project_id=project.id,
                action="publish_attempted",
                status="warning",
                message=(
                    "Direct API publishing to Behance is unavailable because Adobe permanently retired "
                    "the public Behance REST API. Never simulating publication — preparing Behance-ready manual export package."
                ),
            )
        )
        db.commit()

        if auto_export_if_unavailable:
            _zip_path, zip_name = self.export_behance_ready_package(
                db, project, mark_exported_status=True
            )
            return {
                "direct_api_published": False,
                "exported_for_manual_upload": True,
                "message": (
                    f"Direct publishing is not offered by Behance's retired public API. "
                    f"Instead, your approved Behance-ready package '{zip_name}' has been exported "
                    f"(Retina cover + 1400px plates + original posters + descriptions + tags + upload README). "
                    f"Upload at behance.net/portfolio/editor, then record your live Behance URL here."
                ),
                "export_download_url": f"/api/behance/projects/{project.id}/export/download",
            }

        project.status = "ready_to_publish"
        db.commit()
        db.refresh(project)
        return {
            "direct_api_published": False,
            "exported_for_manual_upload": False,
            "message": (
                "Direct Behance API publishing is unavailable (Adobe retired public Behance API). "
                "Project remains in 'ready_to_publish' state until you export the Behance-ready ZIP."
            ),
            "export_download_url": None,
        }
