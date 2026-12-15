"""Pesquisa só de leitura para o modo Moda: provadores virtuais (try-on), modelos de quadro de referência (pessoa
vestindo a peça) e modelos de vídeo com referência no fal.ai. Preço publicado, licença, estado e campos de entrada.

Nada é gerado e nada é cobrado (API pública de modelos + página pública de cada modelo, sem chave).
Uso:  python docs/pesquisa/moda_fal.py [saida.json]   (padrão: docs/pesquisa/moda_fal.json)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
import precos_fal as base  # noqa: E402

TRYON = [
    "fal-ai/fashn/tryon/v1.6", "fal-ai/fashn/tryon/v1.5", "google/virtual-try-on", "bria/fibo-edit-1.5/virtual-try-on",
    "fal-ai/flux-pro/v1/vto", "fal-ai/image-apps-v2/virtual-try-on", "fal-ai/flux-2-lora-gallery/virtual-tryon",
    "fal-ai/kling/v1-5/kolors-virtual-try-on",
]
QUADRO = [  # gerar uma pessoa adulta fictícia vestindo a peça (edição com referência) ou a pessoa de base
    "fal-ai/flux-2/flash/edit", "bytedance/seedream/v5/flash/edit", "fal-ai/nano-banana/edit", "fal-ai/flux-2/flash",
]
VIDEO_REF = [  # animar o quadro: os 720p dos planos e modelos com várias referências
    "fal-ai/longcat-video/distilled/image-to-video/720p", "tbc/mischief-1/image-to-video",
    "minimax/h3-max/reference-to-video", "fal-ai/ltx-2.3/image-to-video/fast",
]
CAMPOS_EXTRA = ("model_image", "garment_image", "human_image_url", "garment_image_url", "person_image_url",
                "category", "mode", "garment_photo_type", "num_samples", "output_format", "image_size", "seed",
                "reference_image_urls", "subject_image_url", "segmentation_free", "moderation_level")


def main() -> None:
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("moda_fal.json")
    base.CAMPOS = tuple(base.CAMPOS) + CAMPOS_EXTRA
    out = {"conferido_em": time.strftime("%Y-%m-%d"), "fonte": "API pública de modelos do fal e página pública de "
           "cada modelo (sem chave, sem geração)", "modelos": {}}
    with httpx.Client(timeout=60, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (pesquisa de precos)"}) as c:
        for grupo, ids in (("tryon", TRYON), ("quadro", QUADRO), ("video", VIDEO_REF)):
            for eid in ids:
                item: dict = {"grupo": grupo}
                r = base.pedir(c, base.API, params={"endpoint_id": eid, "expand": "openapi-3.0"})
                modelos = (r.json().get("models") or []) if r.status_code == 200 else []
                if modelos:
                    m = modelos[0]
                    meta = m.get("metadata") or {}
                    item.update(estado=meta.get("status"), licenca=meta.get("license_type"),
                                nome=meta.get("display_name"), descricao=(meta.get("description") or "")[:400],
                                **base.campos_de(m.get("openapi") or {}))
                else:
                    item["erro"] = f"API de modelos respondeu {r.status_code} ou não achou o endpoint"
                time.sleep(2)
                p = base.pedir(c, base.PAGINA.format(eid))
                item["preco_publicado"] = base.preco_da_pagina(p.text) if p.status_code == 200 else f"página {p.status_code}"
                item["cobranca"] = base.cobranca_da_pagina(p.text, eid) if p.status_code == 200 else {}
                out["modelos"][eid] = item
                print(eid, "|", item.get("estado"), "|", item.get("licenca"), "|", item["cobranca"], "|",
                      item["preco_publicado"][:140])
                time.sleep(2)
    destino.write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8")
    print("salvo em", destino)


if __name__ == "__main__":
    main()
