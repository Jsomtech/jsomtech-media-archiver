"""Application Settings, local storage overview, and sanitized log viewer routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.deps import get_services
from backend.app.config import get_settings
from backend.app.schemas import (
    AppSettingsUpdateRequest,
    SettingsOverviewResponse,
    StorageDirectoryStats,
)
from backend.app.security import validate_graph_api_version
from backend.database.session import get_db
from backend.models.entities import AppSettings
from backend.services.container import ServiceContainer

router = APIRouter(prefix="/settings", tags=["Settings"])

NON_SECRET_KEYS = {
    "meta_graph_api_version",
    "download_timeout_seconds",
    "download_max_retries",
    "api_request_delay_seconds",
    "fetch_high_res_photos",
    "posts_endpoint",
}


@router.get("", response_model=SettingsOverviewResponse)
def get_settings_overview(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> SettingsOverviewResponse:
    """Return non-secret application settings, archive disk usage, and sanitized logs."""
    cfg = get_settings()
    rows = (
        db.query(AppSettings)
        .filter(AppSettings.is_secret.is_(False), AppSettings.key.in_(NON_SECRET_KEYS))
        .all()
    )
    settings_map = {r.key: r.value for r in rows}
    creds = services.credentials.resolve(db)
    settings_map["meta_graph_api_version"] = creds.graph_api_version

    dirs = [StorageDirectoryStats(**d) for d in services.storage.get_directory_stats()]
    logs = services.storage.read_recent_logs(max_lines=100)

    return SettingsOverviewResponse(
        settings=settings_map,
        archive_root=str(services.storage.archive_root),
        database_path=str(cfg.db_file),
        directories=dirs,
        recent_logs=logs,
    )


@router.patch("", response_model=SettingsOverviewResponse)
def update_app_settings(
    payload: AppSettingsUpdateRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> SettingsOverviewResponse:
    """Update non-secret runtime settings."""
    updates = {}
    if payload.meta_graph_api_version is not None:
        try:
            updates["meta_graph_api_version"] = validate_graph_api_version(
                payload.meta_graph_api_version
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if payload.download_timeout_seconds is not None:
        updates["download_timeout_seconds"] = str(payload.download_timeout_seconds)
    if payload.download_max_retries is not None:
        updates["download_max_retries"] = str(payload.download_max_retries)
    if payload.api_request_delay_seconds is not None:
        updates["api_request_delay_seconds"] = str(payload.api_request_delay_seconds)
    if payload.fetch_high_res_photos is not None:
        updates["fetch_high_res_photos"] = "true" if payload.fetch_high_res_photos else "false"
    if payload.posts_endpoint is not None:
        updates["posts_endpoint"] = payload.posts_endpoint

    for key, val in updates.items():
        row = db.query(AppSettings).filter(AppSettings.key == key).first()
        if row:
            row.value = val
        else:
            db.add(AppSettings(key=key, value=val, is_secret=False))
    db.commit()

    return get_settings_overview(db=db, services=services)
