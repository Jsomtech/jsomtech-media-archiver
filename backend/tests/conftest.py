"""Shared pytest fixtures: isolated SQLite DB, temporary archive storage, Pillow image generators."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Generator, Tuple

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session, sessionmaker

from backend.app.security import SecretVault
from backend.database.session import create_db_engine, get_db, init_db
from backend.main import create_app
from backend.services.behance_ai_builder import BehanceAIBuilderService
from backend.services.behance_cover_generator import BehanceCoverGenerator
from backend.services.behance_integration import BehanceIntegrationService
from backend.services.behance_publisher import BehancePublisherService
from backend.services.chrome_assistant import ChromeUploadAssistantService
from backend.services.container import ServiceContainer
from backend.services.credentials import CredentialService
from backend.services.download_engine import DownloadEngine
from backend.services.export_service import ExportService
from backend.services.storage import ArchiveStorageService


def make_test_image_bytes(
    color: Tuple[int, int, int] = (0, 34, 68),
    size: Tuple[int, int] = (640, 480),
    fmt: str = "PNG",
) -> bytes:
    """Create a genuine valid image in memory for Pillow verification tests."""
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Create isolated SQLite DB, SecretVault, ArchiveStorageService, and ServiceContainer."""
    from backend.app.config import Settings, get_settings

    # Ensure tests are 100% isolated from any real local .env credentials
    test_settings = Settings(
        _env_file=None,
        META_APP_ID="",
        META_APP_SECRET="",
        META_USER_ACCESS_TOKEN="",
        META_PAGE_ID="",
        META_PAGE_ACCESS_TOKEN="",
        META_GRAPH_API_VERSION="v22.0",
        ARCHIVE_ROOT_DIR=str(tmp_path / "JSOMTECH_MEDIA_ARCHIVE"),
        DATABASE_PATH=str(tmp_path / "test_archive.db"),
    )
    get_settings.cache_clear()
    monkeypatch.setattr("backend.app.config.get_settings", lambda: test_settings)
    monkeypatch.setattr("backend.services.credentials.get_settings", lambda: test_settings)
    monkeypatch.setattr("backend.services.storage.get_settings", lambda: test_settings)
    monkeypatch.setattr("backend.services.download_engine.get_settings", lambda: test_settings)
    monkeypatch.setattr("backend.database.session.get_settings", lambda: test_settings)
    monkeypatch.setattr("backend.api.settings.get_settings", lambda: test_settings)
    monkeypatch.setattr("backend.main.get_settings", lambda: test_settings)

    db_file = tmp_path / "test_archive.db"
    archive_dir = tmp_path / "JSOMTECH_MEDIA_ARCHIVE"
    key_file = tmp_path / ".secret_key"

    eng = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(eng)
    session_factory = sessionmaker(
        bind=eng, autoflush=False, autocommit=False, expire_on_commit=False
    )

    storage = ArchiveStorageService(archive_dir)
    storage.ensure_structure()
    vault = SecretVault(key_file)
    creds = CredentialService(vault=vault)
    downloader = DownloadEngine(
        session_factory=session_factory,
        storage=storage,
        credential_service=creds,
    )
    exports = ExportService(session_factory=session_factory, storage=storage)
    behance_integration = BehanceIntegrationService(vault=vault)
    behance_ai = BehanceAIBuilderService(storage=storage)
    behance_covers = BehanceCoverGenerator(storage=storage)
    behance_publisher = BehancePublisherService(storage=storage, cover_gen=behance_covers)
    chrome_assistant = ChromeUploadAssistantService(archive_root=storage.archive_root, dry_run=True)
    container = ServiceContainer(
        storage=storage,
        credentials=creds,
        downloader=downloader,
        exports=exports,
        behance_integration=behance_integration,
        behance_ai=behance_ai,
        behance_covers=behance_covers,
        behance_publisher=behance_publisher,
        chrome_assistant=chrome_assistant,
    )
    yield {
        "tmp_path": tmp_path,
        "engine": eng,
        "session_factory": session_factory,
        "storage": storage,
        "vault": vault,
        "credentials": creds,
        "downloader": downloader,
        "exports": exports,
        "container": container,
    }
    eng.dispose()


@pytest.fixture()
def db_session(isolated_env) -> Generator[Session, None, None]:
    session_factory = isolated_env["session_factory"]
    with session_factory() as db:
        yield db


@pytest.fixture()
def api_client(isolated_env) -> Generator[TestClient, None, None]:
    container: ServiceContainer = isolated_env["container"]
    session_factory = isolated_env["session_factory"]

    app = create_app(services=container)

    def override_get_db():
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
