"""Behance Portfolio Automation REST API (strictly separated from Facebook endpoints)."""

from __future__ import annotations

import json
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.api.deps import get_services, serialize_image
from backend.app.schemas import CollectionSummaryResponse
from backend.app.schemas_behance import (
    AIBuildProjectRequest,
    BEHANCE_PROJECT_STATES,
    BehanceAccountConnectRequest,
    BehanceAccountStatusResponse,
    BehancePortfolioOverviewResponse,
    BehanceProjectDetailResponse,
    BehanceProjectImageResponse,
    BehanceProjectSummaryResponse,
    BehanceProjectUpdateRequest,
    BehancePublishAttemptRequest,
    BehancePublishAttemptResponse,
    BehancePublishLogResponse,
    BehanceShowcaseSection,
    ChromeOpenRequest,
    ChromeOpenResponse,
    ChromeStatusResponse,
    CoverGenerateRequest,
    MergeCollectionsRequest,
    PrepareUploadBundleRequest,
    PrepareUploadBundleResponse,
    ProjectStatusTransitionRequest,
    SMART_CATEGORIES,
    SmartAutoGroupResponse,
    SplitCollectionRequest,
)
from backend.app.config import get_settings
from backend.app.security import sanitize_filename_component
from backend.database.session import get_db
from backend.models.entities import (
    BehanceProject,
    BehanceProjectImage,
    BehancePublishLog,
    Collection,
    DownloadedImage,
)
from backend.services.behance_publisher import derive_creative_fields
from backend.services.container import ServiceContainer

router = APIRouter(prefix="/behance", tags=["Behance Portfolio Automation"])


