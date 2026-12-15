"""Capturas da interface em quatro tamanhos de tela, com conferências automáticas de usabilidade, para a auditoria.

Sobe o servidor FALSO (tests/e2e/servidor_falso.py: nada é gerado de verdade, nenhuma chamada sai do computador,
produção SIMULADA e marcada) com dados temporários, prepara pela API um cliente com plano e um anúncio pronto, e
fotografa as páginas do cliente, o laboratório e o editor em 1920×1080, 1366×768, 390×844 e 360×800.

Em cada página confere: rolagem horizontal (conteúdo mais largo que a tela), alvos de toque menores que 40 px no
celular, botões/links sem nome acessível, imagens sem texto alternativo e campos sem rótulo.

Uso (o Playwright fica num ambiente separado; não é dependência do app):
    pw/Scripts/python docs/ui/capturas.py <python do app> <porta> <pasta de saída> [raiz do código]
A "raiz do código" permite fotografar outra cópia (ex.: um worktree da versão anterior, para o antes/depois).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

PYTHON = sys.argv[1]
PORTA = int(sys.argv[2])
SAIDA = Path(sys.argv[3])
RAIZ = Path(sys.argv[4]).resolve() if len(sys.argv) > 4 else Path(__file__).resolve().parents[2]
BASE = f"http://127.0.0.1:{PORTA}"
DATA = Path(tempfile.mkdtemp(prefix="tss-capturas-"))
TELAS = {"1920x1080": (1920, 1080, False), "1366x768": (1366, 768, False), "390x844": (390, 844, True),
         "360x800": (360, 800, True)}

CONFERIR = """(movel) => {
  const out = {largura_documento: document.documentElement.scrollWidth, largura_tela: innerWidth,
               toque_pequeno: [], sem_nome: [], imagem_sem_alt: [], campo_sem_rotulo: []};
  const visivel = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none"; };
  const nome = (e) => (e.getAttribute("aria-label") || e.getAttribute("title") || e.textContent || e.value || "").trim();
  const rotulo = (e) => (e.id && document.querySelector(`label[for="${e.id}"]`)) || e.closest("label") ||
    e.getAttribute("aria-label") || e.getAttribute("aria-labelledby") || e.getAttribute("title");
  const curto = (e) => (e.outerHTML || "").slice(0, 90);
  for (const e of document.querySelectorAll("button, a[href], [role=button], input[type=checkbox], input[type=radio], select")) {
    if (!visivel(e)) continue;
    const r = e.getBoundingClientRect();
    if (movel && (r.height < 40 || r.width < 40) && !e.closest("p, li") && e.tagName !== "INPUT") out.toque_pequeno.push(`${Math.round(r.width)}×${Math.round(r.height)} ${curto(e)}`);
    if ((e.tagName === "BUTTON" || e.tagName === "A") && !nome(e) && !e.querySelector("img[alt]:not([alt=''])")) out.sem_nome.push(curto(e));
  }
  for (const e of document.querySelectorAll("img")) if (visivel(e) && !e.hasAttribute("alt")) out.imagem_sem_alt.push(curto(e));
  for (const e of document.querySelectorAll("input:not([type=hidden]):not([type=file]), textarea, select"))
    if (visivel(e) && !rotulo(e)) out.campo_sem_rotulo.push(curto(e));
  return out;
}"""


def subir():
    env = {**os.environ, "DATA_DIR": str(DATA), "PYTHONIOENCODING": "utf-8"}
    env.pop("TSS_WEB", None)
    log = open(DATA / "servidor.log", "ab")
    proc = subprocess.Popen([PYTHON, str(RAIZ / "tests" / "e2e" / "servidor_falso.py"), str(PORTA)], cwd=RAIZ, env=env,
                            stdout=log, stderr=subprocess.STDOUT)
    for _ in range(160):
        try:
            urllib.request.urlopen(BASE + "/saude", timeout=2)
            return proc
        except OSError:
            time.sleep(0.5)
    proc.kill()
    raise RuntimeError("o servidor não subiu (veja servidor.log)")


def preparar(req) -> str:
    """Produção simulada, vozes com prévia de teste, plano Essencial pago (simulado) e um anúncio pronto."""
    assert req.post(BASE + "/api/lab/config", data={"producao_simulada": True}).ok
    for v in ("julia", "gui", "sara", "bruno"):
        assert req.post(BASE + f"/api/lab/vozes/{v}/previa-teste").ok
        assert req.post(BASE + f"/api/lab/vozes/{v}", data={"visivel": True}).ok
    assert req.get(BASE + "/api/c/conta").ok                         # cria a sessão do cliente (cookie)
    r = req.post(BASE + "/api/c/assinatura", data={"plano": "essencial", "chave": "captura-1"})
    assert r.ok, r.text()
    foto = DATA / "fixtures" / "produto.png"
    r = req.post(BASE + "/api/v/upload", multipart={"file": {"name": "produto.png", "mimeType": "image/png",
                                                             "buffer": foto.read_bytes()}})
    assert r.ok, r.text()
    url = r.json()["url"]
    r = req.post(BASE + "/api/c/anuncios", data={"chave": "captura-anuncio", "foto": url, "voz": "julia",
                                                 "nome": "Garrafa térmica azul", "preco": "R$ 59,90",
                                                 "confirmado": True})
    assert r.ok, r.text()
    vid = r.json()["id"]
    fim = time.time() + 300
    while time.time() < fim:
        a = req.get(BASE + f"/api/c/anuncios/{vid}").json()
        if a["estado"] != "produzindo":
            assert a["estado"] == "pronto", a
            return vid
        time.sleep(1)
    raise RuntimeError("o anúncio não ficou pronto")


def main() -> int:
    SAIDA.mkdir(parents=True, exist_ok=True)
    proc = subir()
    relatorio: dict = {"raiz": str(RAIZ), "telas": {}}
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge", headless=True)
            base = nav.new_context()                     # a sessão do cliente (cookie) vale para todas as telas
            vid = preparar(base.request)
            sessao = base.storage_state()
            base.close()
            paginas = {"criar": "/", "meu-plano": "/meu-plano", "meus-videos": "/meus-videos",
                       "anuncio-pronto": f"/anuncio/{vid}", "minha-conta": "/minha-conta",
                       "laboratorio": "/laboratorio", "editor": f"/laboratorio/estudio/video/{vid}"}
            for tela, (w, h, movel) in TELAS.items():
                ctx = nav.new_context(viewport={"width": w, "height": h}, locale="pt-BR", storage_state=sessao,
                                      device_scale_factor=1, is_mobile=movel, has_touch=movel)
                pg = ctx.new_page()
                erros: list[str] = []
                pg.on("pageerror", lambda e: erros.append(str(e)[:200]))
                for nome, caminho in paginas.items():
                    pg.goto(BASE + caminho, wait_until="networkidle")
                    pg.wait_for_timeout(600)
                    pg.screenshot(path=str(SAIDA / f"{nome}_{tela}.png"), full_page=True)
                    relatorio["telas"].setdefault(tela, {})[nome] = pg.evaluate(CONFERIR, movel)
                # o passo 2 da criação (escolher a voz), alcançado como uma pessoa
                pg.goto(BASE + "/", wait_until="networkidle")
                with pg.expect_file_chooser() as fc:
                    pg.locator(".envio").click()
                fc.value.set_files(str(DATA / "fixtures" / "produto.png"))
                pg.wait_for_function("() => { const b = [...document.querySelectorAll('button')].find(x => "
                                     "x.textContent === 'Continuar'); return b && !b.disabled; }", timeout=30000)
                pg.screenshot(path=str(SAIDA / f"criar-com-foto_{tela}.png"), full_page=True)
                relatorio["telas"][tela]["criar-com-foto"] = pg.evaluate(CONFERIR, movel)
                pg.get_by_role("button", name="Continuar").click()
                pg.wait_for_selector(".voz")
                pg.wait_for_timeout(400)
                pg.screenshot(path=str(SAIDA / f"criar-voz_{tela}.png"), full_page=True)
                relatorio["telas"][tela]["criar-voz"] = pg.evaluate(CONFERIR, movel)
                relatorio["telas"][tela]["_erros_js"] = erros
                ctx.close()
            nav.close()
    finally:
        proc.kill()
        proc.wait(timeout=20)
    (SAIDA / "relatorio.json").write_text(json.dumps(relatorio, ensure_ascii=False, indent=1), "utf-8")
    for tela, pags in relatorio["telas"].items():
        for nome, r in pags.items():
            if nome.startswith("_"):
                if r:
                    print(f"{tela} erros JS: {r}")
                continue
            larga = r["largura_documento"] > r["largura_tela"]
            print(f"{tela:9} {nome:15} rolagem_lateral={'SIM' if larga else 'não'} toque<40={len(r['toque_pequeno'])} "
                  f"sem_nome={len(r['sem_nome'])} img_sem_alt={len(r['imagem_sem_alt'])} "
                  f"campo_sem_rotulo={len(r['campo_sem_rotulo'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
