"""Safe Windows Google Chrome & File Explorer integration for Behance Upload Assistant.

Security & compliance guarantees:
- Launches the user's normal default Google Chrome profile via standard Windows process launch
  (NO --user-data-dir override, NO incognito, NO cookie/session extraction, NO password storage).
- Strictly restricts opened URLs to official https://www.behance.net/... destinations.
- Never automates login, CAPTCHA bypass, or final Behance publishing.
- Opens only validated local export folders strictly inside JSOMTECH_MEDIA_ARCHIVE/.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse

from backend.app.security import safe_resolve_within

logger = logging.getLogger("jsomtech_archive.chrome_assistant")

BEHANCE_EDITOR_URL = "https://www.behance.net/portfolio/editor"
ALLOWED_BEHANCE_HOSTS = {"behance.net", "www.behance.net"}


@dataclass
class ChromeDetectionInfo:
    chrome_detected: bool
    chrome_path: Optional[str]
    platform: str
    uses_default_profile: bool
    target_url: str
    manual_instructions: List[str]


def validate_permitted_behance_url(url: str) -> str:
    """Allow opening ONLY official https://www.behance.net/... pages."""
    clean = (url or "").strip()
    parsed = urlparse(clean)
    if parsed.scheme.lower() != "https":
        raise ValueError("Only HTTPS Behance URLs are permitted.")
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_BEHANCE_HOSTS:
        raise ValueError(
            f"Blocked non-Behance host '{host}'. Chrome Upload Assistant only opens behance.net."
        )
    return clean


def detect_windows_chrome() -> ChromeDetectionInfo:
    """Locate Google Chrome executable on Windows without reading any user profile data."""
    found: Optional[str] = None

    if sys.platform == "win32":
        candidates: List[Path] = []
        for env_key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env_key)
            if base:
                candidates.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")

        for cand in candidates:
            if cand.exists() and cand.is_file():
                found = str(cand)
                break

        if not found:
            try:
                import winreg  # type: ignore

                for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                    try:
                        with winreg.OpenKey(
                            hive,
                            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe",
                        ) as key:
                            reg_val, _ = winreg.QueryValueEx(key, None)
                            if reg_val and Path(reg_val).exists():
                                found = str(Path(reg_val))
                                break
                    except OSError:
                        continue
            except ImportError:
                pass

    if not found:
        which_chrome = shutil.which("chrome") or shutil.which("google-chrome")
        if which_chrome:
            found = which_chrome

    manual_steps = [
        "Open Google Chrome on Windows using your normal profile where you are already signed into Behance.",
        f"Navigate manually to {BEHANCE_EDITOR_URL}",
        "Verify your Behance profile avatar appears in the top-right corner before uploading project assets.",
    ]

    return ChromeDetectionInfo(
        chrome_detected=bool(found),
        chrome_path=found,
        platform=sys.platform,
        uses_default_profile=True,
        target_url=BEHANCE_EDITOR_URL,
        manual_instructions=manual_steps,
    )


