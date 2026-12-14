"""Your library, kept on this computer: a SQLite index plus the files themselves."""

from __future__ import annotations

import contextvars
import json
import mimetypes
import os
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator, Optional

import hosted

DATA = Path(os.environ.get("DATA_DIR") or Path(__file__).parent / "data").resolve()
FILES = DATA / "files"
FILE_NAME = re.compile(r"^[0-9a-f]{32}\.[a-z0-9]{2,5}$")
EXTENSIONS = {
    "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif", "image/avif": "avif",
    "image/heic": "heic", "image/heif": "heif", "video/mp4": "mp4", "video/webm": "webm", "video/quicktime": "mov",
    "audio/mpeg": "mp3", "audio/wav": "wav", "audio/x-wav": "wav", "audio/mp4": "m4a", "audio/aac": "aac",
    "audio/ogg": "ogg", "audio/flac": "flac", "audio/webm": "weba",
}
TYPES = {ext: kind for kind, ext in EXTENSIONS.items()}

_lock = threading.Lock()

# Hosted for several people (see hosted.py): whose library this request works with, and what to set up for a new one
tenant: contextvars.ContextVar[str] = contextvars.ContextVar("library_tenant", default="")
tenant_hooks: list[Callable[[], None]] = []
save_hooks: list[Callable[[str], None]] = []          # chamadas com o nome de cada arquivo novo (dono no modo web)
_known_tenants: set[str] = set()


def data_dir() -> Path:
    """Where the current library's databases are: the data folder itself, or a visitor's own folder when hosted."""
    if not hosted.HOSTED:
        return DATA
    return DATA / "tenants" / (tenant.get() or hosted.NO_KEY)


def ensure_tenant(name: str) -> None:
    """Create a visitor's library the first time this process sees them."""
    if not hosted.HOSTED or name in _known_tenants:
        return
    token = tenant.set(name)
    try:
        data_dir().mkdir(parents=True, exist_ok=True)
        _create_tables()
        for hook in tenant_hooks:
            hook()
    finally:
        tenant.reset(token)
    _known_tenants.add(name)


def used_bytes() -> int:
    """What the current library's files take up."""
    names: set[str] = set()
    with _db() as conn:
        for row in conn.execute("SELECT media FROM creations"):
            names.update(str(u).rsplit("/", 1)[-1] for u in json.loads(row["media"] or "[]"))
        names.update(r["file"] for r in conn.execute("SELECT file FROM uploads"))
        names.update(r["sample"] for r in conn.execute("SELECT sample FROM voices"))
    total = 0
    for name in names:
        path = file_path(name)
        total += path.stat().st_size if path else 0
    return total


class LibraryError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    with _lock:
        conn = sqlite3.connect(data_dir() / "library.db")
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()


def init() -> None:
    FILES.mkdir(parents=True, exist_ok=True)
    if not hosted.HOSTED:
        _create_tables()


def _create_tables() -> None:
    with _db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS creations (
                id TEXT PRIMARY KEY, ts TEXT NOT NULL, provider TEXT NOT NULL, mode TEXT NOT NULL, model TEXT NOT NULL,
                status INTEGER NOT NULL, running INTEGER NOT NULL DEFAULT 0, prompt TEXT NOT NULL DEFAULT '', error TEXT,
                params TEXT, tool TEXT NOT NULL DEFAULT '', job_id TEXT, media TEXT NOT NULL DEFAULT '[]');
            CREATE INDEX IF NOT EXISTS creations_job ON creations (job_id);
            CREATE TABLE IF NOT EXISTS uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT, file TEXT NOT NULL, media_type TEXT NOT NULL, filename TEXT,
                created_at TEXT NOT NULL, in_drive INTEGER NOT NULL DEFAULT 0, folder_id TEXT);
            CREATE TABLE IF NOT EXISTS folders (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, parent_id TEXT, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS voices (
                id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL, name TEXT NOT NULL, voice TEXT NOT NULL,
                model TEXT NOT NULL, sample TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workflows (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, steps TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        """)
        # an image request that was still open when the app stopped cannot be picked up again
        conn.execute("UPDATE creations SET running = 0, status = 500, error = 'Interrupted: the app was restarted.' "
                     "WHERE running = 1")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── files ────────────────────────────────────────────────────────────────────────────────
def save_file(content: bytes, content_type: str, fallback_ext: str = "bin") -> str:
    """Store the bytes under a new random name; returns the URL this app serves them at."""
    ext = EXTENSIONS.get(content_type.split(";")[0].strip().lower(), fallback_ext)
    if hosted.HOSTED and used_bytes() + len(content) > hosted.QUOTA_BYTES:
        raise LibraryError(413, f"Your storage is full ({hosted.QUOTA_BYTES // 2**20} MB). Delete some creations or "
                                "uploads to make room.")
    name = f"{uuid.uuid4().hex}.{ext}"
    partial = FILES / (name + ".part")
    partial.write_bytes(content)
    partial.replace(FILES / name)
    for hook in save_hooks:
        hook(name)
    return f"/files/{name}"


def file_path(url_or_name: str) -> Optional[Path]:
    name = url_or_name.rsplit("/", 1)[-1]
    if not FILE_NAME.match(name):
        return None
    path = FILES / name
    return path if path.is_file() else None


def content_type_of(path: Path) -> str:
    ext = path.suffix.lstrip(".")
    return TYPES.get(ext) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
