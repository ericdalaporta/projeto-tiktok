"""API keys saved on this computer, one per provider.

Windows: each key is encrypted with DPAPI (CryptProtectData), so only the same Windows user on the same computer can
read it back. Elsewhere the file is only readable by your user (0600). The keys never go to the page: the page sees
the provider, whether a key is saved and its last four characters.

The hosted site does not use this file: each visitor's keys stay in their own browser's cookies."""

from __future__ import annotations

import base64
import json
import os
import sys
import threading
import time
from pathlib import Path

import library

_LOCK = threading.Lock()
FILE = "keys.json"


def _path() -> Path:
    return library.data_dir() / FILE


# ── Windows DPAPI ────────────────────────────────────────────────────────────────────────
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def _dpapi(data: bytes, protect: bool) -> bytes:
        crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
        buf = ctypes.create_string_buffer(data, len(data))
        src, out = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), _Blob()
        call = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
        if not call(ctypes.byref(src), None, None, None, None, 0x1, ctypes.byref(out)):   # 0x1: no UI
            raise OSError("DPAPI failed")
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            kernel32.LocalFree(out.pbData)

    def _seal(key: str) -> dict:
        return {"dpapi": base64.b64encode(_dpapi(key.encode(), True)).decode()}

    def _open(entry: dict) -> str:
        if "dpapi" in entry:
            return _dpapi(base64.b64decode(entry["dpapi"]), False).decode()
        return str(entry.get("plain") or "")
else:
    def _seal(key: str) -> dict:
        return {"plain": key}

    def _open(entry: dict) -> str:
        return str(entry.get("plain") or "")


def _read() -> dict:
    try:
        data = json.loads(_path().read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(data: dict) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def get(provider_id: str) -> str:
    entry = _read().get(provider_id)
    if not isinstance(entry, dict):
        return ""
    try:
        return _open(entry)
    except (OSError, ValueError):
        return ""


def info(provider_id: str) -> dict:
    """What the page may know: saved or not, when, and whether it worked when it was last checked."""
    entry = _read().get(provider_id)
    if not isinstance(entry, dict):
        return {}
    return {k: entry.get(k) for k in ("saved_at", "checked_at", "ok", "message")}


def put(provider_id: str, key: str) -> None:
    with _LOCK:
        data = _read()
        data[provider_id] = {**_seal(key), "saved_at": int(time.time()), "checked_at": int(time.time()), "ok": True,
                             "message": ""}
        _write(data)


def mark(provider_id: str, ok: bool, message: str = "") -> None:
    with _LOCK:
        data = _read()
        if isinstance(data.get(provider_id), dict):
            data[provider_id].update(checked_at=int(time.time()), ok=ok, message=message[:300])
            _write(data)


def remove(provider_id: str) -> None:
    with _LOCK:
        data = _read()
        if data.pop(provider_id, None) is not None:
            _write(data)


def saved() -> list[str]:
    return [k for k, v in _read().items() if isinstance(v, dict)]