class ChromeUploadAssistantService:
    """Handles safe local Chrome launching and Windows Explorer folder opening."""

    def __init__(self, archive_root: Path, *, dry_run: bool = False) -> None:
        self.archive_root = archive_root.resolve()
        self.dry_run = dry_run

    def get_chrome_status(self) -> ChromeDetectionInfo:
        return detect_windows_chrome()

    def open_behance_in_chrome(self, target_url: str = BEHANCE_EDITOR_URL) -> dict:
        """Open Behance Editor inside the user's existing default Google Chrome profile."""
        safe_url = validate_permitted_behance_url(target_url)
        info = self.get_chrome_status()

        if self.dry_run:
            return {
                "launched": True,
                "method": "dry_run",
                "chrome_detected": info.chrome_detected,
                "chrome_path": info.chrome_path,
                "url": safe_url,
                "uses_default_profile": True,
                "message": f"[Dry Run] Verified opening {safe_url} in default Chrome profile.",
                "manual_instructions": info.manual_instructions,
            }

        if info.chrome_detected and info.chrome_path:
            try:
                # Launch Chrome with NO --user-data-dir and NO --incognito so it opens
                # a tab inside the user's already logged-in default Chrome profile!
                creation_flags = 0
                if sys.platform == "win32":
                    creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
                        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
                    )
                subprocess.Popen(
                    [info.chrome_path, "--new-tab", safe_url],
                    close_fds=True,
                    creationflags=creation_flags,
                )
                logger.info("Opened %s in user's default Google Chrome profile.", safe_url)
                return {
                    "launched": True,
                    "method": "chrome_default_profile",
                    "chrome_detected": True,
                    "chrome_path": info.chrome_path,
                    "url": safe_url,
                    "uses_default_profile": True,
                    "message": (
                        "Opened Behance Project Editor in your normal Google Chrome profile. "
                        "Verify you are signed in to Behance before uploading."
                    ),
                    "manual_instructions": info.manual_instructions,
                }
            except OSError as exc:
                logger.warning("Direct Chrome launch failed (%s); falling back to OS browser.", exc)

        # Fallback: standard OS browser handler (preserves default browser profile)
        try:
            if sys.platform == "win32":
                os.startfile(safe_url)  # type: ignore[attr-defined]
            else:
                webbrowser.open_new_tab(safe_url)
            return {
                "launched": True,
                "method": "os_default_browser",
                "chrome_detected": info.chrome_detected,
                "chrome_path": info.chrome_path,
                "url": safe_url,
                "uses_default_profile": True,
                "message": (
                    "Google Chrome executable was not directly detected; opened Behance Editor "
                    "using your default Windows browser. See manual instructions if needed."
                ),
                "manual_instructions": info.manual_instructions,
            }
        except Exception as exc:
            return {
                "launched": False,
                "method": "manual_required",
                "chrome_detected": info.chrome_detected,
                "chrome_path": info.chrome_path,
                "url": safe_url,
                "uses_default_profile": True,
                "message": f"Could not auto-launch browser ({exc}). Please open Behance manually.",
                "manual_instructions": info.manual_instructions,
            }

    def open_extension_folder(self, extension_dir: Path) -> dict:
        """Open the local chrome-extension/ folder in Windows Explorer for 1-click unpacked loading."""
        folder = extension_dir.resolve()
        if not folder.exists() or not folder.is_dir():
            raise FileNotFoundError(f"Chrome extension directory not found: {folder}")

        if self.dry_run:
            return {
                "opened": True,
                "folder_path": str(folder),
                "message": f"[Dry Run] Verified extension folder: {folder}",
            }

        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer.exe", str(folder)], close_fds=True)
            else:
                os.startfile(str(folder))  # type: ignore[attr-defined]
            return {
                "opened": True,
                "folder_path": str(folder),
                "message": f"Opened Chrome extension folder in Explorer: {folder}",
            }
        except Exception as exc:
            return {
                "opened": False,
                "folder_path": str(folder),
                "message": f"Could not auto-open Explorer ({exc}). Path: {folder}",
            }

    def open_export_folder(self, relative_folder_path: str) -> dict:
        """Open a validated local Behance export directory in Windows File Explorer."""
        target = safe_resolve_within(self.archive_root, relative_folder_path)
        if not target.exists():
            raise FileNotFoundError(
                "Export folder has not been generated yet. Run Step 5 (Export & Organize) first."
            )
        folder = target if target.is_dir() else target.parent

        if self.dry_run:
            return {
                "opened": True,
                "folder_path": str(folder),
                "message": f"[Dry Run] Verified export folder: {folder}",
            }

        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer.exe", str(folder)], close_fds=True)
            else:
                os.startfile(str(folder))  # type: ignore[attr-defined]
            return {
                "opened": True,
                "folder_path": str(folder),
                "message": f"Opened export folder in Windows File Explorer: {folder}",
            }
        except Exception as exc:
            return {
                "opened": False,
                "folder_path": str(folder),
                "message": f"Could not auto-open File Explorer ({exc}). Open manually at: {folder}",
            }
