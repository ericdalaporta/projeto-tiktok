"""Experimento A/B (cena 2 da memória RAM, correção "forma"): PREPARA e confere, não envia nada.

Cria uma CÓPIA do projeto aprovado (o original e o MP4 aprovado não são tocados), marca a correção "forma" na cena 2 e
calcula, com o mesmo código do servidor, o plano de geração e o pedido que iria para a Magic Hour. Só imprime.

Uso:  python docs/experimentos/ab_cena2_preparar.py <id do vídeo aprovado> [<id da cópia já criada>]
"""
from __future__ import annotations

import asyncio
import copy
import json
import os
import sys
import time
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8")

import criador  # noqa: E402

NOME = "[Experimento A/B · cena 2 com correção de forma] "


async def main(vid: str, copia: str | None) -> None:
    original = criador.carregar(vid)
    if copia:
        v = criador.carregar(copia)
    else:
        v = copy.deepcopy(original)
        v["id"] = uuid.uuid4().hex
        v["criado"] = v["atualizado"] = int(time.time())
        v["produto"]["nome"] = NOME + original["produto"]["nome"]
        v["job"] = {}
        v["montagens_anteriores"] = []
        cena = v["roteiro"]["cenas"][1]
        cena["correcao"] = ["forma"]
        cena.pop("so_foto", None)
        criador.salvar(v)
    i = 1
    cena = v["roteiro"]["cenas"][i]
    escolha = await criador.escolher(v, {})
    pedido = [{"etapa": "cena", "cena": cena["id"]}]
    simulado = copy.deepcopy(v)
    criador.preparar_clipes(simulado, escolha, pedido)
    itens = criador.plano(simulado, escolha, "video", pedido)
    t = criador.total(itens)
    video = escolha.get("video") or {}
    print(json.dumps({
        "copia": v["id"], "modo": escolha.get("modo"),
        "modelo": f"{video.get('provider_id')}:{video.get('id')}",
        "segundos_ia": criador.segundos_ia(simulado, i, escolha),
        "itens": [{k: x.get(k) for k in ("rotulo", "cena", "externo", "externo_unidade", "creditos", "usd", "tipo")}
                  for x in itens],
        "total": t,
        "outras_cenas_atuais": [c["clipe"].get("sig") == criador.assinatura_cena(simulado, c, escolha)
                                for k, c in enumerate(simulado["roteiro"]["cenas"]) if k != i],
    }, ensure_ascii=False, indent=1))
    print("\nPROMPT DA CENA 2:\n" + criador.prompt_video(simulado, simulado["roteiro"]["cenas"][i], i, video))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
