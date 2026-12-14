"""Copy results into the library."""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from urllib.parse import urlparse

import httpx

import library
from providers import Provider, ProviderError
from providers.base import Output

log = logging.getLogger("open-higgsfield")
_collecting: dict[str, asyncio.Lock] = {}


MAX_DOWNLOAD = 400 * 1024 * 1024      # a result bigger than this is refused (no provider here makes files this big)


async def keep(output: Output, fallback_ext: str, strict: bool = False) -> str:
    """Copy one result into the library. If it cannot be downloaded now, keep the provider's link — or, with
    `strict`, raise (the caller needs a local file and can retry the download later without a new generation)."""
    if output.content is not None:
        return library.save_file(output.content, output.content_type, fallback_ext)
    if urlparse(output.url or "").scheme not in ("http", "https"):
        raise ProviderError("The provider returned a result that is not a web link")
    content, kind = b"", ""
    for attempt in range(1, 4):   # a freshly made file may take a moment to be there
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=15.0), follow_redirects=True) as client:
                async with client.stream("GET", output.url) as response:
                    response.raise_for_status()
                    if int(response.headers.get("content-length") or 0) > MAX_DOWNLOAD:
                        raise ProviderError("O resultado do provedor é grande demais.", 502)
                    parts, size = [], 0
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > MAX_DOWNLOAD:
                            raise ProviderError("O resultado do provedor é grande demais.", 502)
                        parts.append(chunk)
                    content, kind = b"".join(parts), response.headers.get("content-type", "")
            break
        except httpx.HTTPError as exc:
            if attempt == 3:
                log.warning("could not download a result (%s)", type(exc).__name__)
                if strict:
                    raise ProviderError("Não foi possível baixar o resultado do provedor agora. Tente de novo: o que já "
                                        "foi gerado é baixado sem nova cobrança.", 502) from None
                return output.url
            await asyncio.sleep(2 * attempt)
    ext = Path(urlparse(output.url).path).suffix.lstrip(".").lower()
    return library.save_file(content, kind, ext if re.fullmatch(r"[a-z0-9]{2,5}", ext) else fallback_ext)


async def collect_video(provider: Provider, key: str, job_id: str) -> dict:
    """Ask the provider about a video job and save what finished. Returns what the page shows."""
    async with _collecting.setdefault(job_id, asyncio.Lock()):
        creation = library.creation_by_job(provider.id, job_id)
        if creation and creation["media"]:
            return {"id": job_id, "status": "completed", "data": [{"url": u} for u in creation["media"]]}
        ask = {"lip_sync": provider.lipsync_status, "face_swap": provider.face_swap_status}.get(
            creation["tool"] if creation else "", provider.video_status)
        status = await ask(key, job_id)
        if status.state == "failed":
            if creation:
                library.finish_creation(creation["id"], error=status.error or "Generation failed")
            return {"id": job_id, "status": "failed", "error": status.error}
        if status.state == "done":
            urls = [await keep(o, "mp4") for o in status.outputs]
            if creation:
                library.finish_creation(creation["id"], media=urls)
            return {"id": job_id, "status": "completed", "data": [{"url": u} for u in urls], **status.extra}
        return {"id": job_id, "status": "queued", **status.extra}


async def publish_local(provider: Provider, key: str, value, cache: dict):
    """Swap this app's own `/files/...` links in a request for links the provider's models can read."""
    if isinstance(value, dict):
        return {k: await publish_local(provider, key, v, cache) for k, v in value.items()}
    if isinstance(value, list):
        return [await publish_local(provider, key, v, cache) for v in value]
    if isinstance(value, str) and re.match(r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?)?/files/", value):
        if value not in cache:
            path = library.file_path(value)
            if not path:
                raise ProviderError("A reference file is no longer in your library. Add it again.", 400)
            cache[value] = await provider.publish_file(key, path, library.content_type_of(path))
        return cache[value]
    return value
