"""Security utilities: secret encryption, log redaction, URL & path validation."""

from __future__ import annotations

import ipaddress
import logging
import os
import re
import socket
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken

# Official Meta / Facebook CDN host suffixes authorized for image downloads
ALLOWED_IMAGE_HOST_SUFFIXES: tuple[str, ...] = (
    "fbcdn.net",
    "facebook.com",
    "fbsbx.com",
    "fb.com",
    "cdninstagram.com",
    "akamaihd.net",
)

ALLOWED_GRAPH_HOSTS: tuple[str, ...] = (
    "graph.facebook.com",
)

_SECRET_PATTERNS = [
    re.compile(r"(access_token=)([^&\s\"']+)", re.IGNORECASE),
    re.compile(r"(appsecret_proof=)([^&\s\"']+)", re.IGNORECASE),
    re.compile(r"(client_secret=)([^&\s\"']+)", re.IGNORECASE),
    re.compile(r"(Bearer\s+)([A-Za-z0-9\-._~+/]+=*)", re.IGNORECASE),
    re.compile(r"\b(EAA[A-Za-z0-9]{20,})\b"),
]


class SecretRedactionFilter(logging.Filter):
    """Logging filter that strips access tokens and secrets before emission."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_text(a) if isinstance(a, str) else a for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_text(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def redact_text(text: str) -> str:
    """Remove sensitive token values from log lines or error strings."""
    cleaned = text
    for pattern in _SECRET_PATTERNS:
        if pattern.groups == 2:
            cleaned = pattern.sub(r"\1[REDACTED]", cleaned)
        else:
            cleaned = pattern.sub("[REDACTED_TOKEN]", cleaned)
    return cleaned


def mask_secret(secret: Optional[str]) -> str:
    """Return a safe display preview without exposing the secret value."""
    if not secret:
        return ""
    s = secret.strip()
    if len(s) <= 8:
        return "•" * max(4, len(s))
    return f"{s[:4]}{'•' * 8}{s[-4:]}"


class SecretVault:
    """Encrypts and decrypts locally stored Meta credentials using Fernet."""

    def __init__(self, key_file: Path) -> None:
        self.key_file = key_file
        self._fernet = self._load_or_create_fernet()

    def _load_or_create_fernet(self) -> Fernet:
        self.key_file.parent.mkdir(parents=True, exist_ok=True)
        if self.key_file.exists():
            key = self.key_file.read_bytes().strip()
        else:
            key = Fernet.generate_key()
            self.key_file.write_bytes(key)
            try:
                os.chmod(self.key_file, 0o600)
            except OSError:
                # Windows permissions handled by user profile ACLs
                pass
        return Fernet(key)

    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            return ""
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: Optional[str]) -> str:
        if not ciphertext:
            return ""
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError):
            return ""


def sanitize_filename_component(value: str, max_length: int = 48) -> str:
    """Produce a safe filesystem token containing only ASCII alphanumerics and underscores."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", str(value or "").strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_-")
    if not cleaned:
        cleaned = "ITEM"
    return cleaned[:max_length]


def sanitize_extension(ext: str) -> str:
    """Normalize and validate an image extension."""
    allowed = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff"}
    clean = (ext or "").strip().lower()
    if not clean.startswith("."):
        clean = f".{clean}"
    if clean == ".jpeg":
        return ".jpg"
    return clean if clean in allowed else ".jpg"


def safe_resolve_within(base_dir: Path, relative_or_target: str | Path) -> Path:
    """Resolve a path and guarantee it stays strictly inside base_dir (prevents path traversal)."""
    base = base_dir.resolve()
    raw = Path(relative_or_target)
    candidate = raw.resolve() if raw.is_absolute() else (base / raw).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise ValueError("Path traversal attempt blocked: target outside archive root.") from exc
    return candidate


def _is_host_allowed(hostname: str, allowed_suffixes: Iterable[str]) -> bool:
    host = hostname.lower().rstrip(".")
    for suffix in allowed_suffixes:
        s = suffix.lower().lstrip(".")
        if host == s or host.endswith(f".{s}"):
            return True
    return False


def _is_private_or_loopback_ip(hostname: str) -> bool:
    try:
        ip = ipaddress.ip_address(hostname)
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
    except ValueError:
        return False


def validate_download_url(
    url: str,
    *,
    allowed_suffixes: Iterable[str] = ALLOWED_IMAGE_HOST_SUFFIXES,
    allow_any_https: bool = False,
) -> str:
    """Validate that an image download URL uses HTTPS and an authorized Meta CDN domain."""
    if not url or not isinstance(url, str):
        raise ValueError("Download URL is empty.")

    parsed = urlparse(url.strip())
    if parsed.scheme.lower() != "https":
        raise ValueError(f"Blocked non-HTTPS download URL scheme: {parsed.scheme!r}")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise ValueError("Download URL has no valid hostname.")

    if hostname in {"localhost", "127.0.0.1", "::1"} or _is_private_or_loopback_ip(hostname):
        raise ValueError("Blocked download URL targeting local/private network address.")

    if not allow_any_https and not _is_host_allowed(hostname, allowed_suffixes):
        raise ValueError(
            f"Blocked unauthorized download host '{hostname}'. Only official Meta CDN hosts are permitted."
        )

    return url.strip()


def validate_graph_paging_url(url: str) -> str:
    """Validate that a paging.next URL stays strictly on https://graph.facebook.com."""
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() != "https":
        raise ValueError("Graph API paging URL must use HTTPS.")
    hostname = (parsed.hostname or "").strip().lower()
    if hostname not in ALLOWED_GRAPH_HOSTS:
        raise ValueError(f"Blocked non-Graph-API paging host: {hostname!r}")
    return url.strip()


def validate_graph_api_version(version: str) -> str:
    """Ensure Graph API version matches Meta format (e.g. v22.0)."""
    clean = (version or "").strip()
    if not clean:
        raise ValueError("Graph API version cannot be empty.")
    if not clean.startswith("v"):
        clean = f"v{clean}"
    if not re.fullmatch(r"v\d{1,2}\.\d{1,2}", clean):
        raise ValueError(f"Invalid Meta Graph API version format: {version!r}. Expected e.g. 'v22.0'.")
    return clean


def resolve_safe_hostname_check(hostname: str) -> bool:
    """Optional DNS check helper confirming hostname does not resolve to private IP."""
    try:
        infos = socket.getaddrinfo(hostname, 443)
        for info in infos:
            ip_str = info[4][0]
            if _is_private_or_loopback_ip(ip_str):
                return False
        return True
    except OSError:
        return True
