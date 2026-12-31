"""Official Behance integration layer (strictly separated from Facebook integration).

Verifies honest Adobe/Behance API capabilities, links the user's Behance profile,
and stores any optional future API credentials encrypted on the backend only.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from typing import List, Optional
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.schemas_behance import (
    BehanceAccountConnectRequest,
    BehanceAccountStatusResponse,
    BehanceCapabilityItem,
)
from backend.app.security import SecretVault, mask_secret
from backend.models.entities import BehanceAccount, BehancePublishLog

OFFICIAL_API_NOTICE = (
    "Adobe permanently retired the legacy public Behance REST API and closed self-serve "
    "developer registration (behance.net/dev). Direct third-party OAuth and programmatic project "
    "publishing to Behance are NOT officially supported by Adobe. JSOMTECH MEDIA ARCHIVE therefore "
    "never simulates API publishing; instead, it automates portfolio assembly, Retina cover design, "
    "1400px showcase plates, and complete Behance-ready ZIP packages for fast manual upload."
)

BEHANCE_CAPABILITY_MATRIX: List[BehanceCapabilityItem] = [
    BehanceCapabilityItem(
        feature="Direct Project Creation & Publishing via API",
        supported_via_official_api=False,
        mode="manual_upload_required",
        explanation=(
            "Unavailable: Adobe retired the public Behance REST API and does not provide a public "
            "write/publish endpoint for third-party applications."
        ),
    ),
    BehanceCapabilityItem(
        feature="Behance OAuth Login / Write Tokens",
        supported_via_official_api=False,
        mode="manual_upload_required",
        explanation=(
            "Unavailable: Legacy Behance OAuth for external apps was sunset along with the public API."
        ),
    ),
    BehanceCapabilityItem(
        feature="Public Behance Profile Linking & URL Verification",
        supported_via_official_api=True,
        mode="automated_local",
        explanation=(
            "Supported: Link your official https://www.behance.net/<username> profile and verify "
            "published project URLs cleanly."
        ),
    ),
    BehanceCapabilityItem(
        feature="AI Poster Analysis, Palette Extraction & Copy Builder",
        supported_via_official_api=True,
        mode="automated_local",
        explanation=(
            "Fully Automated Locally: Extracts real HEX palettes via Pillow, classifies Smart Collections, "
            "and generates verified 10-section Behance case studies."
        ),
    ),
    BehanceCapabilityItem(
        feature="Retina Cover Designer (1616×1264 & 808×632) & 1400px Plates",
        supported_via_official_api=True,
        mode="automated_local",
        explanation=(
            "Fully Automated Locally: Generates Behance-spec covers and agency presentation boards "
            "while preserving original poster artwork without distortion."
        ),
    ),
    BehanceCapabilityItem(
        feature="Complete Behance-Ready Export ZIP & Upload Workflow",
        supported_via_official_api=True,
        mode="automated_local",
        explanation=(
            "Fully Automated Locally: Exports ordered posters, covers, showcase plates, copy-paste "
            "descriptions, tags, presentation order JSON, and step-by-step upload README."
        ),
    ),
]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_behance_profile(
    username: Optional[str], profile_url: Optional[str]
) -> tuple[Optional[str], Optional[str]]:
    """Validate and normalize a public https://www.behance.net/<username> URL."""
    clean_user = (username or "").strip().lstrip("@").strip("/")
    clean_url = (profile_url or "").strip()

    if clean_url:
        parsed = urlparse(clean_url)
        if parsed.scheme.lower() not in {"https", "http"}:
            raise ValueError("Behance profile URL must start with https://")
        host = (parsed.hostname or "").lower()
        if host not in {"behance.net", "www.behance.net"}:
            raise ValueError("Profile URL must belong to behance.net (e.g. https://www.behance.net/jsomtech).")
        path_parts = [p for p in parsed.path.split("/") if p]
        if path_parts and not clean_user:
            clean_user = path_parts[0]
        clean_url = f"https://www.behance.net/{clean_user}" if clean_user else "https://www.behance.net/"
    elif clean_user:
        if not re.fullmatch(r"[A-Za-z0-9._-]{2,64}", clean_user):
            raise ValueError("Invalid Behance username format.")
        clean_url = f"https://www.behance.net/{clean_user}"

    return (clean_user or None), (clean_url or None)


def validate_behance_project_url(url: str) -> str:
    """Validate a published Behance project gallery URL."""
    clean = (url or "").strip()
    parsed = urlparse(clean)
    if parsed.scheme.lower() != "https":
        raise ValueError("Published Behance project URL must use https://")
    host = (parsed.hostname or "").lower()
    if host not in {"behance.net", "www.behance.net", "be.net"}:
        raise ValueError("Published project URL must be a valid behance.net or be.net link.")
    return clean


