"""Demonstrações comparativas locais (sem IA externa e sem custo) a partir de um vídeo já aprovado.

Cria CÓPIAS do projeto (ids novos; o projeto e o MP4 aprovados não são tocados), monta cada versão só com o material
que já existe (os mesmos clipes de IA já pagos, a mesma foto e a mesma narração) e gera uma página com os vídeos e
quadros lado a lado nos mesmos instantes. Nenhuma versão tem vídeo de IA novo: isso é dito na página.

Uso:  python docs/demos/comparar.py <id do vídeo aprovado>
Saída: DATA_DIR/visao-bancada/demos.html (aberta no app local em /api/v/visao/comparativo/demos.html)
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import html
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8")

import criador  # noqa: E402
import library  # noqa: E402

VERSOES = [
    ("melhorada", "Montagem atual do app",
     "Mesmos clipes e narração. Legenda no estilo aprovado, agora sincronizada com a fala reconhecida no computador "
     "(Whisper local); a última palavra fica até a troca de cena.",
     {"edicao": {"animacao": "auto"}}),
    ("alternativa", "Alternativa fiel: cena 2 com a foto real",
     "A cena 2 (contatos dourados deformados na revisão) usa um plano de detalhe tirado da própria foto do produto, "
     "sem IA. Cenas 1 e 3: os mesmos clipes já pagos. Legenda com palavra-chave em destaque.",
     {"edicao": {"animacao": "auto", "legenda": "destaque"}, "so_foto": [1]}),
    ("dinamica", "Só a legenda: moderna dinâmica",
     "Tudo igual à montagem atual; muda só o estilo da legenda (palavra falada maior e em ciano, área segura do TikTok).",
     {"edicao": {"animacao": "auto", "legenda": "dinamica"}}),
]
INSTANTES = (0.6, 2.2, 5.6, 9.0)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quadro(video: Path, t: float, destino: Path) -> None:
    subprocess.run([criador._exe("ffmpeg"), "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                    "-vf", "scale=270:-2", str(destino)], check=True)


def limpar_anteriores(saida: Path, vid: str, aprovado_url: str) -> None:
    """Apaga só as cópias de demonstração da execução anterior (nunca o projeto nem o MP4 aprovados)."""
    try:
        antigas = json.loads((saida / "demos.json").read_text("utf-8"))
    except (OSError, ValueError):
        return
    for x in antigas:
        if x["chave"] == "aprovado" or x["id"] == vid or x["url"] == aprovado_url:
            continue
        arq = criador._arquivo(x["id"])
        try:
            v = json.loads(arq.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        if not v["produto"]["nome"].startswith("[Demonstração"):
            continue
        for url in (v["render"] or {}).get("url"), (v["render"] or {}).get("capa"):
            if url and url != aprovado_url and library.file_path(url):
                library.file_path(url).unlink()
        arq.unlink()


async def main(vid: str) -> None:
    original = criador.carregar(vid)
    aprovado = library.file_path(original["render"]["url"])
    antes = sha(aprovado)
    saida = library.DATA / "visao-bancada"
    saida.mkdir(parents=True, exist_ok=True)
    limpar_anteriores(saida, vid, original["render"]["url"])
    linhas = [{"chave": "aprovado", "titulo": "Vídeo aprovado (original, intocado)", "url": original["render"]["url"],
               "texto": "O MP4 aprovado, exatamente como estava.", "dur": original["render"]["dur"], "id": vid,
               "path": aprovado}]
    for chave, titulo, texto, mudancas in VERSOES:
        v = copy.deepcopy(original)
        v["id"] = uuid.uuid4().hex
        v["criado"] = v["atualizado"] = int(time.time())
        v["produto"]["nome"] = f"[Demonstração · {titulo}] " + original["produto"]["nome"]
        v["edicao"] = mudancas["edicao"]
        v["render"], v["montagens_anteriores"], v["job"] = None, [], {}
        for k in mudancas.get("so_foto", []):
            v["roteiro"]["cenas"][k]["so_foto"] = True
        t0 = time.time()
        await criador.montar(v)
        criador.salvar(v)
        r = v["render"]
        print(f"{chave}: {r['url']} {r['dur']} s em {time.time() - t0:.1f} s · animações {r['edicao']['animacoes']}")
        linhas.append({"chave": chave, "titulo": titulo, "texto": texto, "url": r["url"], "dur": r["dur"], "id": v["id"],
                       "path": library.file_path(r["url"]), "animacoes": r["edicao"]["animacoes"],
                       "legenda": r["edicao"]["legenda"],
                       "palavras": (v["narracao"].get("palavras") or {}).get("ok")})
    assert sha(aprovado) == antes, "o vídeo aprovado mudou!"
    reaproveitados = [c["clipe"]["url"] for c in original["roteiro"]["cenas"]]
    for x in linhas:
        x["quadros"] = []
        for t in INSTANTES:
            nome = f"demo_{x['chave']}_{t:.1f}.jpg"
            quadro(x["path"], t, saida / nome)
            x["quadros"].append(nome)
    cartoes = []
    for x in linhas:
        extra = ""
        if x["chave"] != "aprovado":
            extra = (f"<li>Legenda: {html.escape(criador.LEGENDAS.get(x['legenda'], x['legenda']))}; tempos "
                     f"{'reconhecidos na fala (Whisper local)' if x['palavras'] else 'proporcionais às letras'}</li>"
                     f"<li>Trechos com a foto: {html.escape(', '.join(m or 'zoom' for m in x['animacoes']) or 'nenhum')}</li>")
        cartoes.append(f"""<section><h2>{html.escape(x['titulo'])}</h2><video src="{x['url']}" controls playsinline
preload="metadata"></video><p>{html.escape(x['texto'])}</p><ul><li>{x['dur']:.1f} s · <a href="/video/{x['id']}">abrir no
app</a></li>{extra}</ul><div class="q">{''.join(f'<figure><img src="{q}"><figcaption>{t:.1f} s</figcaption></figure>' for q, t in zip(x['quadros'], INSTANTES))}</div></section>""")
    pagina = f"""<!DOCTYPE html><html lang="pt-BR"><meta charset="utf-8"><title>Demonstrações locais</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;background:#f6f5fb;color:#1d1a2b}}main{{display:grid;
grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}}section{{background:#fff;border-radius:14px;padding:16px}}
video{{width:100%;aspect-ratio:9/16;background:#000;border-radius:10px}}.q{{display:grid;grid-template-columns:repeat(4,1fr);gap:4px}}
.q img{{width:100%;border-radius:4px}}figure{{margin:0}}figcaption{{font-size:11px;color:#666;text-align:center}}
.aviso{{background:#fff4d6;color:#6b4a00;padding:12px 14px;border-radius:12px;margin-bottom:16px}}</style>
<h1>Demonstrações locais · {html.escape(original['produto']['nome'])}</h1>
<p class="aviso">Nenhuma versão tem vídeo de IA novo: todas reaproveitam os {len(reaproveitados)} clipes já gerados e pagos
antes ({', '.join(u.rsplit('/', 1)[-1][:8] for u in reaproveitados)}), a mesma foto e a mesma narração. Custo destas
montagens: zero (só ffmpeg e modelos locais). O vídeo aprovado não foi alterado (sha256 {antes[:12]}…).</p>
<main>{''.join(cartoes)}</main></html>"""
    (saida / "demos.html").write_text(pagina, "utf-8")
    (saida / "demos.json").write_text(json.dumps([{k: str(x) if isinstance(x, Path) else x for k, x in d.items()}
                                                  for d in linhas], ensure_ascii=False, indent=1), "utf-8")
    print("página:", saida / "demos.html")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
