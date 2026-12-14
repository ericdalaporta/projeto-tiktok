"""Página do experimento A/B da cena 2 (local, sem custo): os dois anúncios, os dois clipes lado a lado, a folha de
quadros e as medições. Só lê o que já existe; o vídeo aprovado não é alterado.

Uso:  python docs/experimentos/ab_cena2_pagina.py <id do vídeo aprovado> <id da cópia do experimento>
Saída: DATA_DIR/visao-bancada/ab_cena2.html (no app local: /api/v/visao/comparativo/ab_cena2.html)
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8")

import criador  # noqa: E402
import direcao  # noqa: E402
import library  # noqa: E402


def main(aprovado_id: str, copia_id: str) -> None:
    a, b = criador.carregar(aprovado_id), criador.carregar(copia_id)
    saida = library.DATA / "visao-bancada"
    saida.mkdir(parents=True, exist_ok=True)
    aprovado = library.file_path(a["render"]["url"])
    antes = hashlib.sha256(aprovado.read_bytes()).hexdigest()
    cena = criador._cena_publica(b["roteiro"]["cenas"][1])
    velho, novo = cena["anteriores"][0], cena
    lado = saida / "ab_cena2_lado_a_lado.mp4"
    subprocess.run([criador._exe("ffmpeg"), "-v", "error", "-y",
                    "-i", str(library.file_path(velho["clipe"]["url"])), "-i", str(library.file_path(novo["clipe"]["url"])),
                    "-filter_complex", "[0:v]scale=-2:640,setsar=1[a];[1:v]scale=-2:640,setsar=1[b];[a][b]hstack=inputs=2",
                    "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(lado)], check=True)
    medidas = {}
    for nome, x in (("A", velho), ("B", novo)):
        qc = x.get("qc") or {}
        loc = qc.get("local") or {}
        medidas[nome] = {
            "veredito": (x.get("veredito") or {}).get("texto"),
            "conferencia": x.get("conferencia"),
            "ia": [p["descricao"] for p in qc.get("problemas") or []],
            "sinais": [s["descricao"] for s in loc.get("sinais") or []],
            "movimento": (loc.get("medidas") or {}).get("movimento"),
        }

    def bloco(nome: str, titulo: str) -> str:
        m = medidas[nome]
        c = m["conferencia"] or {}
        mov = m["movimento"] or {}
        return (f"<h3>{titulo}</h3><ul><li>Veredito automático: {html.escape(m['veredito'] or '-')}</li>"
                f"<li>Medição local: confere com a foto em {c.get('conferem', '?')} de {c.get('total', '?')} quadros</li>"
                f"<li>Movimento médio {mov.get('velocidade', '?')} · pico {mov.get('pico', '?')}</li>"
                f"<li>Revisão por IA (modelo gratuito): {html.escape('; '.join(m['ia']) or 'nada apontado')}</li>"
                f"<li>Sinais locais: {html.escape('; '.join(m['sinais']) or 'nenhum')}</li></ul>")

    pagina = f"""<!DOCTYPE html><html lang="pt-BR"><meta charset="utf-8"><title>Experimento A/B · cena 2</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;max-width:1100px;background:#f6f5fb;color:#1d1a2b}}
.g{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}section{{background:#fff;border-radius:14px;padding:16px}}
video{{width:100%;background:#000;border-radius:10px}}.v916{{aspect-ratio:9/16}}img{{width:100%;border-radius:10px}}
.aviso{{background:#fff4d6;color:#6b4a00;padding:12px 14px;border-radius:12px}}</style>
<h1>Experimento A/B · cena 2 da memória RAM</h1>
<p class="aviso">Geração real, uma só: Magic Hour MiniMax H3, 4 s, 480p, <b>96 créditos</b> (saldo 186 → 90, recarga automática
desligada). Plano gratuito da Magic Hour: <b>só uso pessoal/teste interno</b>, não publicar como anúncio. Única mudança no
pedido: a correção "forma" (peça rígida, no máximo alguns graus, câmera parada). O vídeo aprovado não foi alterado
(sha256 {antes[:12]}…). As notas automáticas não provam qual versão é melhor: olhe os quadros.</p>
<div class="g"><section><h2>A · anúncio aprovado (original)</h2><video class="v916" src="{a['render']['url']}" controls playsinline preload="metadata"></video></section>
<section><h2>B · mesmo anúncio com a cena 2 nova</h2><video class="v916" src="{b['render']['url']}" controls playsinline preload="metadata"></video></section></div>
<section style="margin-top:18px"><h2>Cena 2: clipe antigo (esquerda) × clipe novo (direita)</h2>
<video src="ab_cena2_lado_a_lado.mp4" controls loop playsinline preload="metadata"></video>
<img src="ab_cena2_folha.jpg" alt="quadros nos mesmos instantes" style="margin-top:12px"></section>
<div class="g" style="margin-top:18px"><section>{bloco("A", "A · clipe antigo")}</section><section>{bloco("B", "B · clipe novo (correção forma)")}</section></div>
<section style="margin-top:18px"><h2>O que se vê nos quadros</h2><ul>
<li>A: a partir de ~3 s o módulo da direita gira e mostra a borda de contatos, que vira um "pente" esticado; os módulos
ficam com alturas e larguras diferentes.</li>
<li>B: os dois módulos ficam de frente, com contorno e contatos laterais estáveis do começo ao fim.</li>
<li>B ainda muda o ícone quadrado do logotipo (tom e desenho variam entre quadros) e se move pouco: parece quase uma foto.</li>
<li>As duas versões têm a marca d'água "Magic Hour" do plano gratuito.</li></ul></section>
</html>"""
    (saida / "ab_cena2.html").write_text(pagina, "utf-8")
    (saida / "ab_cena2.json").write_text(json.dumps(medidas, ensure_ascii=False, indent=1), "utf-8")
    assert hashlib.sha256(aprovado.read_bytes()).hexdigest() == antes
    print("página:", saida / "ab_cena2.html")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
