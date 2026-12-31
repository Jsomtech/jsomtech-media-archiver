"""Meta Graph API connection, credential management, and Page discovery routes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.deps import get_services
from backend.app.schemas import (
    ConnectionConfigStatus,
    ConnectionTestResponse,
    CredentialsUpdateRequest,
    DiscoveredPageItem,
    PageProfileInfo,
    SelectDiscoveredPageRequest,
)
from backend.database.session import get_db
from backend.models.entities import FacebookAccount, FacebookPage
from backend.services.container import ServiceContainer
from backend.services.meta_api import MetaAPIError, MetaGraphAPIClient

router = APIRouter(prefix="/connection", tags=["Meta Connection"])


@router.get("/status", response_model=ConnectionConfigStatus)
def get_connection_status(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> ConnectionConfigStatus:
    """Return masked configuration status (never leaks tokens or app secret)."""
    return services.credentials.get_public_status(db)


@router.get("/page", response_model=PageProfileInfo | None)
def get_stored_page_profile(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> PageProfileInfo | None:
    """Return last persisted Facebook Page metadata from SQLite."""
    creds = services.credentials.resolve(db)
    page = None
    if creds.page_id:
        page = db.query(FacebookPage).filter(FacebookPage.page_id == creds.page_id).first()
    if not page:
        page = db.query(FacebookPage).order_by(FacebookPage.updated_at.desc()).first()
    if not page:
        return None
    return PageProfileInfo(
        page_id=page.page_id,
        name=page.name,
        username=page.username,
        category=page.category,
        about=page.about,
        link=page.link,
        picture_url=page.picture_url,
        fan_count=page.fan_count,
        followers_count=page.followers_count,
        last_synced_at=page.last_synced_at,
    )


@router.post("/credentials", response_model=ConnectionConfigStatus)
def update_credentials(
    payload: CredentialsUpdateRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> ConnectionConfigStatus:
    """Save Meta App, User Token, Page ID, Page Token, and Graph API version encrypted on backend."""
    try:
        return services.credentials.save_credentials(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/test", response_model=ConnectionTestResponse)
async def test_meta_connection(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> ConnectionTestResponse:
    """Validate User Token & Page Token against the real official Meta Graph API."""
    creds = services.credentials.resolve(db)
    client = MetaGraphAPIClient(
        graph_api_version=creds.graph_api_version,
        app_secret=creds.app_secret,
    )
    result = await client.test_connection(creds)

    # Persist latest validation metadata safely to FacebookAccount / FacebookPage tables
    now = datetime.now(timezone.utc)
    account = db.query(FacebookAccount).first()
    if not account and (creds.app_id or creds.user_access_token):
        account = FacebookAccount(app_id=creds.app_id or None)
        db.add(account)
        db.flush()

    if account:
        account.app_id = creds.app_id or account.app_id
        account.user_fb_id = result.user_token.owner_id or account.user_fb_id
        account.user_name = result.user_token.owner_name or account.user_name
        account.token_status = (
            "valid"
            if result.user_token.valid
            else ("unconfigured" if not result.user_token.configured else "invalid")
        )
        account.token_type = result.user_token.token_type
        account.token_expires_at = result.user_token.expires_at
        account.granted_scopes = json.dumps(result.user_token.granted_scopes)
        account.last_validated_at = now
        account.last_error = None if result.user_token.valid else result.user_token.message

    if result.page_profile and result.page_profile.page_id:
        pid = result.page_profile.page_id
        page = db.query(FacebookPage).filter(FacebookPage.page_id == pid).first()
        if not page:
            page = FacebookPage(
                account_id=account.id if account else None,
                page_id=pid,
            )
            db.add(page)
        page.name = result.page_profile.name
        page.username = result.page_profile.username
        page.category = result.page_profile.category
        page.about = result.page_profile.about
        page.link = result.page_profile.link
        page.picture_url = result.page_profile.picture_url
        page.fan_count = result.page_profile.fan_count
        page.followers_count = result.page_profile.followers_count
        page.token_status = "valid" if result.page_token.valid else "invalid"
        page.token_expires_at = result.page_token.expires_at
        page.granted_scopes = json.dumps(result.page_token.granted_scopes)
        page.api_coverage_note = " ".join(result.api_coverage_notes)

        # Auto-populate page_id in settings if user only provided page_access_token
        if not creds.page_id and pid:
            services.credentials.save_credentials(
                db, CredentialsUpdateRequest(meta_page_id=pid)
            )
    elif creds.page_id:
        page = db.query(FacebookPage).filter(FacebookPage.page_id == creds.page_id).first()
        if page:
            page.token_status = "invalid" if result.page_token.configured else "unconfigured"

    db.commit()
    return result


@router.get("/discover-pages", response_model=List[DiscoveredPageItem])
async def discover_managed_pages(
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> List[DiscoveredPageItem]:
    """Use configured User Access Token on backend to list managed Facebook Pages (never returns tokens)."""
    creds = services.credentials.resolve(db)
    if not creds.user_access_token:
        raise HTTPException(
            status_code=400,
            detail="Configure a Meta User Access Token first to discover your managed Facebook Pages.",
        )

    client = MetaGraphAPIClient(
        graph_api_version=creds.graph_api_version,
        app_secret=creds.app_secret,
    )
    try:
        pages = await client.discover_managed_pages(creds.user_access_token)
    except MetaAPIError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc

    return [
        DiscoveredPageItem(
            page_id=p["page_id"],
            name=p["name"],
            category=p.get("category"),
            link=p.get("link"),
            picture_url=p.get("picture_url"),
            fan_count=p.get("fan_count"),
            followers_count=p.get("followers_count"),
            has_page_token=bool(p.get("access_token")),
        )
        for p in pages
    ]


@router.post("/select-page", response_model=ConnectionConfigStatus)
async def select_discovered_page(
    payload: SelectDiscoveredPageRequest,
    db: Session = Depends(get_db),
    services: ServiceContainer = Depends(get_services),
) -> ConnectionConfigStatus:
    """Resolve and securely save the Page Access Token for a discovered Page entirely on the backend."""
    creds = services.credentials.resolve(db)
    if not creds.user_access_token:
        raise HTTPException(status_code=400, detail="User Access Token is required.")

    client = MetaGraphAPIClient(
        graph_api_version=creds.graph_api_version,
        app_secret=creds.app_secret,
    )
    try:
        pages = await client.discover_managed_pages(creds.user_access_token)
    except MetaAPIError as exc:
        raise HTTPException(status_code=502, detail=exc.message) from exc

    matched = next((p for p in pages if p["page_id"] == payload.page_id), None)
    if not matched:
        raise HTTPException(status_code=404, detail="Selected Page was not found in /me/accounts.")
    if not matched.get("access_token"):
        raise HTTPException(
            status_code=400,
            detail="Meta did not return a Page Access Token for this Page. Check pages_show_list permission.",
        )

    _page, status = services.credentials.save_discovered_page_credentials(
        db,
        page_id=matched["page_id"],
        page_access_token=matched["access_token"],
        page_meta=matched,
    )
    return status
