"""Runtime singleton service container wired into FastAPI application state."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import sessionmaker

from backend.app.config import get_settings
from backend.database.session import SessionLocal
from backend.services.behance_ai_builder import BehanceAIBuilderService
from backend.services.behance_cover_generator import BehanceCoverGenerator
from backend.services.behance_integration import BehanceIntegrationService
from backend.services.behance_publisher import BehancePublisherService
from backend.services.chrome_assistant import ChromeUploadAssistantService
from backend.services.credentials import CredentialService
from backend.services.download_engine import DownloadEngine
from backend.services.export_service import ExportService
from backend.services.storage import ArchiveStorageService


@dataclass
class ServiceContainer:
    storage: ArchiveStorageService
    credentials: CredentialService
    downloader: DownloadEngine
    exports: ExportService
    behance_integration: BehanceIntegrationService
    behance_ai: BehanceAIBuilderService
    behance_covers: BehanceCoverGenerator
    behance_publisher: BehancePublisherService
    chrome_assistant: ChromeUploadAssistantService


def build_default_container(session_factory: sessionmaker = SessionLocal) -> ServiceContainer:
    settings = get_settings()
    storage = ArchiveStorageService(settings.archive_dir)
    storage.ensure_structure()
    credentials = CredentialService()
    downloader = DownloadEngine(
        session_factory=session_factory,
        storage=storage,
        credential_service=credentials,
    )
    exports = ExportService(session_factory=session_factory, storage=storage)
    behance_integration = BehanceIntegrationService(vault=credentials.vault)
    behance_ai = BehanceAIBuilderService(storage=storage)
    behance_covers = BehanceCoverGenerator(storage=storage)
    behance_publisher = BehancePublisherService(storage=storage, cover_gen=behance_covers)
    chrome_assistant = ChromeUploadAssistantService(archive_root=storage.archive_root)

    return ServiceContainer(
        storage=storage,
        credentials=credentials,
        downloader=downloader,
        exports=exports,
        behance_integration=behance_integration,
        behance_ai=behance_ai,
        behance_covers=behance_covers,
        behance_publisher=behance_publisher,
        chrome_assistant=chrome_assistant,
    )