def _serialize_project_summary(p: BehanceProject) -> BehanceProjectSummaryResponse:
    palette = json.loads(p.color_palette_json or "[]")
    active_imgs = [i for i in p.images if i.image and not i.image.is_deleted]
    ts = int(p.updated_at.timestamp()) if p.updated_at else 0
    return BehanceProjectSummaryResponse(
        id=p.id,
        project_uid=p.project_uid,
        slug=p.slug,
        source_collection_id=p.source_collection_id,
        source_collection_name=p.source_collection_name,
        title=p.title,
        category=p.category,
        campaign_name=p.campaign_name,
        brand_or_client=p.brand_or_client,
        visual_theme=p.visual_theme,
        color_palette=palette,
        poster_dimensions_summary=p.poster_dimensions_summary,
        cover_template=p.cover_template,
        cover_url=f"/api/behance/projects/{p.id}/cover/image?v={ts}" if p.cover_relative_path else None,
        status=p.status,
        approved_by_user=p.approved_by_user,
        approved_at=p.approved_at,
        behance_project_url=p.behance_project_url,
        published_at=p.published_at,
        last_export_filename=p.last_export_filename,
        export_download_url=(
            f"/api/behance/projects/{p.id}/export/download"
            if p.last_export_zip_path
            else None
        ),
        last_exported_at=p.last_exported_at,
        image_count=len(active_imgs),
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _serialize_project_detail(p: BehanceProject) -> BehanceProjectDetailResponse:
    summary = _serialize_project_summary(p)
    related = json.loads(p.related_materials_json or "[]")
    sections_raw = json.loads(p.showcase_sections_json or "[]")
    sections = [BehanceShowcaseSection.model_validate(s) for s in sections_raw]
    cover_cfg = json.loads(p.cover_config_json or "{}")
    tags = [t.strip() for t in (p.tags or "").split(",") if t.strip()]

    imgs: List[BehanceProjectImageResponse] = []
    for item in sorted(p.images, key=lambda x: (x.sort_order, x.id)):
        if not item.image or item.image.is_deleted:
            continue
        imgs.append(
            BehanceProjectImageResponse(
                id=item.id,
                sort_order=item.sort_order,
                section_role=item.section_role,
                section_heading=item.section_heading,
                section_caption=item.section_caption,
                image=serialize_image(item.image),
            )
        )

    return BehanceProjectDetailResponse(
        **summary.model_dump(),
        related_materials=related,
        introduction=p.introduction,
        overview=p.overview,
        creative_objectives=p.creative_objectives,
        design_concept=p.design_concept,
        visual_direction=p.visual_direction,
        showcase_sections=sections,
        final_presentation=p.final_presentation,
        conclusion=p.conclusion,
        tags=tags,
        creative_fields=derive_creative_fields(p.category),
        ready_folder_path=(
            f"Behance_Portfolio/Ready_To_Upload/{sanitize_filename_component(p.project_uid, max_length=24)}"
            if p.last_exported_at
            else None
        ),
        cover_config=cover_cfg,
        last_error=p.last_error,
        images=imgs,
    )


def _serialize_log(log: BehancePublishLog) -> BehancePublishLogResponse:
    return BehancePublishLogResponse(
        id=log.id,
        project_id=log.project_id,
        project_title=log.project.title if log.project else None,
        action=log.action,
        status=log.status,
        message=log.message,
        details=json.loads(log.details_json or "{}"),
        created_at=log.created_at,
    )


def _serialize_collection_summary(col: Collection) -> CollectionSummaryResponse:
    active = [it for it in col.items if it.image and not it.image.is_deleted]
    return CollectionSummaryResponse(
        id=col.id,
        name=col.name,
        slug=col.slug,
        description=col.description,
        category=col.category,
        is_suggested=col.is_suggested,
        behance_project_title=col.behance_project_title,
        behance_description_draft=col.behance_description_draft,
        behance_tags=col.behance_tags,
        image_count=len(active),
        cover_image_url=f"/api/gallery/{active[0].image.id}/file" if active else None,
        created_at=col.created_at,
        updated_at=col.updated_at,
    )


# --- Overview & Account Integration ------------------------------------------


@router.get("/overview", response_model=BehancePortfolioOverviewResponse)
def get_behance_overview(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehancePortfolioOverviewResponse:
    """Return Behance Portfolio Hub statistics, account status, and recent activity."""
    account = services.behance_integration.get_status(db)
    projects = (
        db.query(BehanceProject)
        .order_by(BehanceProject.updated_at.desc(), BehanceProject.id.desc())
        .all()
    )

    counts: Dict[str, int] = {st: 0 for st in BEHANCE_PROJECT_STATES}
    for p in projects:
        counts[p.status] = counts.get(p.status, 0) + 1

    posters_in_projects = (
        db.query(func.count(func.distinct(BehanceProjectImage.image_id))).scalar() or 0
    )
    archived_posters = (
        db.query(func.count(DownloadedImage.id))
        .filter(DownloadedImage.is_deleted.is_(False))
        .scalar()
        or 0
    )
    logs = (
        db.query(BehancePublishLog)
        .order_by(BehancePublishLog.created_at.desc(), BehancePublishLog.id.desc())
        .limit(15)
        .all()
    )

    return BehancePortfolioOverviewResponse(
        account=account,
        total_projects=len(projects),
        status_counts=counts,
        total_posters_in_projects=int(posters_in_projects),
        total_archived_posters=int(archived_posters),
        recent_projects=[_serialize_project_summary(p) for p in projects[:8]],
        recent_logs=[_serialize_log(l) for l in logs],
    )


@router.get("/account", response_model=BehanceAccountStatusResponse)
def get_behance_account(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehanceAccountStatusResponse:
    return services.behance_integration.get_status(db)


@router.post("/account", response_model=BehanceAccountStatusResponse)
def connect_behance_account(
    payload: BehanceAccountConnectRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehanceAccountStatusResponse:
    try:
        return services.behance_integration.connect_account(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/account/verify")
async def verify_behance_account(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> dict:
    return await services.behance_integration.verify_profile_and_api(db)


@router.get("/categories")
def list_smart_categories() -> dict:
    return {"categories": SMART_CATEGORIES, "workflow_states": list(BEHANCE_PROJECT_STATES)}


# --- Smart Collections (Auto-Group, Merge, Split) ----------------------------


@router.post("/smart-collections/auto-group", response_model=SmartAutoGroupResponse)
def auto_group_smart_collections(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> SmartAutoGroupResponse:
    """Automatically classify archived Facebook posters into the 8 Smart Collection categories."""
    res = services.behance_ai.auto_group_smart_collections(db)
    return SmartAutoGroupResponse(**res)


@router.post("/smart-collections/merge", response_model=CollectionSummaryResponse)
def merge_collections(
    payload: MergeCollectionsRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> CollectionSummaryResponse:
    try:
        col = services.behance_ai.merge_collections(db, payload)
        return _serialize_collection_summary(col)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/smart-collections/split")
def split_collection(
    payload: SplitCollectionRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> dict:
    try:
        src, new_col = services.behance_ai.split_collection(db, payload)
        return {
            "source_collection": _serialize_collection_summary(src),
            "new_collection": _serialize_collection_summary(new_col),
        }
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- AI Project Builder & Portfolio CRUD -------------------------------------


@router.get("/projects", response_model=List[BehanceProjectSummaryResponse])
def list_behance_projects(
    status: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[BehanceProjectSummaryResponse]:
    q = db.query(BehanceProject)
    if status and status != "all":
        q = q.filter(BehanceProject.status == status)
    if category and category != "all":
        q = q.filter(BehanceProject.category == category)
    if search and search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            (BehanceProject.title.ilike(like))
            | (BehanceProject.campaign_name.ilike(like))
            | (BehanceProject.brand_or_client.ilike(like))
            | (BehanceProject.tags.ilike(like))
        )
    rows = q.order_by(BehanceProject.updated_at.desc(), BehanceProject.id.desc()).all()
    return [_serialize_project_summary(p) for p in rows]


@router.post("/projects/ai-build", response_model=BehanceProjectDetailResponse)
def ai_build_behance_project(
    payload: AIBuildProjectRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehanceProjectDetailResponse:
    """Analyze real posters & captions to build a complete draft Behance project + Retina cover."""
    try:
        project = services.behance_ai.build_project_from_archive(db, payload)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Automatically render initial Retina Behance Cover without distorting artwork
    poster_paths = []
    for link in sorted(project.images, key=lambda x: (x.sort_order, x.id)):
        if link.image and not link.image.is_deleted:
            rel = link.image.original_copy_rel_path or link.image.relative_path
            try:
                p = services.storage.resolve_archive_file(rel)
                if p.exists():
                    poster_paths.append(p)
            except ValueError:
                pass

    if poster_paths:
        palette = json.loads(project.color_palette_json or "[]")
        retina_path, _std_path = services.behance_covers.generate_cover(
            project_slug=project.slug,
            template=project.cover_template,
            headline=project.title,
            subtitle=project.campaign_name or project.category,
            category=project.category,
            palette=palette,
            poster_paths=poster_paths,
        )
        project.cover_relative_path = retina_path.relative_to(
            services.storage.archive_root
        ).as_posix()
        project.cover_config_json = json.dumps(
            {
                "template": project.cover_template,
                "headline": project.title,
                "subtitle": project.campaign_name or project.category,
                "background_style": "jsomtech_navy",
                "show_palette_bar": True,
                "show_brand_badge": True,
            }
        )
        db.commit()
        db.refresh(project)

    return _serialize_project_detail(project)


@router.get("/projects/{project_id}", response_model=BehanceProjectDetailResponse)
def get_behance_project(
    project_id: int, db: Session = Depends(get_db)
) -> BehanceProjectDetailResponse:
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")
    return _serialize_project_detail(project)


@router.patch("/projects/{project_id}", response_model=BehanceProjectDetailResponse)
def update_behance_project(
    project_id: int,
    payload: BehanceProjectUpdateRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehanceProjectDetailResponse:
    """Allow complete manual refinement of title, sections, palette, tags, and poster order."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")

    if payload.title is not None:
        new_title = payload.title.strip()
        img_ids = [i.image_id for i in project.images]
        new_sig = services.behance_ai.compute_dedupe_signature(new_title, img_ids)
        clash = (
            db.query(BehanceProject)
            .filter(
                BehanceProject.dedupe_signature == new_sig,
                BehanceProject.id != project.id,
            )
            .first()
        )
        if clash:
            raise HTTPException(
                status_code=409,
                detail=f"Another Behance project already uses this exact title and poster set ('{clash.title}').",
            )
        project.title = new_title
        project.dedupe_signature = new_sig

    for field in (
        "category",
        "campaign_name",
        "brand_or_client",
        "visual_theme",
        "introduction",
        "overview",
        "creative_objectives",
        "design_concept",
        "visual_direction",
        "final_presentation",
        "conclusion",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(project, field, val)

    if payload.color_palette is not None:
        project.color_palette_json = json.dumps(payload.color_palette)
    if payload.showcase_sections is not None:
        project.showcase_sections_json = json.dumps(
            [s.model_dump() for s in payload.showcase_sections]
        )
    if payload.tags is not None:
        project.tags = ",".join([t.strip() for t in payload.tags if t.strip()])

    if payload.ordered_image_ids is not None:
        link_map = {l.image_id: l for l in project.images}
        idx = 0
        for iid in payload.ordered_image_ids:
            if iid in link_map:
                link_map[iid].sort_order = idx
                idx += 1
        for l in project.images:
            if l.image_id not in payload.ordered_image_ids:
                l.sort_order = idx
                idx += 1

    db.commit()
    db.refresh(project)
    return _serialize_project_detail(project)


@router.delete("/projects/{project_id}")
def delete_behance_project(project_id: int, db: Session = Depends(get_db)) -> dict:
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")
    db.delete(project)
    db.commit()
    return {"deleted": True, "id": project_id}


# --- Cover Designer & Rendered Showcase Plates -------------------------------


@router.post("/projects/{project_id}/cover", response_model=BehanceProjectDetailResponse)
def generate_project_cover(
    project_id: int,
    payload: CoverGenerateRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehanceProjectDetailResponse:
    """Render a custom Retina Behance cover (1616x1264 & 808x632) using undistorted original posters."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")

    links = sorted(project.images, key=lambda x: (x.sort_order, x.id))
    by_img_id = {l.image.id: l.image for l in links if l.image and not l.image.is_deleted}

    chosen_ids = payload.featured_image_ids or list(by_img_id.keys())
    poster_paths = []
    for iid in chosen_ids:
        img = by_img_id.get(iid)
        if not img:
            continue
        rel = img.original_copy_rel_path or img.relative_path
        try:
            p = services.storage.resolve_archive_file(rel)
            if p.exists():
                poster_paths.append(p)
        except ValueError:
            pass

    if not poster_paths:
        raise HTTPException(status_code=400, detail="Project has no poster files on disk for cover generation.")

    palette = json.loads(project.color_palette_json or "[]")
    headline = (payload.headline or project.title).strip()
    subtitle = (payload.subtitle or project.campaign_name or project.category).strip()

    retina_path, _std_path = services.behance_covers.generate_cover(
        project_slug=project.slug,
        template=payload.template,
        headline=headline,
        subtitle=subtitle,
        category=project.category,
        palette=palette,
        poster_paths=poster_paths,
        background_style=payload.background_style,
        show_palette_bar=payload.show_palette_bar,
        show_brand_badge=payload.show_brand_badge,
    )

    project.cover_template = payload.template
    project.cover_relative_path = retina_path.relative_to(services.storage.archive_root).as_posix()
    project.cover_config_json = json.dumps(
        {
            "template": payload.template,
            "headline": headline,
            "subtitle": subtitle,
            "background_style": payload.background_style,
            "featured_image_ids": chosen_ids,
            "show_palette_bar": payload.show_palette_bar,
            "show_brand_badge": payload.show_brand_badge,
        }
    )
    db.add(
        BehancePublishLog(
            project_id=project.id,
            action="cover_generated",
            status="success",
            message=f"Generated Retina 1616×1264 cover using '{payload.template}' template ({payload.background_style}).",
        )
    )
    db.commit()
    db.refresh(project)
    return _serialize_project_detail(project)


@router.get("/projects/{project_id}/cover/image")
def serve_project_cover_image(
    project_id: int,
    size: str = Query(default="retina", pattern="^(retina|standard)$"),
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> FileResponse:
    project = db.get(BehanceProject, project_id)
    if not project or not project.cover_relative_path:
        raise HTTPException(status_code=404, detail="Cover image not generated yet.")
    try:
        path = services.storage.resolve_archive_file(project.cover_relative_path)
        if size == "standard":
            std = path.with_name(path.name.replace("1616x1264", "808x632"))
            if std.exists():
                path = std
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not path.exists():
        raise HTTPException(status_code=404, detail="Cover file missing on disk.")
    return FileResponse(path, media_type="image/jpeg", filename=path.name)


@router.get("/projects/{project_id}/plates/{section_id}")
def serve_showcase_plate(
    project_id: int,
    section_id: str,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> FileResponse:
    """Render and serve a 1400px Behance showcase plate for live mockup/layout preview."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    sections_raw = json.loads(project.showcase_sections_json or "[]")
    matched = next((s for s in sections_raw if s.get("section_id") == section_id), None)
    if not matched:
        raise HTTPException(status_code=404, detail="Showcase section not found.")

    sec = BehanceShowcaseSection.model_validate(matched)
    poster_map = {}
    for link in project.images:
        if link.image and not link.image.is_deleted:
            rel = link.image.original_copy_rel_path or link.image.relative_path
            try:
                p = services.storage.resolve_archive_file(rel)
                if p.exists():
                    poster_map[link.image.id] = p
            except ValueError:
                pass

    sec_paths = [poster_map[iid] for iid in sec.image_ids if iid in poster_map]
    palette = json.loads(project.color_palette_json or "[]")
    plate = services.behance_covers.render_showcase_plate(
        project_slug=project.slug,
        section_id=sec.section_id,
        heading=sec.heading,
        layout=sec.layout,
        narrative=sec.narrative,
        palette=palette,
        poster_paths=sec_paths,
    )
    if not plate or not plate.exists():
        raise HTTPException(status_code=404, detail="Unable to render showcase plate.")
    return FileResponse(plate, media_type="image/jpeg", filename=plate.name)


# --- Publishing Workflow, Approval Gates & Export ----------------------------


@router.post("/projects/{project_id}/status", response_model=BehanceProjectDetailResponse)
def transition_project_status(
    project_id: int,
    payload: ProjectStatusTransitionRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehanceProjectDetailResponse:
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        updated = services.behance_publisher.transition_status(
            db,
            project,
            target_status=payload.target_status,
            explicit_approval=payload.explicit_approval,
            behance_project_url=payload.behance_project_url,
            note=payload.note,
        )
        return _serialize_project_detail(updated)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/projects/{project_id}/publish", response_model=BehancePublishAttemptResponse)
def publish_or_export_project(
    project_id: int,
    payload: BehancePublishAttemptRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehancePublishAttemptResponse:
    """Enforce approval, report official Behance API status honestly, and build ready ZIP package."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        result = services.behance_publisher.attempt_publish(
            db,
            project,
            explicit_approval=payload.explicit_approval,
            auto_export_if_unavailable=payload.auto_export_package_if_api_unavailable,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db.refresh(project)
    return BehancePublishAttemptResponse(
        project=_serialize_project_detail(project),
        direct_api_published=result["direct_api_published"],
        exported_for_manual_upload=result["exported_for_manual_upload"],
        message=result["message"],
        export_download_url=result["export_download_url"],
    )


@router.post("/projects/{project_id}/export", response_model=BehanceProjectDetailResponse)
def export_behance_project_zip(
    project_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> BehanceProjectDetailResponse:
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        services.behance_publisher.export_behance_ready_package(
            db, project, mark_exported_status=True
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.refresh(project)
    return _serialize_project_detail(project)


@router.get("/projects/{project_id}/export/download")
def download_behance_project_zip(
    project_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> FileResponse:
    project = db.get(BehanceProject, project_id)
    if not project or not project.last_export_zip_path:
        raise HTTPException(status_code=404, detail="No exported Behance package found for this project.")
    try:
        zip_path = services.storage.resolve_archive_file(project.last_export_zip_path)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not zip_path.exists():
        raise HTTPException(status_code=404, detail="Exported ZIP file missing on disk.")
    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=project.last_export_filename or zip_path.name,
        headers={
            "Content-Disposition": f'attachment; filename="{project.last_export_filename or zip_path.name}"'
        },
    )


@router.get("/logs", response_model=List[BehancePublishLogResponse])
def list_behance_logs(
    project_id: Optional[int] = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[BehancePublishLogResponse]:
    q = db.query(BehancePublishLog)
    if project_id is not None:
        q = q.filter(BehancePublishLog.project_id == project_id)
    rows = q.order_by(BehancePublishLog.created_at.desc(), BehancePublishLog.id.desc()).limit(limit).all()
    return [_serialize_log(l) for l in rows]


# --- Chrome Behance Upload Assistant (Windows Default Profile) ---------------


@router.get("/chrome/status", response_model=ChromeStatusResponse)
def get_chrome_assistant_status(
    services: ServiceContainer = Depends(get_services),
) -> ChromeStatusResponse:
    """Detect installed Google Chrome on Windows without touching cookies or credentials."""
    info = services.chrome_assistant.get_chrome_status()
    ext_dir = get_settings().repo_root / "chrome-extension"
    return ChromeStatusResponse(
        chrome_detected=info.chrome_detected,
        chrome_path=info.chrome_path,
        platform=info.platform,
        uses_default_profile=info.uses_default_profile,
        target_url=info.target_url,
        extension_folder_path=str(ext_dir) if ext_dir.exists() else None,
        manual_instructions=info.manual_instructions,
    )


@router.post("/chrome/open-extension-folder")
def open_chrome_extension_folder(
    services: ServiceContainer = Depends(get_services),
) -> dict:
    """Open the local chrome-extension/ folder in Windows Explorer for chrome://extensions Load Unpacked."""
    ext_dir = get_settings().repo_root / "chrome-extension"
    try:
        return services.chrome_assistant.open_extension_folder(ext_dir)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/projects/{project_id}/case-study/image")
def serve_seamless_case_study_image(
    project_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> FileResponse:
    """Serve (generating on demand if needed) the 1-file seamless 1400px Behance Case Study image."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")

    safe_uid = sanitize_filename_component(project.project_uid, max_length=24)
    cand = services.storage.behance_layouts_dir / f"{safe_uid}_case_study_1400w.jpg"
    if not cand.exists():
        try:
            services.behance_publisher.prepare_chrome_upload_package(
                db, project, target_status=project.status
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not cand.exists():
        raise HTTPException(status_code=404, detail="Seamless case study image could not be generated.")
    return FileResponse(
        cand,
        media_type="image/jpeg",
        filename=f"01_COMPLETE_CASE_STUDY_{safe_uid}.jpg",
    )


@router.get("/projects/{project_id}/companion-payload")
def get_chrome_companion_payload(
    project_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> dict:
    """Return structured assets & copy for the local JSOMTECH Chrome Extension (no secrets exposed)."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")

    # Ensure seamless case study & plates exist
    safe_uid = sanitize_filename_component(project.project_uid, max_length=24)
    case_study_file = services.storage.behance_layouts_dir / f"{safe_uid}_case_study_1400w.jpg"
    if not case_study_file.exists():
        try:
            services.behance_publisher.prepare_chrome_upload_package(
                db, project, target_status=project.status
            )
        except ValueError:
            pass

    cfg = get_settings()
    base = f"http://{cfg.backend_host}:{cfg.backend_port}"
    tags = [t.strip() for t in (project.tags or "").split(",") if t.strip()]
    sections_raw = json.loads(project.showcase_sections_json or "[]")
    combined_description = "\n\n".join(
        part
        for part in [
            project.introduction,
            f"PROJECT OVERVIEW\n{project.overview}" if project.overview else None,
            f"CREATIVE OBJECTIVES\n{project.creative_objectives}" if project.creative_objectives else None,
            f"DESIGN CONCEPT\n{project.design_concept}" if project.design_concept else None,
            f"VISUAL DIRECTION\n{project.visual_direction}" if project.visual_direction else None,
            f"CONCLUSION\n{project.conclusion}" if project.conclusion else None,
        ]
        if part
    )

    return {
        "project_id": project.id,
        "project_uid": project.project_uid,
        "title": project.title,
        "description": combined_description,
        "category": project.category,
        "creative_fields": derive_creative_fields(project.category),
        "tags": tags,
        "status": project.status,
        "case_study": {
            "filename": f"01_COMPLETE_CASE_STUDY_{safe_uid}.jpg",
            "url": f"{base}/api/behance/projects/{project.id}/case-study/image",
        },
        "cover": {
            "filename": f"cover_{safe_uid}_1616x1264.jpg",
            "url": f"{base}/api/behance/projects/{project.id}/cover/image?size=retina",
        },
        "plates": [
            {
                "section_id": s.get("section_id"),
                "heading": s.get("heading"),
                "filename": f"{idx:02d}_{sanitize_filename_component(str(s.get('section_id') or idx), 24)}_1400w.jpg",
                "url": f"{base}/api/behance/projects/{project.id}/plates/{s.get('section_id')}",
            }
            for idx, s in enumerate(sections_raw, start=1)
        ],
    }


@router.post("/chrome/open-editor", response_model=ChromeOpenResponse)
def open_behance_editor_in_chrome(
    payload: ChromeOpenRequest = ChromeOpenRequest(),
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> ChromeOpenResponse:
    """Open https://www.behance.net/portfolio/editor in the user's normal logged-in Chrome profile."""
    try:
        res = services.chrome_assistant.open_behance_in_chrome(payload.target_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db.add(
        BehancePublishLog(
            project_id=None,
            action="chrome_opened",
            status="success" if res["launched"] else "warning",
            message=f"Chrome Upload Assistant: {res['message']} ({res['url']})",
        )
    )
    db.commit()
    return ChromeOpenResponse(**res)


@router.post("/projects/{project_id}/prepare-upload", response_model=PrepareUploadBundleResponse)
def prepare_project_for_chrome_upload(
    project_id: int,
    payload: PrepareUploadBundleRequest = PrepareUploadBundleRequest(),
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> PrepareUploadBundleResponse:
    """Step 5: Optimize posters, validate images + ZIP, organize drag-and-drop folder, mark ready."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")

    if payload.explicit_approval and not project.approved_by_user:
        project.approved_by_user = True
        project.approved_at = project.approved_at or project.updated_at

    try:
        res = services.behance_publisher.prepare_chrome_upload_package(
            db, project, target_status="ready_for_behance_upload"
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db.refresh(project)
    detail = _serialize_project_detail(project)
    detail.ready_folder_path = res["ready_folder_abs_path"]
    return PrepareUploadBundleResponse(
        project=detail,
        zip_filename=res["zip_filename"],
        zip_size_bytes=res["zip_size_bytes"],
        export_download_url=f"/api/behance/projects/{project.id}/export/download",
        ready_folder_path=res["ready_folder_abs_path"],
        creative_fields=res["creative_fields"],
        plates_count=res["plates_count"],
        posters_count=res["posters_count"],
        validated_images_count=res["validated_images_count"],
        original_total_bytes=res["original_total_bytes"],
        optimized_total_bytes=res["optimized_total_bytes"],
        zip_integrity_ok=res["zip_integrity_ok"],
        seamless_case_study_url=f"/api/behance/projects/{project.id}/case-study/image",
        seamless_case_study_bytes=res.get("seamless_case_study_bytes", 0),
        presentation_order=res["presentation_order"],
    )


@router.post("/projects/{project_id}/open-chrome", response_model=ChromeOpenResponse)
def open_behance_in_chrome_for_project(
    project_id: int,
    payload: ChromeOpenRequest = ChromeOpenRequest(),
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> ChromeOpenResponse:
    """Step 6: Open Behance Editor in user's default Chrome profile and set status to Upload in progress."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")

    target = payload.target_url
    if target.rstrip("/") == "https://www.behance.net/portfolio/editor":
        target = f"https://www.behance.net/portfolio/editor#jsomtech_project={project.id}"

    try:
        res = services.chrome_assistant.open_behance_in_chrome(target)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if project.status != "published":
        project.status = "upload_in_progress"

    db.add(
        BehancePublishLog(
            project_id=project.id,
            action="chrome_upload_started",
            status="success" if res["launched"] else "warning",
            message=(
                f"Opened {res['url']} in normal Google Chrome profile for '{project.title}'. "
                f"Status updated to 'upload_in_progress'."
            ),
        )
    )
    db.commit()
    db.refresh(project)
    return ChromeOpenResponse(**res, project=_serialize_project_detail(project))


@router.post("/projects/{project_id}/open-export-folder")
def open_project_export_folder(
    project_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> dict:
    """Open the organized drag-and-drop Behance export folder directly in Windows File Explorer."""
    project = db.get(BehanceProject, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Behance project not found.")

    ready_rel = services.behance_publisher.get_ready_folder_rel_path(project)
    try:
        return services.chrome_assistant.open_export_folder(ready_rel)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
