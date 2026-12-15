"""Guarda na pasta do app o resultado de um provedor (arquivo ou link baixado)."""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from urllib.parse import urlparse

import httpx

import library
from providers import ProviderError
from providers.base import Output

log = logging.getLogger("open-higgsfield")


MAX_DOWNLOAD = 400 * 1024 * 1024      # a result bigger than this is refused (no provider here makes files this big)
MAX_REDIRECTS = 3


def _endereco_publico(host: str) -> bool:
    """Missão 7 (SSRF): o link de resultado vem do provedor; se ele (ou um redirecionamento) apontar para a rede
    interna — localhost, 10.x, 192.168.x, 169.254.x (metadados de nuvem) — o download é recusado. Confere TODOS os
    endereços que o nome resolve."""
    import ipaddress
    import socket
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global or ip.is_multicast:
            return False
    return bool(infos)


async def _so_publico(request: httpx.Request) -> None:
    """Gancho de cada pedido (o primeiro e cada redirecionamento): só https e só endereço público."""
    if request.url.scheme != "https" or not await asyncio.to_thread(_endereco_publico, request.url.host):
        raise ProviderError("O provedor devolveu um link que não é público; o resultado não foi baixado.", 502)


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
            async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=15.0), follow_redirects=True,
                                         max_redirects=MAX_REDIRECTS,
                                         event_hooks={"request": [_so_publico]}) as client:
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

