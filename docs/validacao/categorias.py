"""Validação em várias categorias pelo fluxo real do app (envio da foto → leitura do produto → roteiro), no modo
Gratuito (só modelos de texto ":free"; nada é cobrado). Não gera vídeo nem narração externos.

Uso:
  python docs/validacao/categorias.py criar <pasta com as fotos> [base]   # cria os projetos (um por vez)
  python docs/validacao/categorias.py relatorio [base]                    # junta tudo em data/visao-bancada/validacao.json
As fotos são CC0 (Openverse); a origem de cada uma fica em CASOS.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8")

CASOS = {  # categoria esperada → (arquivo, origem CC0)
    "eletronicos": ("eletronicos.jpg", "StockSnap DTPML21WLD (CC0) via Openverse"),
    "cosmeticos": ("cosmeticos.png", "rawpixel 'Dropper bottle, blank retro label' (CC0) via Openverse"),
    "roupas": ("roupas.jpg", "Wikimedia Commons 'WPWP Campaign hoodie 01' (CC0)"),
    "calcados": ("calcados.jpg", "StockSnap BVJ82E1ILO (CC0) via Openverse"),
    "utensilios": ("utensilios.jpg", "StockSnap M4PI6CXDDP (CC0) via Openverse"),
    "acessorios": ("acessorios.jpg", "Wikimedia Commons 'Cadisen C8173 automatic wristwatch 2' (CC0)"),
}
SAIDA = RAIZ / "data" / "visao-bancada" / "validacao.json"


def criar(pasta: Path, base: str) -> None:
    feitos = json.loads(SAIDA.read_text("utf-8")) if SAIDA.exists() else {}
    with httpx.Client(base_url=base, timeout=60) as c:
        for cat, (arq, origem) in CASOS.items():
            if (feitos.get(cat) or {}).get("id"):
                continue
            with open(pasta / arq, "rb") as f:
                up = c.post("/api/v/upload", files={"file": (arq, f, "image/png" if arq.endswith("png") else "image/jpeg")})
            up.raise_for_status()
            r = c.post("/api/v/videos", json={"print": up.json()["url"], "modo": "gratuito", "duracao": 15})
            r.raise_for_status()
            vid = r.json()["id"]
            for _ in range(120):                              # até 6 min por produto
                j = c.get(f"/api/v/videos/{vid}").json().get("job") or {}
                if not j.get("rodando"):
                    break
                time.sleep(3)
            feitos[cat] = {"id": vid, "origem": origem, "erro": j.get("erro", "")}
            SAIDA.parent.mkdir(parents=True, exist_ok=True)
            SAIDA.write_text(json.dumps(feitos, ensure_ascii=False, indent=1), "utf-8")
            print(cat, vid, j.get("etapa"), j.get("erro", "")[:120])
            time.sleep(8)                                     # respeita o limite por minuto dos modelos gratuitos


def relatorio() -> None:
    import criador
    import direcao
    import ias
    feitos = json.loads(SAIDA.read_text("utf-8"))
    for cat, x in feitos.items():
        v = criador.carregar(x["id"])
        pub = criador.publico(v)
        rot = v.get("roteiro") or {}
        e = pub.get("entendimento") or {}
        x["produto"] = {k: v["produto"].get(k) for k in ("nome", "categoria", "caracteristicas", "beneficios", "aparencia",
                                                          "marca_visivel")}
        x["categoria_app"], x["categoria_ok"] = e.get("categoria"), e.get("categoria") == cat
        x["subcategoria"], x["risco"] = e.get("subcategoria"), e.get("risco")
        x["inferido"] = e.get("inferido")
        x["roteiro"] = {"angulo": rot.get("angulo"), "estilo": rot.get("estilo"),
                        "ganchos_considerados": rot.get("ganchos_considerados"), "ajustes": rot.get("ajustes"),
                        "cenas": [{k: c.get(k) for k in ("narracao", "texto_tela", "movimento", "camera", "tipo", "quadro")}
                                  for c in rot.get("cenas") or []]}
        x["palavras"] = sum(len((c.get("narracao") or "").split()) for c in rot.get("cenas") or [])
        x["metas"] = criador.metas_de_fala(v["duracao"], len(rot.get("cenas") or [1])) if rot.get("cenas") else None
        x["validacao"] = pub.get("validacao")
        # regras de hoje sobre o mesmo roteiro (o roteiro guardado foi escrito antes delas)
        x["validacao_atual"] = [i for i in direcao.conferir_roteiro(v, rot, x.get("metas") or None)
                                if i["gravidade"] == "grave"] if rot.get("cenas") else []
        ap = v["produto"].get("apresentacao") or ""
        x["apresentacao"] = ap
        x["acoes_a_trocar"] = [i + 1 for i, c in enumerate(rot.get("cenas") or [])
                               if direcao.acao_para_apresentacao(c.get("movimento") or "", ap)]
        x["modelo_roteiro"] = rot.get("modelo")
        x["prompts"] = {}
        for fam in ("minimax-h3", "ltx-2.5"):
            x["prompts"][fam] = [criador.prompt_video(v, c, i, {"id": fam}) for i, c in enumerate(rot.get("cenas") or [])
                                 if c.get("tipo", "ia") == "ia"]
        x["custo_por_modo"] = {}
        for modo in ias.MODOS:
            plano = ias.PLANO[modo]
            x["custo_por_modo"][modo] = {"cenas_ia_max": plano["ia_max"], "clipe_max_s": plano["clipe"]}
    SAIDA.write_text(json.dumps(feitos, ensure_ascii=False, indent=1), "utf-8")
    print("relatório:", SAIDA)
    for cat, x in feitos.items():
        print(f"{cat:12} app={x['categoria_app']:12} risco={x['risco']['nivel']:6} palavras={x['palavras']:3} "
              f"fotografado={x['apresentacao']:16} acoes_a_trocar={x['acoes_a_trocar']} "
              f"alegacoes={[i['descricao'][:60] for i in x['validacao_atual']]}")


if __name__ == "__main__":
    if sys.argv[1] == "criar":
        criar(Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "http://127.0.0.1:8765")
    else:
        relatorio()
