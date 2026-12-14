"""Verificação da interface no navegador de verdade (Playwright com o Edge ou o Chrome já instalados), sem custo.

Abre as telas do app local, só lendo (nenhum botão que gera, grava, apaga ou cobra é clicado), e falha se houver erro
de JavaScript, requisição com erro do servidor ou elemento esperado ausente. Guarda capturas de tela em
DATA_DIR/ui (fora do git).

Uso (o Playwright fica num ambiente separado; não é dependência do app):
    python -m venv pw && pw/Scripts/python -m pip install playwright==1.66.0
    pw/Scripts/python docs/ui/navegar.py http://127.0.0.1:8765 <id de um vídeo com roteiro e montagem>
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
VIDEO = sys.argv[2] if len(sys.argv) > 2 else ""
SAIDA = Path(os.environ.get("DATA_DIR", "data")) / "ui"
PROIBIDO = ("/gerar", "/parar", "/restaurar", "/aprovar", "/arquivo", "/upload", "/admin", "/creditos")


def main() -> int:
    SAIDA.mkdir(parents=True, exist_ok=True)
    falhas: list[str] = []
    with sync_playwright() as pw:
        navegador = None
        for canal in ("msedge", "chrome"):
            try:
                navegador = pw.chromium.launch(channel=canal, headless=True)
                break
            except Exception:                 # noqa: BLE001 — tenta o outro navegador instalado
                continue
        if not navegador:
            print("Nenhum navegador instalado (Edge ou Chrome).")
            return 2
        pagina = navegador.new_page(viewport={"width": 1280, "height": 900}, locale="pt-BR")
        pagina.on("pageerror", lambda e: falhas.append(f"erro de JavaScript: {e}"))
        pagina.on("console", lambda m: m.type == "error" and falhas.append(f"console: {m.text}"))
        pagina.on("response", lambda r: r.status >= 500 and falhas.append(f"{r.status} em {r.url}"))

        def bloquear(rota):                   # garante que nada pago ou que muda o vídeo sai daqui
            pedido = rota.request
            if pedido.method != "GET" and any(x in pedido.url for x in PROIBIDO):
                falhas.append(f"pedido bloqueado: {pedido.method} {pedido.url}")
                return rota.abort()
            if pedido.method in ("PATCH", "DELETE"):
                falhas.append(f"pedido bloqueado: {pedido.method} {pedido.url}")
                return rota.abort()
            return rota.continue_()
        pagina.route("**/api/**", bloquear)

        def tela(caminho: str, nome: str, esperar: str) -> None:
            pagina.goto(BASE + caminho, wait_until="networkidle")
            try:
                pagina.wait_for_selector(esperar, timeout=8000)
            except Exception:                 # noqa: BLE001
                falhas.append(f"{nome}: não apareceu {esperar}")
            pagina.screenshot(path=str(SAIDA / f"{nome}.png"), full_page=True)

        tela("/laboratorio/estudio/criar", "inicio", ".etapas")
        tela("/laboratorio/estudio/videos", "videos", "h1")
        tela("/laboratorio/estudio/configuracoes", "configuracoes", "h1")
        if VIDEO:
            tela(f"/laboratorio/estudio/video/{VIDEO}", "resultado", "video.tela916")
            for rotulo in ("Edição no app", "Aplicar no vídeo (sem custo)", "Estilo da legenda",
                           "Movimento da foto do produto"):
                if not pagina.get_by_text(rotulo, exact=False).count():
                    falhas.append(f"resultado: sem '{rotulo}'")
            if not pagina.locator(".cena .msg").count():
                falhas.append("resultado: sem a conclusão da revisão das cenas")
            for d in pagina.locator(".cena details").all():
                d.evaluate("d => d.open = true")
            pagina.screenshot(path=str(SAIDA / "resultado_aberto.png"), full_page=True)
            pagina.get_by_role("button", name="Voltar ao roteiro e à narração").click()
            pagina.wait_for_selector("#conferencia", timeout=8000)
            pagina.locator("#conferencia details").first.evaluate("d => d.open = true")
            for d in pagina.locator("#conferencia details").all():
                d.evaluate("d => d.open = true")
            pagina.screenshot(path=str(SAIDA / "roteiro.png"), full_page=True)
            texto = pagina.locator("#conferencia").inner_text()
            for esperado in ("O que o app entendeu do produto", "Dificuldade para a IA de vídeo"):
                if esperado not in texto:
                    falhas.append(f"roteiro: sem '{esperado}'")
        navegador.close()
    for f in falhas:
        print("FALHA:", f)
    print("ok" if not falhas else f"{len(falhas)} falha(s)", "· capturas em", SAIDA)
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
