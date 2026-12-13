"""Helpers the direct providers share: calling an API, catalog rows, picture sizes, reference files and audio."""

from __future__ import annotations

import base64
import io
import re
import struct
from pathlib import Path
from typing import Optional

import httpx

from .base import Output, ProviderError

TIMEOUT = httpx.Timeout(300.0, connect=15.0)
MAX_INLINE_MB = 20


def message(name: str, data: object, status: int) -> str:
    """The provider's own error text, or a plain one for the status."""
    text = ""
    if isinstance(data, dict):
        err = data.get("error") if "error" in data else data.get("detail") or data.get("message")
        if isinstance(err, dict):
            text = err.get("message") or err.get("detail") or ""
        elif isinstance(err, list) and err and isinstance(err[0], dict):
            text = err[0].get("msg") or ""
        elif isinstance(err, str):
            text = err
    if status in (401, 403) and not text:
        return f"{name} did not accept this key."
    if status == 401:
        return f"{name} did not accept this key: {text}"[:400]
    if status == 402:
        return f"Your {name} balance is too low for this. {text}".strip()[:400]
    if status == 429:
        return f"{name} says you reached a rate or usage limit. Wait a little or check your plan. {text}".strip()[:400]
    return str(text or f"{name} returned an error ({status}).")[:400]


async def call(name: str, method: str, url: str, *, headers: dict, timeout=TIMEOUT, **kwargs) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            return await client.request(method, url, headers=headers, **kwargs)
    except httpx.HTTPError as exc:
        raise ProviderError(f"Could not reach {name}") from exc


def body_of(response: httpx.Response) -> dict:
    try:
        data = response.json()
    except ValueError:
        return {}
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict) and "error" in data[0]:
        return data[0]   # Gemini's OpenAI-compatible endpoint sends its errors as a one-item list
    return data if isinstance(data, dict) else {"data": data}


async def ok_json(name: str, method: str, url: str, *, headers: dict, **kwargs) -> dict:
    response = await call(name, method, url, headers=headers, **kwargs)
    data = body_of(response)
    if response.status_code >= 400:
        raise ProviderError(message(name, data, response.status_code), response.status_code)
    return data


async def ok_bytes(name: str, method: str, url: str, *, headers: dict, **kwargs) -> tuple[bytes, str]:
    response = await call(name, method, url, headers=headers, **kwargs)
    kind = response.headers.get("content-type", "").split(";")[0]
    if response.status_code >= 400 or kind.endswith("json"):
        raise ProviderError(message(name, body_of(response), response.status_code), response.status_code or 502)
    return response.content, kind


# ── catalog rows (the shape the pickers read; see openrouter.py) ─────────────────────────
def usd(x: float) -> str:
    return f"${x:.4f}".rstrip("0").rstrip(".") if x < 1 else f"${x:.2f}"


def image_row(name: str, slug: str, label: str, creator: str, *, price: Optional[float] = None, price_text: str = "",
              ratios: Optional[list] = None, refs: int = 0, text: bool = True, key: str = "") -> dict:
    """`price`: USD per picture when known. `price_text` overrides it (e.g. "Free tier (limited)")."""
    modes = (["text_to_image"] if text else []) + (["reference_to_image"] if refs else [])
    return {"key": key or re.sub(r"[^a-z0-9]", "", label.lower()), "label": label, "creator": creator, "providers": [{
        "slug": slug, "provider": name, "modes": modes, "price": price_text or (f"{usd(price)}/image" if price else None),
        "price_value": price, "end_image": False, "ratios": ratios, "img_tiers": [], "img_qualities": [],
        "custom_size": "", "durations": None, "ref_max_total_secs": None, "resolutions": [], "res_prices": None,
        "ref_video_billed": False, "default_resolution": None, "img_formats": [], "img_backgrounds": [],
        "img_format_text_only": False, "ref_max": refs}]}


def video_row(name: str, slug: str, label: str, creator: str, *, per_second: Optional[float] = None, price_text: str = "",
              durations: Optional[list] = None, ratios: Optional[list] = None, resolutions: Optional[list] = None,
              image: bool = False, text: bool = True, audio: bool = False, key: str = "") -> dict:
    modes = (["text_to_video"] if text else []) + (["image_to_video"] if image else [])
    resolutions = resolutions or []
    return {"key": key or re.sub(r"[^a-z0-9]", "", label.lower()), "label": label, "creator": creator, "providers": [{
        "slug": slug, "provider": name, "modes": modes,
        "price": price_text or (f"from {usd(per_second)}/s" if per_second else None), "price_value": per_second,
        "end_image": False, "ratios": ratios, "img_tiers": [], "img_qualities": [], "custom_size": "",
        "durations": [float(d) for d in durations] if durations else None, "ref_max_total_secs": None,
        "resolutions": resolutions, "res_prices": {r: per_second for r in resolutions} if per_second and resolutions else None,
        "ref_video_billed": False, "default_resolution": resolutions[0] if resolutions else None, "_audio": audio,
        "_seed": False}]}


