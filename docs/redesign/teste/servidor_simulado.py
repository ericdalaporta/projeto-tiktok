"""SERVIDOR DE TESTE — SIMULAÇÃO. Não é o app de verdade e não deve ser usado para criar nada real.

Roda o Open Higgsfield com o modelo local Z-Image Turbo SIMULADO, para testar as telas sem baixar 6,7 GB, sem GPU, sem
chave e sem gastar créditos. A "imagem" gerada é um degradê sintético com a palavra SIMULAÇÃO nos metadados.

Uso (na pasta do projeto):
    DATA_DIR=/tmp/oh-teste SIM_LOCAL=ready  python docs/redesign/teste/servidor_simulado.py   # porta 8788
SIM_LOCAL: ready | download | downloading | engine | manual   (estado do modelo local)
SIM_FAIL=1  faz a criação falhar com a mensagem real de falta de memória.
SIM_SECONDS=4  quanto tempo a criação simulada leva.
"""
from __future__ import annotations

import asyncio
import os
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import localgen  # noqa: E402
from providers import ProviderError  # noqa: E402
from providers.base import Output  # noqa: E402

STATE = os.environ.get("SIM_LOCAL", "ready")
SLUG = "local/z-image-turbo"
_real_status, _real_installed, _real_ready = localgen.status, localgen.installed, localgen.ready
_progress = {"done": 0}


def _png(w: int, h: int, seed: int) -> bytes:
    rows = b"".join(b"\x00" + bytes(v for x in range(w) for v in ((x * 255 // w + seed) % 256, (y * 255 // h) % 256, 160)) for y in range(h))
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    text = chunk(b"tEXt", b"Comment\x00SIMULACAO - imagem de teste, nao gerada por IA")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + text + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def installed(slug: str) -> bool:
    if slug == SLUG:
        return STATE not in ("engine", "manual")
    return _real_installed(slug)


def ready(slug: str) -> bool:
    return STATE == "ready" if slug == SLUG else _real_ready(slug)


def status(slug: str) -> dict:
    s = _real_status(slug)
    if slug != SLUG:
        return s
    total = s["total_bytes"]
    if STATE == "downloading":
        _progress["done"] = min(total, _progress["done"] + total // 12)
    s.update(ready=STATE == "ready", installed=installed(slug), downloading=STATE == "downloading",
             done_bytes=total if STATE == "ready" else _progress["done"] if STATE == "downloading" else 0)
    s["engine"] = {**s["engine"], "installed": STATE not in ("engine", "manual"), "installable": STATE == "engine",
                   "total_bytes": 32495124 if STATE == "engine" else 0}
    return s


async def generate_image(body: dict) -> list:
    await asyncio.sleep(float(os.environ.get("SIM_SECONDS", "4")))
    if os.environ.get("SIM_FAIL"):
        raise ProviderError("The local model failed. It may have run out of memory: close other apps and try again.")
    sizes = {"1:1": (512, 512), "9:16": (288, 512), "16:9": (512, 288)}
    w, h = sizes.get(str(body.get("aspect_ratio")), (512, 512))
    n = max(1, min(int(body.get("n") or 1), 4))
    return [Output(content=_png(w, h, i * 60), content_type="image/png") for i in range(n)]


def start_download(slug: str) -> None:
    global STATE
    STATE = "downloading"


localgen.installed, localgen.ready, localgen.status = installed, ready, status
localgen.generate_image, localgen.start_download = generate_image, start_download

import app  # noqa: E402

app.localgen = localgen

if __name__ == "__main__":
    import uvicorn
    print("SIMULAÇÃO: Open Higgsfield de teste em http://127.0.0.1:8788 (modelo local simulado:", STATE + ")")
    uvicorn.run(app.app, host="127.0.0.1", port=int(os.environ.get("PORT", "8788")), log_level="warning")