class BehanceIntegrationService:
    """Manages Behance profile connection, capability reporting, and encrypted token storage."""

    def __init__(self, vault: Optional[SecretVault] = None) -> None:
        settings = get_settings()
        self.vault = vault or SecretVault(settings.secret_key_file)

    def _get_or_create_account(self, db: Session) -> BehanceAccount:
        acct = db.query(BehanceAccount).first()
        if not acct:
            env_user = os.getenv("BEHANCE_USERNAME", "").strip() or None
            env_url = os.getenv("BEHANCE_PROFILE_URL", "").strip() or None
            env_token = os.getenv("BEHANCE_API_TOKEN", "").strip()
            if env_user or env_url:
                try:
                    env_user, env_url = normalize_behance_profile(env_user, env_url)
                except ValueError:
                    pass
            acct = BehanceAccount(
                username=env_user,
                display_name="JSOMTECH" if env_user else None,
                profile_url=env_url,
                api_mode="manual_export",
                connection_status="profile_linked" if env_url else "not_connected",
                encrypted_api_token=self.vault.encrypt(env_token) if env_token else None,
                capability_summary_json=json.dumps(
                    [c.model_dump() for c in BEHANCE_CAPABILITY_MATRIX]
                ),
            )
            db.add(acct)
            db.commit()
            db.refresh(acct)
        return acct

    def get_status(self, db: Session) -> BehanceAccountStatusResponse:
        acct = self._get_or_create_account(db)
        raw_tok = self.vault.decrypt(acct.encrypted_api_token) if acct.encrypted_api_token else ""
        if not raw_tok:
            raw_tok = os.getenv("BEHANCE_API_TOKEN", "").strip()

        return BehanceAccountStatusResponse(
            connected=bool(acct.profile_url),
            username=acct.username,
            display_name=acct.display_name,
            profile_url=acct.profile_url,
            api_mode=acct.api_mode,
            connection_status=acct.connection_status,
            has_optional_api_token=bool(raw_tok),
            masked_api_token=mask_secret(raw_tok) if raw_tok else "",
            direct_api_publishing_supported=False,
            official_api_notice=OFFICIAL_API_NOTICE,
            capabilities=BEHANCE_CAPABILITY_MATRIX,
            last_checked_at=acct.last_checked_at,
        )

    def connect_account(
        self, db: Session, payload: BehanceAccountConnectRequest
    ) -> BehanceAccountStatusResponse:
        """Link Behance profile URL and optionally save backend-only encrypted API token."""
        acct = self._get_or_create_account(db)
        norm_user, norm_url = normalize_behance_profile(payload.username, payload.profile_url)

        if norm_user is not None:
            acct.username = norm_user
        if norm_url is not None:
            acct.profile_url = norm_url
        if payload.display_name is not None:
            acct.display_name = payload.display_name.strip() or None

        if payload.clear_api_token:
            acct.encrypted_api_token = None
        elif payload.api_token and payload.api_token.strip():
            acct.encrypted_api_token = self.vault.encrypt(payload.api_token.strip())

        acct.api_mode = "manual_export"
        acct.connection_status = "profile_linked" if acct.profile_url else "not_connected"
        acct.last_checked_at = utcnow()

        db.add(
            BehancePublishLog(
                project_id=None,
                action="account_updated",
                status="success",
                message=(
                    f"Linked Behance profile {acct.profile_url} (Mode: Behance-Ready Manual Export; "
                    f"direct public Behance publishing API is retired by Adobe)."
                    if acct.profile_url
                    else "Updated Behance integration settings."
                ),
            )
        )
        db.commit()
        db.refresh(acct)
        return self.get_status(db)

    async def verify_profile_and_api(self, db: Session) -> dict:
        """Check live Behance profile reachability and return honest official API capability status."""
        acct = self._get_or_create_account(db)
        profile_reachable = False
        profile_http_status: Optional[int] = None
        check_note = "No Behance profile URL configured yet."

        if acct.profile_url:
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(12.0),
                    follow_redirects=True,
                    headers={"User-Agent": "JSOMTECH-Media-Archive/1.0"},
                ) as client:
                    resp = await client.head(acct.profile_url)
                    if resp.status_code == 405:
                        resp = await client.get(acct.profile_url)
                    profile_http_status = resp.status_code
                    profile_reachable = resp.status_code < 400
                    if profile_reachable:
                        check_note = f"Behance profile reachable (HTTP {resp.status_code})."
                    else:
                        check_note = (
                            f"Behance returned HTTP {resp.status_code} for {acct.profile_url} "
                            "(Note: Behance may throttle automated HEAD/GET checks; verify URL in browser)."
                        )
            except httpx.HTTPError as exc:
                check_note = f"Could not verify profile URL remotely: {exc}"

        acct.last_checked_at = utcnow()
        db.add(
            BehancePublishLog(
                project_id=None,
                action="api_capability_check",
                status="info",
                message=f"Checked Behance integration: {check_note} Direct API publishing: unsupported by Adobe.",
            )
        )
        db.commit()

        return {
            "account": self.get_status(db).model_dump(),
            "profile_reachable": profile_reachable,
            "profile_http_status": profile_http_status,
            "profile_check_note": check_note,
            "direct_api_publishing_supported": False,
            "official_api_notice": OFFICIAL_API_NOTICE,
        }
