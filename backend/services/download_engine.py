"""Reliable asynchronous background bulk download engine with checkpoints, SSE, and recovery."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Callable, Dict, List, Optional, Set

import httpx
from sqlalchemy.orm import Session, sessionmaker

from backend.app.config import get_settings
from backend.app.security import redact_text, validate_download_url
from backend.models.entities import (
    AppSettings,
    DownloadedImage,
    DownloadError,
    DownloadJob,
    DuplicateImage,
    FacebookAttachment,
    FacebookPage,
    FacebookPost,
)
from backend.services.credentials import CredentialService, ResolvedMetaCredentials
from backend.services.meta_api import (
    ExtractedPost,
    MetaAPIError,
    MetaGraphAPIClient,
)
from backend.services.storage import ArchiveStorageService

logger = logging.getLogger("jsomtech_archive.downloader")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DownloadEngine:
    """Manages background Facebook Page poster archiving with pause, resume, cancel, and SSE."""

    def __init__(
        self,
        session_factory: sessionmaker,
        storage: Optional[ArchiveStorageService] = None,
        credential_service: Optional[CredentialService] = None,
        *,
        http_client_factory: Optional[Callable[[], httpx.AsyncClient]] = None,
        meta_client_factory: Optional[Callable[[ResolvedMetaCredentials], MetaGraphAPIClient]] = None,
        allow_any_https_in_tests: bool = False,
    ) -> None:
        self.session_factory = session_factory
        self.storage = storage or ArchiveStorageService()
        self.credential_service = credential_service or CredentialService()
        self._http_client_factory = http_client_factory
        self._meta_client_factory = meta_client_factory
        self._allow_any_https_in_tests = allow_any_https_in_tests

        self._active_task: Optional[asyncio.Task[None]] = None
        self._active_job_id: Optional[int] = None
        self._pause_event = asyncio.Event()
        self._cancel_event = asyncio.Event()
        self._lock = asyncio.Lock()
        self._subscribers: Set[asyncio.Queue[Dict[str, Any]]] = set()

    # --- SSE Pub/Sub ---------------------------------------------------------

    def subscribe(self) -> asyncio.Queue[Dict[str, Any]]:
        q: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=250)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[Dict[str, Any]]) -> None:
        self._subscribers.discard(q)

    def _emit(self, event_type: str, payload: Dict[str, Any]) -> None:
        envelope = {
            "event": event_type,
            "timestamp": utcnow().isoformat(),
            "data": payload,
        }
        for q in list(self._subscribers):
            try:
                q.put_nowait(envelope)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()
                    q.put_nowait(envelope)
                except Exception:
                    pass

    async def event_stream(self) -> AsyncGenerator[str, None]:
        """Yield SSE-formatted frames for live frontend progress."""
        q = self.subscribe()
        try:
            # Emit immediate snapshot on connect
            snapshot = self.get_current_status_snapshot()
            yield f"event: snapshot\ndata: {json.dumps(snapshot, default=str)}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield f"event: {msg['event']}\ndata: {json.dumps(msg['data'], default=str)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            self.unsubscribe(q)

    def get_current_status_snapshot(self) -> Dict[str, Any]:
        with self.session_factory() as db:
            job = (
                db.query(DownloadJob)
                .order_by(DownloadJob.created_at.desc(), DownloadJob.id.desc())
                .first()
            )
            return {
                "is_running": self.is_running,
                "active_job_id": self._active_job_id,
                "latest_job": self._serialize_job(job) if job else None,
            }

    @property
    def is_running(self) -> bool:
        return self._active_task is not None and not self._active_task.done()

    # --- Lifecycle & Startup Recovery ---------------------------------------

    def recover_interrupted_jobs(self) -> int:
        """Mark any previously running jobs as 'interrupted' on startup so users can resume cleanly."""
        recovered = 0
        with self.session_factory() as db:
            stale_jobs = (
                db.query(DownloadJob)
                .filter(DownloadJob.status.in_(["running", "queued"]))
                .all()
            )
            for job in stale_jobs:
                job.status = "interrupted"
                job.current_phase = "interrupted_ready_to_resume"
                job.error_message = (
                    "Application restarted while job was active. Resume to continue from saved checkpoint."
                )
                recovered += 1

            # Reset any in-flight attachments back to pending
            db.query(FacebookAttachment).filter(
                FacebookAttachment.download_status == "downloading"
            ).update({"download_status": "pending"}, synchronize_session=False)
            db.commit()

        if recovered:
            logger.info("Recovered %d interrupted download job(s) ready to resume.", recovered)
        return recovered

    async def shutdown(self) -> None:
        """Gracefully stop any active background job while preserving checkpoints."""
        if self.is_running and self._active_task is not None:
            logger.info("Gracefully pausing active download job before shutdown...")
            self._pause_event.set()
            try:
                await asyncio.wait_for(self._active_task, timeout=10.0)
            except asyncio.TimeoutError:
                self._active_task.cancel()
                try:
                    await self._active_task
                except asyncio.CancelledError:
                    pass
                with self.session_factory() as db:
                    if self._active_job_id:
                        job = db.get(DownloadJob, self._active_job_id)
                        if job and job.status == "running":
                            job.status = "interrupted"
                            job.current_phase = "interrupted_ready_to_resume"
                            db.commit()

    # --- Public Controls -----------------------------------------------------

    def _get_runtime_options(self, db: Session) -> Dict[str, Any]:
        settings = get_settings()
        rows = {r.key: r.value for r in db.query(AppSettings).all()}
        return {
            "timeout": float(rows.get("download_timeout_seconds") or settings.download_timeout_seconds),
            "max_retries": int(rows.get("download_max_retries") or settings.download_max_retries),
            "delay": float(rows.get("api_request_delay_seconds") or settings.api_request_delay_seconds),
            "fetch_high_res": str(rows.get("fetch_high_res_photos") or "true").lower() == "true",
            "posts_endpoint": str(rows.get("posts_endpoint") or "published_posts"),
        }

    async def start_job(
        self,
        *,
        max_posts_limit: Optional[int] = None,
        fetch_high_res: Optional[bool] = None,
        posts_endpoint: Optional[str] = None,
    ) -> DownloadJob:
        """Create and launch a new background bulk poster archiving job."""
        async with self._lock:
            if self.is_running:
                raise RuntimeError("A bulk download job is already running. Pause or cancel it first.")

            with self.session_factory() as db:
                creds = self.credential_service.resolve(db)
                if not creds.page_access_token or not creds.page_id:
                    raise ValueError(
                        "Meta Page ID and Page Access Token must be configured before starting a download."
                    )

                opts = self._get_runtime_options(db)
                effective_high_res = opts["fetch_high_res"] if fetch_high_res is None else fetch_high_res
                effective_endpoint = posts_endpoint or opts["posts_endpoint"]

                page = db.query(FacebookPage).filter(FacebookPage.page_id == creds.page_id).first()
                if not page:
                    page = FacebookPage(page_id=creds.page_id, name="JSOMTECH")
                    db.add(page)
                    db.flush()

                job = DownloadJob(
                    job_uid=f"JOB-{uuid.uuid4().hex[:10].upper()}",
                    page_db_id=page.id,
                    status="queued",
                    graph_api_version=creds.graph_api_version,
                    max_posts_limit=max_posts_limit,
                    fetch_high_res=effective_high_res,
                    current_phase="queued",
                    current_item="Preparing Meta Graph API session...",
                    started_at=utcnow(),
                )
                db.add(job)
                db.commit()
                db.refresh(job)
                job_id = job.id

            self._pause_event.clear()
            self._cancel_event.clear()
            self._active_job_id = job_id
            self._active_task = asyncio.create_task(
                self._run_job(job_id, endpoint=effective_endpoint, retry_only=False)
            )
            return job

    async def resume_job(self, job_id: int) -> DownloadJob:
        """Resume a paused or interrupted download job from its saved checkpoint."""
        async with self._lock:
            if self.is_running:
                raise RuntimeError("Another download job is currently running.")

            with self.session_factory() as db:
                job = db.get(DownloadJob, job_id)
                if not job:
                    raise LookupError("Download job not found.")
                if job.status not in {"paused", "interrupted", "failed"}:
                    raise ValueError(f"Job in status '{job.status}' cannot be resumed.")

                creds = self.credential_service.resolve(db)
                if not creds.page_access_token or not creds.page_id:
                    raise ValueError("Meta Page credentials are required to resume.")

                opts = self._get_runtime_options(db)
                job.status = "queued"
                job.error_message = None
                job.paused_at = None
                job.current_phase = "resuming_from_checkpoint"
                job.current_item = "Restoring saved pagination checkpoint and pending queue..."
                db.commit()
                db.refresh(job)

            self._pause_event.clear()
            self._cancel_event.clear()
            self._active_job_id = job_id
            self._active_task = asyncio.create_task(
                self._run_job(job_id, endpoint=opts["posts_endpoint"], retry_only=False)
            )
            return job

    async def retry_failed_downloads(self) -> DownloadJob:
        """Launch a focused background job that retries all failed attachments without rescanning."""
        async with self._lock:
            if self.is_running:
                raise RuntimeError("A download job is already running.")

            with self.session_factory() as db:
                creds = self.credential_service.resolve(db)
                page = (
                    db.query(FacebookPage).filter(FacebookPage.page_id == creds.page_id).first()
                    if creds.page_id
                    else db.query(FacebookPage).first()
                )
                failed_count = (
                    db.query(FacebookAttachment)
                    .filter(FacebookAttachment.download_status == "failed")
                    .count()
                )
                if failed_count == 0:
                    raise ValueError("There are no failed image downloads to retry.")

                job = DownloadJob(
                    job_uid=f"RETRY-{uuid.uuid4().hex[:8].upper()}",
                    page_db_id=page.id if page else None,
                    status="queued",
                    graph_api_version=creds.graph_api_version,
                    total_images_found=failed_count,
                    current_phase="retrying_failed",
                    current_item=f"Queued {failed_count} failed image(s) for retry...",
                    started_at=utcnow(),
                )
                db.add(job)
                db.commit()
                db.refresh(job)
                job_id = job.id

            self._pause_event.clear()
            self._cancel_event.clear()
            self._active_job_id = job_id
            self._active_task = asyncio.create_task(
                self._run_job(job_id, endpoint="published_posts", retry_only=True)
            )
            return job

    async def pause_active_job(self) -> Optional[DownloadJob]:
        if not self.is_running or not self._active_job_id:
            return None
        self._pause_event.set()
        with self.session_factory() as db:
            job = db.get(DownloadJob, self._active_job_id)
            if job:
                job.current_item = "Pausing safely after current item..."
                db.commit()
                db.refresh(job)
                self._emit("progress", self._serialize_job(job))
                return job
        return None

    async def cancel_active_job(self) -> Optional[DownloadJob]:
        if not self.is_running or not self._active_job_id:
            return None
        self._cancel_event.set()
        with self.session_factory() as db:
            job = db.get(DownloadJob, self._active_job_id)
            if job:
                job.current_item = "Cancelling download job..."
                db.commit()
                db.refresh(job)
                self._emit("progress", self._serialize_job(job))
                return job
        return None

    # --- Internal Core Loop --------------------------------------------------

    def _build_meta_client(self, creds: ResolvedMetaCredentials, timeout: float, max_retries: int) -> MetaGraphAPIClient:
        if self._meta_client_factory:
            return self._meta_client_factory(creds)
        return MetaGraphAPIClient(
            graph_api_version=creds.graph_api_version,
            app_secret=creds.app_secret,
            timeout_seconds=timeout,
            max_retries=max_retries,
        )

    def _build_http_client(self, timeout: float) -> httpx.AsyncClient:
        if self._http_client_factory:
            return self._http_client_factory()
        return httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            follow_redirects=True,
            max_redirects=3,
        )

    async def _run_job(self, job_id: int, *, endpoint: str, retry_only: bool) -> None:
        self.storage.ensure_structure()
        with self.session_factory() as db:
            creds = self.credential_service.resolve(db)
            opts = self._get_runtime_options(db)
            job = db.get(DownloadJob, job_id)
            if not job:
                return
            job.status = "running"
            job.current_phase = "retrying_failed" if retry_only else "connecting_meta_api"
            db.commit()
            db.refresh(job)
            self._emit("job_started", self._serialize_job(job))

        meta_client = self._build_meta_client(creds, opts["timeout"], opts["max_retries"])
        http_client = self._build_http_client(opts["timeout"])

        try:
            if retry_only:
                await self._drain_attachments(
                    job_id=job_id,
                    statuses=["failed"],
                    creds=creds,
                    meta_client=meta_client,
                    http_client=http_client,
                    max_retries=opts["max_retries"],
                )
            else:
                await self._run_full_archive_pipeline(
                    job_id=job_id,
                    creds=creds,
                    endpoint=endpoint,
                    delay=opts["delay"],
                    max_retries=opts["max_retries"],
                    meta_client=meta_client,
                    http_client=http_client,
                )

            with self.session_factory() as db:
                job = db.get(DownloadJob, job_id)
                if not job:
                    return

                if self._cancel_event.is_set():
                    job.status = "cancelled"
                    job.current_phase = "cancelled"
                    job.current_item = "Cancelled by user."
                    job.completed_at = utcnow()
                    db.commit()
                    db.refresh(job)
                    self._emit("job_cancelled", self._serialize_job(job))
                elif self._pause_event.is_set():
                    job.status = "paused"
                    job.current_phase = "paused"
                    job.current_item = "Paused cleanly. Checkpoint saved for resume."
                    job.paused_at = utcnow()
                    db.commit()
                    db.refresh(job)
                    self._emit("job_paused", self._serialize_job(job))
                else:
                    # Sync cumulative metadata & duplicate reports on completion
                    all_images = (
                        db.query(DownloadedImage)
                        .filter(DownloadedImage.is_deleted.is_(False))
                        .order_by(DownloadedImage.publication_date.desc())
                        .all()
                    )
                    self.storage.sync_metadata_catalog(all_images)
                    self._sync_duplicate_reports(db)

                    if job.page_db_id:
                        page = db.get(FacebookPage, job.page_db_id)
                        if page:
                            page.last_synced_at = utcnow()

                    job.status = "completed"
                    job.current_phase = "completed"
                    job.next_paging_url = None
                    job.current_item = (
                        f"Archive complete: {job.images_downloaded} downloaded, "
                        f"{job.duplicates_skipped} duplicates skipped, "
                        f"{job.failed_downloads} failed."
                    )
                    job.coverage_summary = (
                        f"Retrieved {job.total_posts_scanned} accessible published post(s) across "
                        f"{job.pages_fetched} API page(s) using Meta Graph API {job.graph_api_version}. "
                        f"Detected {job.image_posts_found} image post(s) and skipped {job.text_only_posts_skipped} text-only post(s)."
                    )
                    job.completed_at = utcnow()
                    db.commit()
                    db.refresh(job)
                    self._emit("job_completed", self._serialize_job(job))

        except asyncio.CancelledError:
            with self.session_factory() as db:
                job = db.get(DownloadJob, job_id)
                if job:
                    job.status = "interrupted"
                    job.current_phase = "interrupted_ready_to_resume"
                    db.commit()
            raise
        except Exception as exc:
            safe_msg = redact_text(str(exc))
            logger.exception("Download job %s failed: %s", job_id, safe_msg)
            with self.session_factory() as db:
                job = db.get(DownloadJob, job_id)
                if job:
                    job.status = "failed"
                    job.current_phase = "failed"
                    job.error_message = safe_msg
                    job.current_item = f"Error: {safe_msg}"
                    job.completed_at = utcnow()
                    db.add(
                        DownloadError(
                            job_id=job.id,
                            error_type="job_error",
                            error_message=safe_msg,
                        )
                    )
                    db.commit()
                    db.refresh(job)
                    self._emit("job_failed", self._serialize_job(job))
        finally:
            await http_client.aclose()
            self._active_job_id = None

    async def _run_full_archive_pipeline(
        self,
        *,
        job_id: int,
        creds: ResolvedMetaCredentials,
        endpoint: str,
        delay: float,
        max_retries: int,
        meta_client: MetaGraphAPIClient,
        http_client: httpx.AsyncClient,
    ) -> None:
        # Step 1: Refresh page identity if available (non-fatal if already stored)
        with self.session_factory() as db:
            job = db.get(DownloadJob, job_id)
            if not job:
                return
            next_url = job.next_paging_url
            pages_already_fetched = job.pages_fetched
            page_db_id = job.page_db_id
            max_posts_limit = job.max_posts_limit

        # Step 2: Drain any leftover pending attachments from a prior checkpoint first
        await self._drain_attachments(
            job_id=job_id,
            statuses=["pending"],
            creds=creds,
            meta_client=meta_client,
            http_client=http_client,
            max_retries=max_retries,
        )
        if self._pause_event.is_set() or self._cancel_event.is_set():
            return

        # Step 3: Paginate through published Facebook Page posts
        first_call = next_url is None and pages_already_fetched == 0
        while first_call or next_url:
            if self._pause_event.is_set() or self._cancel_event.is_set():
                return

            with self.session_factory() as db:
                job = db.get(DownloadJob, job_id)
                if not job:
                    return
                if max_posts_limit and job.total_posts_scanned >= max_posts_limit:
                    return
                job.current_phase = "fetching_posts"
                job.current_item = f"Fetching published posts page #{job.pages_fetched + 1} from Meta Graph API..."
                db.commit()
                self._emit("progress", self._serialize_job(job))

            posts, returned_next_url, _headers = await meta_client.fetch_posts_page(
                creds.page_id,
                creds.page_access_token,
                next_url=next_url,
                limit=50,
                endpoint=endpoint,
            )
            first_call = False

            with self.session_factory() as db:
                job = db.get(DownloadJob, job_id)
                if not job:
                    return
                job.pages_fetched += 1
                job.next_paging_url = returned_next_url

                for extracted_post in posts:
                    if max_posts_limit and job.total_posts_scanned >= max_posts_limit:
                        break
                    self._upsert_post_and_attachments(db, page_db_id, job, extracted_post)

                db.commit()
                db.refresh(job)
                self._emit("progress", self._serialize_job(job))

            # Download all pending image attachments discovered on this page immediately
            await self._drain_attachments(
                job_id=job_id,
                statuses=["pending"],
                creds=creds,
                meta_client=meta_client,
                http_client=http_client,
                max_retries=max_retries,
            )

            if self._pause_event.is_set() or self._cancel_event.is_set():
                return

            with self.session_factory() as db:
                job = db.get(DownloadJob, job_id)
                if job and max_posts_limit and job.total_posts_scanned >= max_posts_limit:
                    return

            next_url = returned_next_url
            if next_url and delay > 0:
                await self._interruptible_sleep(delay)

    def _upsert_post_and_attachments(
        self,
        db: Session,
        page_db_id: Optional[int],
        job: DownloadJob,
        extracted: ExtractedPost,
    ) -> None:
        """Persist post and attachments idempotently without creating duplicate DB rows."""
        job.total_posts_scanned += 1
        job.last_processed_post_id = extracted.fb_post_id

        post = (
            db.query(FacebookPost)
            .filter(FacebookPost.fb_post_id == extracted.fb_post_id)
            .first()
        )
        if not post:
            post = FacebookPost(
                page_db_id=page_db_id or 1,
                fb_post_id=extracted.fb_post_id,
                stable_uid=extracted.stable_uid,
                caption=extracted.caption,
                created_time=extracted.created_time,
                publication_year=extracted.publication_year,
                publication_month=extracted.publication_month,
                permalink_url=extracted.permalink_url,
                full_picture_url=extracted.full_picture_url,
                status_type=extracted.status_type,
                has_images=extracted.has_images,
                is_text_only=extracted.is_text_only,
                image_count=len(extracted.attachments),
                download_status="pending" if extracted.has_images else "text_only",
                raw_metadata_json=json.dumps(extracted.raw_metadata),
            )
            db.add(post)
            db.flush()
        else:
            # Refresh metadata safely while keeping download history intact
            if extracted.caption:
                post.caption = extracted.caption
            if extracted.permalink_url:
                post.permalink_url = extracted.permalink_url
            post.has_images = extracted.has_images or post.has_images
            post.is_text_only = not post.has_images
            post.image_count = max(post.image_count, len(extracted.attachments))

        if extracted.is_text_only:
            job.text_only_posts_skipped += 1
            return

        job.image_posts_found += 1

        for att_data in extracted.attachments:
            existing_att = (
                db.query(FacebookAttachment)
                .filter(FacebookAttachment.stable_uid == att_data.stable_uid)
                .first()
            )
            if existing_att:
                # Update fresh CDN URL (Facebook CDN URLs expire over time!) if not yet downloaded
                if existing_att.download_status in {"pending", "failed"}:
                    existing_att.image_url = att_data.image_url
                continue

            att = FacebookAttachment(
                post_db_id=post.id,
                fb_attachment_id=att_data.fb_attachment_id,
                stable_uid=att_data.stable_uid,
                attachment_index=att_data.attachment_index,
                media_type=att_data.media_type,
                source_type=att_data.source_type,
                image_url=att_data.image_url,
                target_id=att_data.target_id,
                target_url=att_data.target_url,
                title=att_data.title,
                description=att_data.description,
                expected_width=att_data.expected_width,
                expected_height=att_data.expected_height,
                download_status="pending",
            )
            db.add(att)
            job.total_images_found += 1

    async def _drain_attachments(
        self,
        *,
        job_id: int,
        statuses: List[str],
        creds: ResolvedMetaCredentials,
        meta_client: MetaGraphAPIClient,
        http_client: httpx.AsyncClient,
        max_retries: int,
    ) -> None:
        """Process queued attachments one-by-one with Pillow validation and SHA-256 deduplication."""
        while True:
            if self._pause_event.is_set() or self._cancel_event.is_set():
                return

            with self.session_factory() as db:
                att = (
                    db.query(FacebookAttachment)
                    .filter(FacebookAttachment.download_status.in_(statuses))
                    .order_by(FacebookAttachment.id.asc())
                    .first()
                )
                if not att:
                    return

                post = db.get(FacebookPost, att.post_db_id)
                job = db.get(DownloadJob, job_id)
                if not post or not job:
                    return

                att.download_status = "downloading"
                job.current_phase = "downloading_images"
                job.current_item = (
                    f"Downloading image #{att.attachment_index} from post {post.fb_post_id}"
                )
                db.commit()

                att_id = att.id
                fb_post_id = post.fb_post_id
                post_db_id = post.id
                fb_att_id = att.fb_attachment_id
                att_index = att.attachment_index
                image_url = att.image_url
                target_id = att.target_id
                caption = post.caption
                pub_date = post.created_time
                permalink = post.permalink_url
                fetch_high_res = job.fetch_high_res

            # Check duplicate attachment already linked to an active downloaded image
            if fb_att_id:
                with self.session_factory() as db:
                    existing_by_att = (
                        db.query(DownloadedImage)
                        .filter(
                            DownloadedImage.fb_attachment_id == fb_att_id,
                            DownloadedImage.is_deleted.is_(False),
                        )
                        .first()
                    )
                    if existing_by_att:
                        self._record_duplicate_and_finish_attachment(
                            db=db,
                            job_id=job_id,
                            att_id=att_id,
                            post_db_id=post_db_id,
                            original_image=existing_by_att,
                            duplicate_fb_post_id=fb_post_id,
                            duplicate_fb_attachment_id=fb_att_id,
                            source_url=image_url,
                            duplicate_type="duplicate_attachment",
                            notes="Attachment ID already archived in JSOMTECH MEDIA ARCHIVE.",
                        )
                        continue

            # Optionally upgrade URL to highest resolution Meta provides via /{photo_id}?fields=images
            download_url = image_url
            if fetch_high_res and target_id and creds.page_access_token:
                download_url = await meta_client.resolve_highest_resolution_url(
                    target_id, creds.page_access_token, image_url
                )

            try:
                raw_bytes = await self._download_bytes_with_retry(
                    http_client=http_client,
                    url=download_url,
                    max_retries=max_retries,
                )
                validated = self.storage.validate_image_bytes(raw_bytes)
            except Exception as exc:
                safe_err = redact_text(str(exc))
                with self.session_factory() as db:
                    att_row = db.get(FacebookAttachment, att_id)
                    job_row = db.get(DownloadJob, job_id)
                    if att_row:
                        att_row.download_status = "failed"
                        att_row.retry_count += 1
                        att_row.last_error = safe_err
                    if job_row:
                        job_row.failed_downloads += 1
                    db.add(
                        DownloadError(
                            job_id=job_id,
                            post_db_id=post_db_id,
                            attachment_db_id=att_id,
                            fb_post_id=fb_post_id,
                            image_url=redact_text(download_url),
                            error_type="image_download_error",
                            error_message=safe_err,
                            retry_count=att_row.retry_count if att_row else 1,
                        )
                    )
                    self._recompute_post_status(db, post_db_id)
                    db.commit()
                    if job_row:
                        db.refresh(job_row)
                        self._emit("progress", self._serialize_job(job_row))
                continue

            # Deduplicate using SHA-256 hash before writing to disk
            with self.session_factory() as db:
                existing_hash = (
                    db.query(DownloadedImage)
                    .filter(
                        DownloadedImage.sha256_hash == validated.sha256_hash,
                        DownloadedImage.is_deleted.is_(False),
                    )
                    .first()
                )
                if existing_hash:
                    dup_type = (
                        "existing_file"
                        if existing_hash.fb_post_id == fb_post_id
                        else "exact_image"
                    )
                    self._record_duplicate_and_finish_attachment(
                        db=db,
                        job_id=job_id,
                        att_id=att_id,
                        post_db_id=post_db_id,
                        original_image=existing_hash,
                        duplicate_fb_post_id=fb_post_id,
                        duplicate_fb_attachment_id=fb_att_id,
                        source_url=download_url,
                        duplicate_type=dup_type,
                        notes=f"SHA-256 matched archived poster '{existing_hash.filename}'.",
                    )
                    continue

                # Save validated unique poster to disk
                stored = self.storage.save_image(
                    raw_bytes=raw_bytes,
                    info=validated,
                    publication_date=pub_date,
                    fb_post_id=fb_post_id,
                    image_index=att_index,
                )

                pub_dt = pub_date or utcnow()
                img_row = DownloadedImage(
                    post_db_id=post_db_id,
                    attachment_db_id=att_id,
                    filename=stored.filename,
                    relative_path=stored.relative_path,
                    original_copy_rel_path=stored.original_copy_rel_path,
                    fb_post_id=fb_post_id,
                    fb_attachment_id=fb_att_id,
                    caption=caption,
                    publication_date=pub_date,
                    publication_year=pub_dt.year,
                    publication_month=pub_dt.month,
                    facebook_post_url=permalink,
                    download_date=utcnow(),
                    width=validated.width,
                    height=validated.height,
                    image_format=validated.image_format,
                    mime_type=validated.mime_type,
                    file_size=validated.file_size,
                    sha256_hash=validated.sha256_hash,
                    download_status="downloaded",
                )
                db.add(img_row)

                att_row = db.get(FacebookAttachment, att_id)
                if att_row:
                    att_row.download_status = "downloaded"
                    att_row.last_error = None

                # Mark any prior unresolved errors for this attachment as resolved
                db.query(DownloadError).filter(
                    DownloadError.attachment_db_id == att_id,
                    DownloadError.resolved.is_(False),
                ).update({"resolved": True}, synchronize_session=False)

                job_row = db.get(DownloadJob, job_id)
                if job_row:
                    job_row.images_downloaded += 1
                    job_row.bytes_downloaded += validated.file_size
                    job_row.current_item = f"Archived {stored.filename}"

                self._recompute_post_status(db, post_db_id)
                db.commit()
                if job_row:
                    db.refresh(job_row)
                    self._emit("image_downloaded", {
                        "filename": stored.filename,
                        "post_id": fb_post_id,
                        "width": validated.width,
                        "height": validated.height,
                        "file_size": validated.file_size,
                        "job": self._serialize_job(job_row),
                    })

    def _record_duplicate_and_finish_attachment(
        self,
        *,
        db: Session,
        job_id: int,
        att_id: int,
        post_db_id: int,
        original_image: DownloadedImage,
        duplicate_fb_post_id: str,
        duplicate_fb_attachment_id: Optional[str],
        source_url: str,
        duplicate_type: str,
        notes: str,
    ) -> None:
        # Avoid recording identical duplicate row repeatedly on re-scans
        exists = (
            db.query(DuplicateImage)
            .filter(
                DuplicateImage.sha256_hash == original_image.sha256_hash,
                DuplicateImage.duplicate_attachment_db_id == att_id,
            )
            .first()
        )
        if not exists:
            db.add(
                DuplicateImage(
                    sha256_hash=original_image.sha256_hash,
                    original_image_id=original_image.id,
                    duplicate_post_db_id=post_db_id,
                    duplicate_attachment_db_id=att_id,
                    duplicate_fb_post_id=duplicate_fb_post_id,
                    duplicate_fb_attachment_id=duplicate_fb_attachment_id,
                    duplicate_source_url=redact_text(source_url),
                    duplicate_type=duplicate_type,
                    status="detected",
                    notes=notes,
                )
            )

        att_row = db.get(FacebookAttachment, att_id)
        if att_row:
            att_row.download_status = "duplicate"

        job_row = db.get(DownloadJob, job_id)
        if job_row:
            job_row.duplicates_skipped += 1
            job_row.current_item = f"Skipped duplicate ({duplicate_type}) matching {original_image.filename}"

        self._recompute_post_status(db, post_db_id)
        db.commit()
        if job_row:
            db.refresh(job_row)
            self._emit("duplicate_detected", {
                "original_filename": original_image.filename,
                "duplicate_type": duplicate_type,
                "job": self._serialize_job(job_row),
            })

    async def _download_bytes_with_retry(
        self,
        *,
        http_client: httpx.AsyncClient,
        url: str,
        max_retries: int,
    ) -> bytes:
        validated_url = validate_download_url(
            url, allow_any_https=self._allow_any_https_in_tests
        )
        last_exc: Optional[Exception] = None
        for attempt in range(max_retries + 1):
            if self._cancel_event.is_set():
                raise RuntimeError("Download cancelled by user.")
            try:
                resp = await http_client.get(validated_url)
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        f"Temporary HTTP {resp.status_code}",
                        request=resp.request,
                        response=resp,
                    )
                resp.raise_for_status()
                return resp.content
            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
                last_exc = exc
                is_retryable = isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)) or (
                    isinstance(exc, httpx.HTTPStatusError)
                    and exc.response is not None
                    and (exc.response.status_code == 429 or exc.response.status_code >= 500)
                )
                if is_retryable and attempt < max_retries:
                    await self._interruptible_sleep(min(20.0, (2**attempt) * 0.6))
                    continue
                raise
        raise last_exc or RuntimeError("Image download failed.")

    async def _interruptible_sleep(self, seconds: float) -> None:
        end = asyncio.get_running_loop().time() + seconds
        while asyncio.get_running_loop().time() < end:
            if self._pause_event.is_set() or self._cancel_event.is_set():
                return
            await asyncio.sleep(min(0.2, end - asyncio.get_running_loop().time()))

    @staticmethod
    def _recompute_post_status(db: Session, post_db_id: int) -> None:
        post = db.get(FacebookPost, post_db_id)
        if not post:
            return
        if post.is_text_only:
            post.download_status = "text_only"
            return

        attachments = (
            db.query(FacebookAttachment)
            .filter(FacebookAttachment.post_db_id == post_db_id)
            .all()
        )
        statuses = {a.download_status for a in attachments}
        downloaded_cnt = sum(1 for a in attachments if a.download_status in {"downloaded", "duplicate"})
        post.downloaded_count = downloaded_cnt
        post.image_count = len(attachments)

        if not attachments:
            post.download_status = "text_only"
        elif statuses <= {"downloaded", "duplicate"}:
            post.download_status = "downloaded"
        elif "downloading" in statuses:
            post.download_status = "downloading"
        elif "failed" in statuses and downloaded_cnt == 0 and "pending" not in statuses:
            post.download_status = "failed"
        elif "failed" in statuses and downloaded_cnt > 0:
            post.download_status = "partial"
        else:
            post.download_status = "pending"

    def _sync_duplicate_reports(self, db: Session) -> Optional[str]:
        rows = (
            db.query(DuplicateImage)
            .order_by(DuplicateImage.detected_at.desc())
            .all()
        )
        serialized: List[Dict[str, Any]] = []
        for dup in rows:
            orig = dup.original_image
            serialized.append(
                {
                    "duplicate_id": dup.id,
                    "sha256_hash": dup.sha256_hash,
                    "duplicate_type": dup.duplicate_type,
                    "status": dup.status,
                    "original_filename": orig.filename if orig else "",
                    "original_post_id": orig.fb_post_id if orig else "",
                    "duplicate_post_id": dup.duplicate_fb_post_id or "",
                    "duplicate_attachment_id": dup.duplicate_fb_attachment_id or "",
                    "detected_at": dup.detected_at.isoformat() if dup.detected_at else "",
                    "notes": dup.notes or "",
                }
            )
        json_path, _ = self.storage.write_duplicate_report(serialized)
        rel = json_path.relative_to(self.storage.archive_root).as_posix()
        for dup in rows:
            dup.report_path = rel
        return rel

    @staticmethod
    def _serialize_job(job: DownloadJob) -> Dict[str, Any]:
        return {
            "id": job.id,
            "job_uid": job.job_uid,
            "status": job.status,
            "graph_api_version": job.graph_api_version,
            "pages_fetched": job.pages_fetched,
            "total_posts_scanned": job.total_posts_scanned,
            "image_posts_found": job.image_posts_found,
            "text_only_posts_skipped": job.text_only_posts_skipped,
            "total_images_found": job.total_images_found,
            "images_downloaded": job.images_downloaded,
            "duplicates_skipped": job.duplicates_skipped,
            "failed_downloads": job.failed_downloads,
            "bytes_downloaded": job.bytes_downloaded,
            "max_posts_limit": job.max_posts_limit,
            "fetch_high_res": job.fetch_high_res,
            "current_phase": job.current_phase,
            "current_item": job.current_item,
            "coverage_summary": job.coverage_summary,
            "error_message": job.error_message,
            "has_checkpoint": bool(job.next_paging_url) or job.status in {"paused", "interrupted"},
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "paused_at": job.paused_at.isoformat() if job.paused_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "updated_at": job.updated_at.isoformat() if job.updated_at else None,
        }
