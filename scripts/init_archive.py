"""Initialize JSOMTECH_MEDIA_ARCHIVE directory structure and SQLite database."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config import get_settings
from backend.database.session import init_db
from backend.services.storage import ArchiveStorageService


def main() -> None:
    settings = get_settings()
    storage = ArchiveStorageService(settings.archive_dir)
    storage.ensure_structure()
    init_db()
    print(f"[OK] Archive directories ready: {storage.archive_root}")
    print(f"[OK] SQLite database ready:     {settings.db_file}")


if __name__ == "__main__":
    main()
