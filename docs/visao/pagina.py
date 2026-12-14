"""Monta a página de comparação da camada de visão local a partir dos resultados já medidos.

    python docs/visao/bancada.py && python docs/visao/legendas.py --modelo small && python docs/visao/pagina.py

Abra no app local: http://127.0.0.1:8765/api/v/visao/comparativo (o site não expõe esta página).
"""
from __future__ import annotations

import html
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASTA = RAIZ / "data" / "visao-bancada"
URL = "/api/v/visao/comparativo/"


def _ler(nome, padrao=None):
    try:
        return json.loads((PASTA / nome).read_text("utf-8"))
    except (OSError, ValueError):
        return padrao


def _tabela(cab, linhas):
    th = "".join(f"<th>{html.escape(str(c))}</th>" for c in cab)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in linha) + "</tr>" for linha in linhas)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"


def main():
    r = _ler("resultados.json", {})
    partes = ["<h1>Camada de visão local: resultados medidos</h1>",
              "<p class='nota'>Medições técnicas com amostras sintéticas controladas e com a mídia já existente. "
              "Não são prova comercial: defeitos reais de IA variam mais do que os simulados.</p>"]
    if r:
        partes.append("<h2>1. Amostras sintéticas (defeitos e mudanças legítimas)</h2>")
        partes.append(_tabela(["Conjunto", "Defeitos detectados", "Tipo certo", "Falsos positivos"],
                              [["Calibração (produtos desenhados; limiares escolhidos aqui)", *r["calibracao"].values()],
                               ["Teste (fotos reais, não usadas para calibrar)", *r["teste"].values()]]))
        partes.append(f"<p>Tempo por clipe de 3 s: mediana {r['segundos_por_clipe']['mediana']} s, máximo "
                      f"{r['segundos_por_clipe']['max']} s (CPU). Limiares: <code>{html.escape(json.dumps(r['limiares']))}</code></p>")
        cards = []
        for linha in r["linhas"]:
            import visao  # noqa: PLC0415
            sinais = [s["tipo"] for s in visao.sinais(linha["ev"])]
            esperado = "legítimo" if linha["legitimo"] else "defeito"
            certo = (not sinais) if linha["legitimo"] else bool(sinais)
            nome = f"{linha['base']}__{linha['caso']}"
            cards.append(f"<figure class='{'ok' if certo else 'erro'}'><a href='{URL}{nome}.mp4'>"
                         f"<img src='{URL}{nome}.jpg' loading='lazy'></a><figcaption><b>{linha['caso']}</b> "
                         f"({esperado}, {linha['base']})<br>sinais: {', '.join(sinais) or 'nenhum'}</figcaption></figure>")
        partes.append("<p>Verde: resposta certa. Vermelho: erro. Clique para ver o clipe.</p><div class='grade'>"
                      + "".join(cards) + "</div>")
    reais = _ler("reais.json", [])
    if reais:
        partes.append("<h2>2. Clipes reais aprovados (Magic Hour, vídeo a20b1c74)</h2>")
        for x in reais:
            llm = x["llm"]
            probl = "; ".join(p["descricao"] for p in llm.get("problemas") or []) or "nenhum"
            sinais = "; ".join(s["descricao"] for s in x["sinais"]) or "nenhum"
            partes.append(f"<div class='real'><img src='{URL}real_cena{x['cena']}.jpg'><div><h3>Cena {x['cena']}</h3>"
                          f"<p><b>Revisão por IA</b> (Gemma :free): nota {llm.get('nota')}; {html.escape(probl)}</p>"
                          f"<p><b>Medição local</b>: {html.escape(sinais)}</p><p><b>Conclusão</b>: "
                          f"{x['combinado'].get('acordo')}</p></div></div>")
    leg = {m: _ler(f"legendas_{m}.json") for m in ("small", "base")}
    if leg.get("small"):
        partes.append("<h2>3. Tempo das palavras na legenda (Faster-Whisper)</h2>")
        linhas = []
        for m, d in leg.items():
            if not d:
                continue
            for metodo, chave in (("atual (proporção de letras)", "atual"), (f"Whisper {m}", "whisper")):
                e = d["sapi_total"][chave]
                if chave == "atual" and m != "small":
                    continue
                linhas.append([metodo, e["mediana_ms"], e["p90_ms"], e["medio_ms"], e["ate_150ms"]])
        partes.append("<p>Erro do início de cada palavra contra a verdade conhecida (voz do Windows, que informa o "
                      "instante de cada palavra). 3 roteiros, 111 palavras.</p>")
        partes.append(_tabela(["Método", "Mediana (ms)", "p90 (ms)", "Média (ms)", "Até 150 ms"], linhas))
        partes.append("<p>Narração real de ~15 s (Gemini), mesmas cenas, legendas antigas × novas:</p><div class='lado'>"
                      f"<figure><video controls src='{URL}legendas_antigo.mp4'></video><figcaption>Antes "
                      f"(<a href='{URL}legendas_antigo.srt'>.srt</a>)</figcaption></figure>"
                      f"<figure><video controls src='{URL}legendas_whisper.mp4'></video><figcaption>Com Whisper small "
                      f"(<a href='{URL}legendas_whisper.srt'>.srt</a>)</figcaption></figure></div>")
    tempos = _ler("paralaxe_tempos.json", {})
    if tempos:
        partes.append("<h2>4. Foto em movimento: zoom atual × profundidade (Depth Anything V2 Small)</h2>"
                      "<p>Esquerda: zoom de sempre. Direita: paralaxe (o produto anda como peça rígida; só o entorno "
                      "estica). Opção desligada por padrão em Configurações.</p><div class='lado'>"
                      + "".join(f"<figure><video controls loop src='{URL}paralaxe_{n}_lado_a_lado.mp4'></video>"
                                f"<figcaption>{n}: zoom {tempos.get(n + '_zoom')} s × paralaxe "
                                f"{tempos.get(n + '_paralaxe')} s para 3,5 s de vídeo</figcaption></figure>"
                                for n in ("ram", "embalagem")) + "</div>")
    medidas = [json.loads(x) for x in (PASTA / "medicoes.jsonl").read_text("utf-8").splitlines()] \
        if (PASTA / "medicoes.jsonl").exists() else []
    if medidas:
        partes.append("<h2>5. Tempo e memória (CPU, processo novo por componente)</h2>")
        partes.append(_tabela(["Componente", "Segundos", "Pico de memória (MB)"],
                              [[m["componente"], m["segundos"], m["pico_mb"]] for m in medidas]))
    partes.append("<p>Relatório completo: docs/visao/README.md no repositório.</p>")
    estilo = ("body{font:15px/1.5 system-ui,sans-serif;max-width:1180px;margin:24px auto;padding:0 16px;color:#17141f}"
              "table{border-collapse:collapse;margin:8px 0}td,th{border:1px solid #ddd;padding:6px 10px;text-align:left}"
              ".grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:10px}"
              "figure{margin:0;padding:6px;border-radius:10px;background:#f6f5f8}figure.ok{border-left:5px solid #1a9b5c}"
              "figure.erro{border-left:5px solid #c62a3f}figure img,figure video{width:100%;border-radius:6px}"
              "figcaption{font-size:13px}.real{display:flex;gap:14px;margin:12px 0;align-items:flex-start}"
              ".real img{width:560px;max-width:60%;border-radius:8px}.lado{display:grid;grid-template-columns:1fr 1fr;"
              "gap:12px}.nota{background:#fff4d6;padding:10px 12px;border-radius:10px}code{font-size:12px}")
    (PASTA / "index.html").write_text(f"<!doctype html><html lang='pt-BR'><meta charset='utf-8'><title>Visão local"
                                      f"</title><style>{estilo}</style><body>{''.join(partes)}</body></html>", "utf-8")
    print(PASTA / "index.html")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(RAIZ))
    main()