def caps_from(rows: list[dict], slug: str) -> dict:
    for row in rows:
        for host in row["providers"]:
            if host["slug"] == slug:
                return {"image": "image_to_video" in host["modes"], "refs": False, "end_image": False,
                        "durations": host["durations"], "fixed_duration": bool(host["durations"]) and len(host["durations"]) == 1}
    return {}


# ── sizes ────────────────────────────────────────────────────────────────────────────────
def ratio_of(body: dict, default: str = "1:1") -> str:
    value = str(body.get("aspect_ratio") or "")
    return value if re.fullmatch(r"\d+:\d+", value) else default


def size_for(ratio: str, area: int = 1024 * 1024, multiple: int = 64) -> tuple[int, int]:
    """Width and height near `area` pixels for a ratio such as "16:9", rounded to `multiple`."""
    w, h = (int(x) for x in ratio.split(":"))
    height = (area * h / w) ** 0.5
    width = height * w / h
    return max(multiple, round(width / multiple) * multiple), max(multiple, round(height / multiple) * multiple)


def nearest(ratio: str, choices: dict) -> str:
    """The choice (a key like "16:9") closest to `ratio`."""
    w, h = (int(x) for x in ratio.split(":"))
    target = w / h
    return min(choices, key=lambda r: abs(int(r.split(":")[0]) / int(r.split(":")[1]) - target))


# ── reference files ──────────────────────────────────────────────────────────────────────
def data_url(path: Path, content_type: str) -> str:
    if path.stat().st_size > MAX_INLINE_MB * 2**20:
        raise ProviderError(f"A reference file can be at most {MAX_INLINE_MB} MB here.", 400)
    return f"data:{content_type};base64,{base64.b64encode(path.read_bytes()).decode()}"


async def read_ref(url: str) -> tuple[bytes, str]:
    """The bytes of a reference: a data URL (what publish_file makes) or a web link."""
    if url.startswith("data:"):
        head, _, payload = url.partition(",")
        return base64.b64decode(payload), head[5:].split(";")[0] or "application/octet-stream"
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
        response = await client.get(url)
    if response.status_code >= 400:
        raise ProviderError("A reference file could not be read.", 400)
    return response.content, response.headers.get("content-type", "application/octet-stream").split(";")[0]


def ref_urls(body: dict, kind: str = "image_url") -> list[str]:
    found = [r[kind]["url"] for r in body.get("input_references") or []
             if isinstance(r, dict) and r.get("type") == kind and isinstance(r.get(kind), dict) and r[kind].get("url")]
    if kind == "image_url" and body.get("start_image_url"):
        found.insert(0, body["start_image_url"])
    return found


def b64_output(data: str, content_type: str = "image/png") -> Output:
    return Output(content=base64.b64decode(data), content_type=content_type)


# ── audio ────────────────────────────────────────────────────────────────────────────────
def wav(pcm: bytes, rate: int = 24000, channels: int = 1, bits: int = 16) -> bytes:
    """Raw PCM (what Gemini speech returns) wrapped as a .wav file."""
    out = io.BytesIO()
    block = channels * bits // 8
    out.write(b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt ")
    out.write(struct.pack("<IHHIIHH", 16, 1, channels, rate, rate * block, block, bits))
    out.write(b"data" + struct.pack("<I", len(pcm)) + pcm)
    return out.getvalue()


def segments_from_words(words: list[dict], gap: float = 0.8, longest: float = 12.0) -> list[dict]:
    """Group timed words into sentence-like segments: {start, end, text}."""
    segments: list[dict] = []
    current: Optional[dict] = None
    for w in words:
        text, start, end = str(w.get("text") or w.get("word") or ""), w.get("start"), w.get("end")
        if start is None or end is None or not text.strip():
            if current and text:
                current["text"] += text
            continue
        if current and (start - current["end"] > gap or end - current["start"] > longest
                        or current["text"].rstrip().endswith((".", "?", "!"))):
            segments.append(current)
            current = None
        if current is None:
            current = {"start": float(start), "end": float(end), "text": text.strip()}
        else:
            current["text"] += ("" if text.startswith(" ") else " ") + text.strip()
            current["end"] = float(end)
    if current:
        segments.append(current)
    return segments
