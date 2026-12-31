"""Collections & Behance Portfolio Preparation API."""

from __future__ import annotations

import re
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.api.deps import get_services, serialize_image
from backend.app.schemas import (
    CollectionAddImagesRequest,
    CollectionCreateRequest,
    CollectionDetailResponse,
    CollectionImageItemResponse,
    CollectionReorderRequest,
    CollectionSummaryResponse,
    CollectionUpdateRequest,
    ExportJobResponse,
)
from backend.database.session import get_db
from backend.models.entities import Collection, CollectionImage, DownloadedImage
from backend.services.container import ServiceContainer
from backend.services.export_service import generate_behance_portfolio_document

router = APIRouter(prefix="/collections", tags=["Collections & Behance Preparation"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "collection"


def _serialize_summary(col: Collection) -> CollectionSummaryResponse:
    active_items = [
        it for it in col.items if it.image is not None and not it.image.is_deleted
    ]
    cover = f"/api/gallery/{active_items[0].image.id}/file" if active_items else None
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
        image_count=len(active_items),
        cover_image_url=cover,
        created_at=col.created_at,
        updated_at=col.updated_at,
    )


def _serialize_detail(col: Collection) -> CollectionDetailResponse:
    summary = _serialize_summary(col)
    items: List[CollectionImageItemResponse] = []
    for it in sorted(col.items, key=lambda x: (x.sort_order, x.id)):
        if not it.image or it.image.is_deleted:
            continue
        items.append(
            CollectionImageItemResponse(
                id=it.id,
                sort_order=it.sort_order,
                caption_override=it.caption_override,
                added_at=it.added_at,
                image=serialize_image(it.image),
            )
        )
    return CollectionDetailResponse(**summary.model_dump(), items=items)


@router.get("", response_model=List[CollectionSummaryResponse])
def list_collections(db: Session = Depends(get_db)) -> List[CollectionSummaryResponse]:
    cols = (
        db.query(Collection)
        .order_by(Collection.is_suggested.desc(), Collection.name.asc())
        .all()
    )
    return [_serialize_summary(c) for c in cols]


@router.post("", response_model=CollectionDetailResponse)
def create_collection(
    payload: CollectionCreateRequest, db: Session = Depends(get_db)
) -> CollectionDetailResponse:
    slug = _slugify(payload.name)
    if (
        db.query(Collection)
        .filter((Collection.name == payload.name.strip()) | (Collection.slug == slug))
        .first()
    ):
        raise HTTPException(
            status_code=409, detail="A collection with this name already exists."
        )

    title = payload.behance_project_title or f"JSOMTECH — {payload.name.strip()}"
    draft = payload.behance_description_draft or (
        f"Curated visual designs by JSOMTECH – Digital Solutions & Technology Innovation "
        f"for {payload.name.strip()}.\n\nWebsite: https://jsomtech.com\n"
        f"Facebook: https://www.facebook.com/Jsomtech"
    )
    col = Collection(
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
        category=payload.category,
        is_suggested=False,
        behance_project_title=title,
        behance_description_draft=draft,
        behance_tags=payload.behance_tags or "Graphic Design,Poster Design,Branding,JSOMTECH",
    )
    db.add(col)
    db.commit()
    db.refresh(col)
    return _serialize_detail(col)


@router.get("/{collection_id}", response_model=CollectionDetailResponse)
def get_collection(
    collection_id: int, db: Session = Depends(get_db)
) -> CollectionDetailResponse:
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return _serialize_detail(col)


@router.patch("/{collection_id}", response_model=CollectionDetailResponse)
def update_collection(
    collection_id: int,
    payload: CollectionUpdateRequest,
    db: Session = Depends(get_db),
) -> CollectionDetailResponse:
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")

    if payload.name is not None:
        col.name = payload.name.strip()
        col.slug = _slugify(col.name)
    if payload.description is not None:
        col.description = payload.description
    if payload.category is not None:
        col.category = payload.category
    if payload.behance_project_title is not None:
        col.behance_project_title = payload.behance_project_title
    if payload.behance_description_draft is not None:
        col.behance_description_draft = payload.behance_description_draft
    if payload.behance_tags is not None:
        col.behance_tags = payload.behance_tags

    db.commit()
    db.refresh(col)
    return _serialize_detail(col)


@router.delete("/{collection_id}")
def delete_collection(collection_id: int, db: Session = Depends(get_db)) -> dict:
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    db.delete(col)
    db.commit()
    return {"deleted": True, "id": collection_id}


@router.post("/{collection_id}/images", response_model=CollectionDetailResponse)
def add_images_to_collection(
    collection_id: int,
    payload: CollectionAddImagesRequest,
    db: Session = Depends(get_db),
) -> CollectionDetailResponse:
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")

    max_order = (
        db.query(func.coalesce(func.max(CollectionImage.sort_order), -1))
        .filter(CollectionImage.collection_id == collection_id)
        .scalar()
        or -1
    )

    existing_ids = {
        r[0]
        for r in db.query(CollectionImage.image_id)
        .filter(CollectionImage.collection_id == collection_id)
        .all()
    }

    valid_images = (
        db.query(DownloadedImage)
        .filter(
            DownloadedImage.id.in_(payload.image_ids),
            DownloadedImage.is_deleted.is_(False),
        )
        .all()
    )
    order_cursor = int(max_order) + 1
    for img in valid_images:
        if img.id in existing_ids:
            continue
        db.add(
            CollectionImage(
                collection_id=collection_id,
                image_id=img.id,
                sort_order=order_cursor,
            )
        )
        order_cursor += 1

    db.commit()
    db.refresh(col)
    return _serialize_detail(col)


@router.delete("/{collection_id}/images/{image_id}", response_model=CollectionDetailResponse)
def remove_image_from_collection(
    collection_id: int, image_id: int, db: Session = Depends(get_db)
) -> CollectionDetailResponse:
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    link = (
        db.query(CollectionImage)
        .filter(
            CollectionImage.collection_id == collection_id,
            CollectionImage.image_id == image_id,
        )
        .first()
    )
    if link:
        db.delete(link)
        db.commit()
    db.refresh(col)
    return _serialize_detail(col)


@router.put("/{collection_id}/reorder", response_model=CollectionDetailResponse)
def reorder_collection_images(
    collection_id: int,
    payload: CollectionReorderRequest,
    db: Session = Depends(get_db),
) -> CollectionDetailResponse:
    """Manually sort posters in the Behance portfolio presentation order."""
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")

    links = (
        db.query(CollectionImage)
        .filter(CollectionImage.collection_id == collection_id)
        .all()
    )
    link_by_img = {l.image_id: l for l in links}

    order_idx = 0
    for img_id in payload.ordered_image_ids:
        if img_id in link_by_img:
            link_by_img[img_id].sort_order = order_idx
            order_idx += 1
    # Preserve any unmentioned items at the tail
    for l in links:
        if l.image_id not in payload.ordered_image_ids:
            l.sort_order = order_idx
            order_idx += 1

    db.commit()
    db.refresh(col)
    return _serialize_detail(col)


@router.post("/{collection_id}/generate-draft", response_model=CollectionDetailResponse)
def generate_behance_draft(
    collection_id: int, db: Session = Depends(get_db)
) -> CollectionDetailResponse:
    """Auto-generate a polished Behance project title and description draft from selected posters."""
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")

    active_items = [
        it
        for it in sorted(col.items, key=lambda x: (x.sort_order, x.id))
        if it.image and not it.image.is_deleted
    ]
    years = sorted(
        {it.image.publication_year for it in active_items if it.image.publication_year}
    )
    year_span = (
        f"{years[0]}–{years[-1]}"
        if len(years) > 1
        else (str(years[0]) if years else "2026")
    )
    formats = sorted({it.image.image_format for it in active_items})

    col.behance_project_title = f"{col.name} — JSOMTECH Visual Showcase ({year_span})"
    col.behance_description_draft = (
        f"Project Overview\n"
        f"----------------\n"
        f"{col.description or 'A curated creative showcase crafted by JSOMTECH – Digital Solutions & Technology Innovation.'}\n\n"
        f"Archive Highlights\n"
        f"------------------\n"
        f"• Curated Designs: {len(active_items)} original full-resolution poster(s)\n"
        f"• Creative Period: {year_span}\n"
        f"• Asset Formats: {', '.join(formats) if formats else 'Original Digital Graphics'}\n"
        f"• Creative Category: {col.category}\n\n"
        f"About JSOMTECH\n"
        f"--------------\n"
        f"JSOMTECH – Digital Solutions & Technology Innovation.\n"
        f"Website: https://jsomtech.com\n"
        f"Facebook: https://www.facebook.com/Jsomtech"
    )
    db.commit()
    db.refresh(col)
    return _serialize_detail(col)


@router.get("/{collection_id}/document", response_class=PlainTextResponse)
def get_behance_metadata_document(
    collection_id: int, db: Session = Depends(get_db)
) -> PlainTextResponse:
    """Return the Behance portfolio metadata Markdown document for manual upload prep."""
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    items = (
        db.query(CollectionImage)
        .filter(CollectionImage.collection_id == collection_id)
        .order_by(CollectionImage.sort_order.asc(), CollectionImage.id.asc())
        .all()
    )
    active_items = [it for it in items if it.image and not it.image.is_deleted]
    md = generate_behance_portfolio_document(col, active_items)
    return PlainTextResponse(
        md,
        headers={
            "Content-Disposition": f'attachment; filename="{col.slug}_BEHANCE_BRIEF.md"'
        },
    )


@router.post("/{collection_id}/export-zip", response_model=ExportJobResponse)
async def export_collection_behance_zip(
    collection_id: int,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> ExportJobResponse:
    """Create a Behance Portfolio ZIP with original ordered posters + brief + CSV metadata."""
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    try:
        job = services.exports.create_export_job(
            db,
            export_type="behance_portfolio",
            collection_id=collection_id,
            run_in_background=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ExportJobResponse(
        id=job.id,
        export_uid=job.export_uid,
        export_type=job.export_type,
        status=job.status,
        total_files=job.total_files,
        processed_files=job.processed_files,
        progress_percent=job.progress_percent,
        output_filename=job.output_filename,
        file_size=job.file_size,
        error_message=job.error_message,
        download_url=f"/api/exports/{job.id}/download" if job.status == "completed" else None,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )
