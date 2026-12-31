"""Backend-only Meta credential store combining .env defaults and encrypted SQLite storage."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.schemas import (
    ConnectionConfigStatus,
    CredentialSlotStatus,
    CredentialsUpdateRequest,
)
from backend.app.security import SecretVault, mask_secret, validate_graph_api_version
from backend.models.entities import AppSettings, FacebookAccount, FacebookPage

CREDENTIAL_KEYS = {
    "meta_app_id": False,
    "meta_app_secret": True,
    "meta_user_access_token": True,
    "meta_page_id": False,
    "meta_page_access_token": True,
    "meta_graph_api_version": False,
}


@dataclass
class ResolvedMetaCredentials:
    app_id: str
    app_secret: str
    user_access_token: str
    page_id: str
    page_access_token: str
    graph_api_version: str
    sources: Dict[str, str]


class CredentialService:
    """Reads and securely persists Meta credentials without ever exposing secrets to clients."""

    def __init__(self, vault: Optional[SecretVault] = None) -> None:
        settings = get_settings()
        self.vault = vault or SecretVault(settings.secret_key_file)

    def _get_db_value(self, db: Session, key: str, is_secret: bool) -> Optional[str]:
        row = db.query(AppSettings).filter(AppSettings.key == key).first()
        if not row or not row.value:
            return None
        if is_secret:
            return self.vault.decrypt(row.value) or None
        return row.value.strip() or None

    def _set_db_value(
        self, db: Session, key: str, value: Optional[str], is_secret: bool, description: str
    ) -> None:
        row = db.query(AppSettings).filter(AppSettings.key == key).first()
        stored = self.vault.encrypt(value.strip()) if (is_secret and value and value.strip()) else (value.strip() if value else "")
        if row:
            row.value = stored
            row.is_secret = is_secret
        else:
            db.add(AppSettings(key=key, value=stored, is_secret=is_secret, description=description))

    def resolve(self, db: Session) -> ResolvedMetaCredentials:
        """Resolve effective credentials: encrypted DB override takes precedence over .env defaults."""
        settings = get_settings()
        env_map = {
            "meta_app_id": settings.meta_app_id.strip(),
            "meta_app_secret": settings.meta_app_secret.strip(),
            "meta_user_access_token": settings.meta_user_access_token.strip(),
            "meta_page_id": settings.meta_page_id.strip(),
            "meta_page_access_token": settings.meta_page_access_token.strip(),
            "meta_graph_api_version": (settings.meta_graph_api_version or "").strip(),
        }

        values: Dict[str, str] = {}
        sources: Dict[str, str] = {}

        for key, is_secret in CREDENTIAL_KEYS.items():
            db_val = self._get_db_value(db, key, is_secret)
            if db_val:
                values[key] = db_val
                sources[key] = "database"
            elif env_map[key]:
                values[key] = env_map[key]
                sources[key] = "environment"
            else:
                values[key] = ""
                sources[key] = "none"

        version = values["meta_graph_api_version"] or settings.effective_graph_api_version
        if not version.startswith("v"):
            version = f"v{version}"

        return ResolvedMetaCredentials(
            app_id=values["meta_app_id"],
            app_secret=values["meta_app_secret"],
            user_access_token=values["meta_user_access_token"],
            page_id=values["meta_page_id"],
            page_access_token=values["meta_page_access_token"],
            graph_api_version=version,
            sources=sources,
        )

    def get_public_status(self, db: Session) -> ConnectionConfigStatus:
        """Return safe credential status for UI display (never includes raw secrets)."""
        creds = self.resolve(db)
        settings = get_settings()

        def slot(val: str, key: str, is_secret: bool) -> CredentialSlotStatus:
            return CredentialSlotStatus(
                configured=bool(val),
                source=creds.sources.get(key, "none"),
                masked=mask_secret(val) if is_secret else val,
            )

        return ConnectionConfigStatus(
            app_id=slot(creds.app_id, "meta_app_id", False),
            app_secret=slot(creds.app_secret, "meta_app_secret", True),
            user_access_token=slot(creds.user_access_token, "meta_user_access_token", True),
            page_id=slot(creds.page_id, "meta_page_id", False),
            page_access_token=slot(creds.page_access_token, "meta_page_access_token", True),
            graph_api_version=creds.graph_api_version,
            is_ready_for_download=bool(creds.page_access_token and creds.page_id),
            facebook_page_url=settings.facebook_page_url,
        )

    def save_credentials(
        self, db: Session, payload: CredentialsUpdateRequest
    ) -> ConnectionConfigStatus:
        """Validate and encrypt updated Meta credentials in SQLite."""
        if payload.meta_graph_api_version is not None and payload.meta_graph_api_version.strip():
            valid_ver = validate_graph_api_version(payload.meta_graph_api_version)
            self._set_db_value(
                db, "meta_graph_api_version", valid_ver, False, "Meta Graph API Version"
            )

        if payload.meta_app_id is not None:
            self._set_db_value(db, "meta_app_id", payload.meta_app_id, False, "Meta App ID")

        if payload.clear_app_secret:
            self._set_db_value(db, "meta_app_secret", "", True, "Meta App Secret")
        elif payload.meta_app_secret and payload.meta_app_secret.strip():
            self._set_db_value(
                db, "meta_app_secret", payload.meta_app_secret, True, "Meta App Secret"
            )

        if payload.clear_user_token:
            self._set_db_value(
                db, "meta_user_access_token", "", True, "Meta User Access Token"
            )
        elif payload.meta_user_access_token and payload.meta_user_access_token.strip():
            self._set_db_value(
                db,
                "meta_user_access_token",
                payload.meta_user_access_token,
                True,
                "Meta User Access Token",
            )

        if payload.meta_page_id is not None:
            self._set_db_value(db, "meta_page_id", payload.meta_page_id, False, "Meta Page ID")

        if payload.clear_page_token:
            self._set_db_value(
                db, "meta_page_access_token", "", True, "Meta Page Access Token"
            )
        elif payload.meta_page_access_token and payload.meta_page_access_token.strip():
            self._set_db_value(
                db,
                "meta_page_access_token",
                payload.meta_page_access_token,
                True,
                "Meta Page Access Token",
            )

        # Flush AppSettings writes so resolve(db) sees newly saved values immediately
        db.flush()

        # Mirror encrypted references onto FacebookAccount / FacebookPage records if present
        creds = self.resolve(db)
        account = db.query(FacebookAccount).first()
        if not account and (creds.app_id or creds.user_access_token):
            account = FacebookAccount(app_id=creds.app_id or None)
            db.add(account)
            db.flush()
        if account:
            account.app_id = creds.app_id or account.app_id
            if creds.app_secret:
                account.encrypted_app_secret = self.vault.encrypt(creds.app_secret)
            if creds.user_access_token:
                account.encrypted_user_token = self.vault.encrypt(creds.user_access_token)

        if creds.page_id:
            page = db.query(FacebookPage).filter(FacebookPage.page_id == creds.page_id).first()
            if not page:
                page = FacebookPage(
                    account_id=account.id if account else None,
                    page_id=creds.page_id,
                )
                db.add(page)
            if creds.page_access_token:
                page.encrypted_page_token = self.vault.encrypt(creds.page_access_token)

        db.commit()
        return self.get_public_status(db)

    def save_discovered_page_credentials(
        self, db: Session, page_id: str, page_access_token: str, page_meta: Dict[str, object]
    ) -> Tuple[FacebookPage, ConnectionConfigStatus]:
        """Store a Page ID and Page Access Token discovered via /me/accounts strictly on backend."""
        self._set_db_value(db, "meta_page_id", page_id, False, "Meta Page ID")
        self._set_db_value(
            db, "meta_page_access_token", page_access_token, True, "Meta Page Access Token"
        )

        account = db.query(FacebookAccount).first()
        page = db.query(FacebookPage).filter(FacebookPage.page_id == page_id).first()
        if not page:
            page = FacebookPage(account_id=account.id if account else None, page_id=page_id)
            db.add(page)

        page.name = str(page_meta.get("name") or page.name or "")
        page.category = str(page_meta.get("category") or page.category or "") or None
        page.link = str(page_meta.get("link") or page.link or "") or None
        page.picture_url = str(page_meta.get("picture_url") or page.picture_url or "") or None
        if page_meta.get("fan_count") is not None:
            page.fan_count = int(page_meta["fan_count"])  # type: ignore[arg-type]
        if page_meta.get("followers_count") is not None:
            page.followers_count = int(page_meta["followers_count"])  # type: ignore[arg-type]
        page.encrypted_page_token = self.vault.encrypt(page_access_token)
        page.token_status = "valid"

        db.commit()
        db.refresh(page)
        return page, self.get_public_status(db)
