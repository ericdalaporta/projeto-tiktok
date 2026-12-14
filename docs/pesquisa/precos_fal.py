"""Pesquisa só de leitura dos modelos candidatos no fal.ai: preço publicado, licença, estado e esquema de entrada.

Nada é gerado e nada é cobrado. Usa duas fontes públicas, sem chave:
  - a API pública de modelos do fal (estado, licença, OpenAPI do endpoint);
  - a página pública de cada modelo, onde o fal mostra "Your request will cost ..." (o mesmo texto da documentação).

Uso:  python docs/pesquisa/precos_fal.py [saida.json]
O resultado alimenta registro.py (MODELOS_VIDEO e MODELOS_VOZ), com a data da conferência.
A API pública limita pedidos por minuto: o script espera entre as chamadas e tenta de novo depois de um 429.
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
from pathlib import Path

import httpx

VIDEO = [
    "fal-ai/longcat-video/distilled/image-to-video/480p",
    "fal-ai/longcat-video/distilled/image-to-video/720p",
    "tbc/mischief-1/image-to-video",
    "wan/v2.6/image-to-video/flash",
    "fal-ai/wan/v2.2-a14b/image-to-video/turbo",
    "fal-ai/wan/v2.2-5b/image-to-video",
    "alibaba/wan-3.0/image-to-video",
    "fal-ai/ltx-2.3-22b/distilled/image-to-video",
    "fal-ai/ltx-2.3/image-to-video/fast",
    "lightricks/ltx-2.5/image-to-video/fast",
    "fal-ai/minimax/hailuo-02-fast/image-to-video",
    "fal-ai/minimax/hailuo-2.3-fast/standard/image-to-video",
    "minimax/h3/image-to-video",
    "kling/v4/flash/image-to-video",
    "fal-ai/kling-video/v2.5-turbo/standard/image-to-video",
    "fal-ai/kling-video/v3/turbo/standard/image-to-video",
    "fal-ai/kling-video/v3/standard/image-to-video",
    "bytedance/seedance-2.0/mini/image-to-video",
    "bytedance/seedance-2.5/flash/image-to-video",
    "fal-ai/creatify/aurora",
]
VOZ = [
    "elevenlabs/tts/eleven-v4-turbo",
    "elevenlabs/tts/eleven-v4",
    "fal-ai/elevenlabs/tts/turbo-v2.5",
    "fal-ai/elevenlabs/tts/multilingual-v2",
    "fal-ai/elevenlabs/tts/eleven-v3",
]
API = "https://api.fal.ai/v1/models"
PAGINA = "https://fal.ai/models/{}"
CAMPOS = ("duration", "num_frames", "fps", "frames_per_second", "resolution", "aspect_ratio", "image_url",
          "start_image_url", "end_image_url", "first_frame_url", "image_urls", "negative_prompt", "generate_audio",
          "camera_fixed", "enable_prompt_expansion", "voice", "language_code", "speed", "prompt")


def pedir(cliente: httpx.Client, url: str, **kw) -> httpx.Response:
    for tentativa in range(6):
        r = cliente.get(url, **kw)
        if r.status_code != 429:
            return r
        time.sleep(10 * (tentativa + 1))
    return r


def preco_da_pagina(texto: str) -> str:
    """O primeiro parágrafo de preço que a página mostra (o do endpoint aberto)."""
    m = re.search(r"<p>(Your request will cost.*?)</p>", texto, re.S) or \
        re.search(r"<p>([^<]*(?:per|/)\s*<strong>[^<]*(?:second|character|minute)[^<]*</strong>.*?)</p>", texto, re.S)
    if not m:
        m2 = re.search(r'pricingInfoOverride\\":\\"(.*?)\\"', texto)
        return html.unescape(m2.group(1)).replace("**", "") if m2 else ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).strip()


def cobranca_da_pagina(texto: str, eid: str) -> dict:
    """A cobrança estruturada que a página pública traz ("publicEndpointBilling": unidade e preço em US$) e o mínimo
    de unidades cobradas, quando informado."""
    m = re.search(r'publicEndpointBilling\\":\{\\"endpoint\\":\\"' + re.escape(eid) +
                  r'\\",\\"billing_unit\\":\\"(.*?)\\",\\"price\\":([0-9.eE-]+)', texto)
    minimo = re.search(r'minimumUnits\\":([0-9.]+|null)', texto)
    out = {"unidade": m.group(1), "preco_usd": m.group(2)} if m else {}
    if minimo and minimo.group(1) != "null":
        out["minimo_unidades"] = minimo.group(1)
    return out


def campos_de(openapi: dict) -> dict:
    schemas = (openapi.get("components") or {}).get("schemas") or {}
    entrada = next((v for k, v in schemas.items() if k.lower().endswith("input")), {})
    out = {}
    for nome, spec in (entrada.get("properties") or {}).items():
        if nome not in CAMPOS:
            continue
        resumo = {k: spec.get(k) for k in ("enum", "default", "minimum", "maximum", "type") if spec.get(k) is not None}
        for parte in spec.get("anyOf") or []:
            for k in ("enum", "minimum", "maximum", "type"):
                if parte.get(k) is not None and k not in resumo:
                    resumo[k] = parte[k]
        if "$ref" in spec or spec.get("allOf"):
            ref = (spec.get("$ref") or (spec.get("allOf") or [{}])[0].get("$ref") or "").split("/")[-1]
            alvo = schemas.get(ref) or {}
            for k in ("enum", "default"):
                if alvo.get(k) is not None and k not in resumo:
                    resumo[k] = alvo[k]
        out[nome] = resumo
    return {"campos": out, "obrigatorios": entrada.get("required") or []}


def main() -> None:
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("fal_candidatos.json")
    resultado = {"conferido_em": time.strftime("%Y-%m-%d"), "fonte": "API pública de modelos do fal e página pública "
                 "de cada modelo (sem chave, sem geração)", "modelos": {}}
    with httpx.Client(timeout=60, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (pesquisa de precos)"}) as c:
        for grupo, ids in (("video", VIDEO), ("voz", VOZ)):
            for eid in ids:
                item: dict = {"grupo": grupo}
                r = pedir(c, API, params={"endpoint_id": eid, "expand": "openapi-3.0"})
                modelos = (r.json().get("models") or []) if r.status_code == 200 else []
                if not modelos:
                    item["erro"] = f"API de modelos respondeu {r.status_code} ou não achou o endpoint"
                else:
                    m = modelos[0]
                    meta = m.get("metadata") or {}
                    item.update(estado=meta.get("status"), licenca=meta.get("license_type"),
                                nome=meta.get("display_name"), categoria=meta.get("category"),
                                aposenta=m.get("retires_at") or meta.get("retires_at"),
                                descricao=(meta.get("description") or "")[:400], **campos_de(m.get("openapi") or {}))
                time.sleep(3)
                p = pedir(c, PAGINA.format(eid))
                item["preco_publicado"] = preco_da_pagina(p.text) if p.status_code == 200 else f"página {p.status_code}"
                item["cobranca"] = cobranca_da_pagina(p.text, eid) if p.status_code == 200 else {}
                resultado["modelos"][eid] = item
                print(eid, "|", item.get("estado"), "|", item.get("licenca"), "|", item["cobranca"], "|",
                      item["preco_publicado"][:120])
                time.sleep(3)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), "utf-8")
    print("salvo em", destino)
    # o retrato que o app usa em execução (estado e licença): vai junto no Docker e no instalador, que não levam docs/
    retrato = {"conferido_em": resultado["conferido_em"], "fonte": "docs/pesquisa/precos_fal.py (API pública de modelos "
               "do fal, só leitura)", "modelos": {e: {"estado": x.get("estado"), "licenca": x.get("licenca")}
                                                   for e, x in resultado["modelos"].items()}}
    app = Path(__file__).resolve().parents[2] / "providers" / "fal_verificado.json"
    app.write_text(json.dumps(retrato, ensure_ascii=False, indent=1), "utf-8")
    print("retrato do app em", app)


if __name__ == "__main__":
    main()
