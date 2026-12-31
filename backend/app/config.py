"""Application configuration and path management for JSOMTECH MEDIA ARCHIVE."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve repository root reliably regardless of working directory
REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"

if ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=False)


class Settings(BaseSettings):
    """Typed environment settings (backend-only; secrets are never serialized to clients)."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Meta Graph API credentials (environment defaults)
    meta_app_id: str = Field(default="", alias="META_APP_ID")
    meta_app_secret: str = Field(default="", alias="META_APP_SECRET")
    meta_user_access_token: str = Field(default="", alias="META_USER_ACCESS_TOKEN")
    meta_page_id: str = Field(default="", alias="META_PAGE_ID")
    meta_page_access_token: str = Field(default="", alias="META_PAGE_ACCESS_TOKEN")
    meta_graph_api_version: str = Field(default="", alias="META_GRAPH_API_VERSION")

    # Application runtime settings
    app_env: str = Field(default="production", alias="APP_ENV")
    backend_host: str = Field(default="127.0.0.1", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")
    frontend_url: str = Field(default="http://localhost:5173", alias="FRONTEND_URL")

    # Storage & Database paths
    archive_root_dir: str = Field(
        default="storage/JSOMTECH_MEDIA_ARCHIVE", alias="ARCHIVE_ROOT_DIR"
    )
    database_path: str = Field(
        default="storage/jsomtech_archive.db", alias="DATABASE_PATH"
    )

    # Download engine defaults
    download_timeout_seconds: int = Field(default=60, alias="DOWNLOAD_TIMEOUT_SECONDS")
    download_max_retries: int = Field(default=4, alias="DOWNLOAD_MAX_RETRIES")
    api_request_delay_seconds: float = Field(
        default=0.35, alias="API_REQUEST_DELAY_SECONDS"
    )

    # Default Meta Graph API version fallback when neither env nor DB specifies one
    default_graph_api_version: str = "v22.0"

    # Brand metadata
    app_name: str = "JSOMTECH MEDIA ARCHIVE"
    app_tagline: str = "Your Creative History. Organized. Preserved. Accessible."
    company_name: str = "JSOMTECH – Digital Solutions & Technology Innovation"
    company_website: str = "https://jsomtech.com"
    facebook_page_url: str = "https://www.facebook.com/Jsomtech"

    @property
    def repo_root(self) -> Path:
        return REPO_ROOT

    @property
    def storage_root(self) -> Path:
        return (REPO_ROOT / "storage").resolve()

    @property
    def archive_dir(self) -> Path:
        p = Path(self.archive_root_dir)
        if not p.is_absolute():
            p = REPO_ROOT / p
        return p.resolve()

    @property
    def db_file(self) -> Path:
        p = Path(self.database_path)
        if not p.is_absolute():
            p = REPO_ROOT / p
        return p.resolve()

    @property
    def database_url(self) -> str:
        # Use POSIX-style forward slashes for SQLite URI compatibility on Windows
        return f"sqlite:///{self.db_file.as_posix()}"

    @property
    def secret_key_file(self) -> Path:
        return self.storage_root / ".secret_key"

    @property
    def effective_graph_api_version(self) -> str:
        version = (self.meta_graph_api_version or "").strip()
        if not version:
            return self.default_graph_api_version
        if not version.startswith("v"):
            version = f"v{version}"
        return version

    @property
    def is_debug(self) -> bool:
        return self.app_env.lower() == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    """Clear settings cache after updating configuration."""
    if ENV_FILE.exists():
        load_dotenv(ENV_FILE, override=True)
    get_settings.cache_clear()
    return get_settings()


def configure_logging(log_dir: Optional[Path] = None) -> logging.Logger:
    """Configure sanitized structured logging writing to stdout and archive Logs/."""
    from backend.app.security import SecretRedactionFilter

    logger = logging.getLogger("jsomtech_archive")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    redactor = SecretRedactionFilter()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(redactor)
    logger.addHandler(stream_handler)

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_dir / "app.log", encoding="utf-8")
        file_handler.setFormatter(formatter)
        file_handler.addFilter(redactor)
        logger.addHandler(file_handler)

    return logger
