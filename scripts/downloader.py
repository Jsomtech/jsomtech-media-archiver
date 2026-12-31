"""Standalone CLI Facebook Page Poster Downloader for JSOMTECH MEDIA ARCHIVE.

Provides a fast headless command-line option that uses the same official Meta Graph API
environment variables, Pillow image verification, SHA-256 deduplication, and
JSOMTECH_MEDIA_ARCHIVE directory structure as the full web application.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config import configure_logging, get_settings
from backend.database.session import SessionLocal, init_db
from backend.models.entities import DownloadJob
from backend.services.container import build_default_container


async def run_cli_download() -> int:
    settings = get_settings()
    init_db()
    container = build_default_container(SessionLocal)
    configure_logging(container.storage.logs_dir)

    with SessionLocal() as db:
        status = container.credentials.get_public_status(db)
        if not status.is_ready_for_download:
            print(
                "[ERROR] Missing META_PAGE_ID or META_PAGE_ACCESS_TOKEN.\n"
                "Set them in .env (see .env.example) or configure them via the web dashboard."
            )
            return 1

    print("============================================================")
    print("  JSOMTECH MEDIA ARCHIVE — CLI Bulk Poster Downloader")
    print("============================================================")
    print(f"  Archive Folder: {container.storage.archive_root}")
    print(f"  Graph API Ver : {status.graph_api_version}")
    print("------------------------------------------------------------")

    job = await container.downloader.start_job(fetch_high_res=True)
    if container.downloader._active_task is not None:
        await container.downloader._active_task

    with SessionLocal() as db:
        done = db.get(DownloadJob, job.id)
        if not done:
            return 1
        print("\n====================== COMPLETED ======================")
        print(f"  Job ID            : {done.job_uid}")
        print(f"  Status            : {done.status}")
        print(f"  Posts scanned     : {done.total_posts_scanned}")
        print(f"  Image posts found : {done.image_posts_found}")
        print(f"  Text-only skipped : {done.text_only_posts_skipped}")
        print(f"  Images downloaded : {done.images_downloaded}")
        print(f"  Duplicates skipped: {done.duplicates_skipped}")
        print(f"  Failed downloads  : {done.failed_downloads}")
        print(f"  Posters folder    : {container.storage.posters_dir}")
        print(f"  Metadata CSV      : {container.storage.metadata_dir / 'archive_metadata.csv'}")
        if done.error_message:
            print(f"  Error             : {done.error_message}")
        return 0 if done.status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_cli_download()))
