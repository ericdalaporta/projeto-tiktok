"""Prévia do celular na criação: confere no navegador que o exemplo do modo TOCA de verdade (uma captura de tela
não prova isso). Mede `currentTime`, a troca de fonte ao mudar de modo, o passar do mouse pelos cartões, pausar e
retomar, o loop e erros de mídia — em 1440×900 e em 390×844. Nada é gerado; só os clipes de exemplo licenciados.

    pw/Scripts/python tests/e2e/previa.py [python do app] [porta]
"""
from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cliente  # noqa: E402  (servidor falso, API e pasta temporária do teste de ponta a ponta)

from playwright.sync_api import sync_playwright  # noqa: E402

BASE = cliente.BASE
PRINCIPAL = "[data-testid=phone-preview] video"
resultados: list[tuple[str, bool, str]] = []


def checar(nome: str, fn) -> None:
    try:
        fn()
        resultados.append((nome, True, ""))
    except Exception as exc:  # noqa: BLE001
        linha = next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__)) if f.filename == __file__), 0)
        resultados.append((nome, False, f"linha {linha}: {type(exc).__name__}: {str(exc)[:240]}"))


def estado(pg) -> dict:
    return pg.eval_on_selector(PRINCIPAL, """v => ({src: v.currentSrc, t: v.currentTime, paused: v.paused,
        ready: v.readyState, err: v.error && v.error.code, loop: v.loop, muted: v.muted, dur: v.duration,
        w: v.getBoundingClientRect().width, h: v.getBoundingClientRect().height, fit: getComputedStyle(v).objectFit,
        vis: getComputedStyle(v).opacity})""")


def avanca(pg, ms: int = 1200) -> float:
    """quanto o vídeo principal andou em `ms` (segundos de mídia)."""
    pg.wait_for_function(f"() => document.querySelector('{PRINCIPAL}')?.readyState >= 2", timeout=15000)
    a = estado(pg)["t"]
    pg.wait_for_timeout(ms)
    b = estado(pg)["t"]
    return b - a if b >= a else b + (estado(pg)["dur"] - a)       # deu a volta (loop)


def roteiro(pg, movel: bool) -> None:
    tag = "celular" if movel else "desktop"
    pg.goto(BASE + "/criar", wait_until="networkidle")
    pg.evaluate("localStorage.clear()")
    pg.reload(wait_until="networkidle")
    pg.locator("[data-testid=upload-photo] input[type=file]").set_input_files(str(cliente.FIX / "produto.png"))
    pg.wait_for_selector("[data-testid=upload-photo] img", timeout=30000)
    pg.locator("[data-mode=pov_review]").click()

    def toca():
        # no celular a prévia fica abaixo da galeria; o Chrome móvel só toca vídeo mudo visível,
        # então rolamos até ela (como a pessoa faria) e conferimos que começa sozinha.
        pg.locator(PRINCIPAL).scroll_into_view_if_needed()
        s = estado(pg)
        assert s["src"].endswith("/exemplos/pov_review.mp4"), s
        assert s["muted"] and s["loop"], s
        assert avanca(pg) > 0.5, estado(pg)
        assert float(s["vis"]) > 0.9, s                     # visível, não escondido atrás do pôster
    checar(f"{tag}: escolher o modo toca o exemplo (currentTime avança)", toca)

    def troca():
        pg.locator("[data-mode=moda]").click()
        pg.wait_for_function(f"() => document.querySelector('{PRINCIPAL}')?.currentSrc.endsWith('/exemplos/moda.mp4')", timeout=10000)
        assert avanca(pg) > 0.5, estado(pg)
    checar(f"{tag}: trocar de modo troca a fonte e continua tocando", troca)

    if not movel:
        def hover():
            for m in ("auto", "cinematico", "demonstracao"):
                pg.locator(f"[data-mode={m}]").hover()
                pg.wait_for_timeout(500)
            pg.mouse.move(5, 5)
            pg.wait_for_timeout(300)
            assert avanca(pg) > 0.5, estado(pg)
        checar(f"{tag}: passar o mouse pelos cartões não congela a prévia", hover)

    def pausa():
        pg.get_by_test_id("preview-toggle").click()
        pg.wait_for_timeout(300)
        assert estado(pg)["paused"] and avanca(pg, 700) == 0
        pg.get_by_test_id("preview-toggle").click()
        assert avanca(pg) > 0.5, estado(pg)
    checar(f"{tag}: pausar e retomar", pausa)

    def loop():
        pg.eval_on_selector(PRINCIPAL, "v => { v.currentTime = Math.max(0, v.duration - 0.3) }")
        pg.wait_for_timeout(1200)
        s = estado(pg)
        assert not s["paused"] and s["t"] < s["dur"] - 0.2, s            # voltou ao começo e segue tocando
    checar(f"{tag}: o exemplo volta ao começo (loop)", loop)

    def enquadramento():
        s = estado(pg)
        assert s["fit"] == "cover" and abs(s["w"] / s["h"] - 9 / 16) < 0.02, s   # 9:16 sem tarja nem corte do clipe 9:16
        assert s["w"] >= (150 if movel else 220), s
        assert s["err"] is None, s
    checar(f"{tag}: 9:16, tamanho legível e sem erro de mídia", enquadramento)
    pg.screenshot(path=str(cliente.SAIDA / f"previa-{tag}.png"))


def main() -> int:
    cliente.SAIDA.mkdir(parents=True, exist_ok=True)
    proc = cliente.subir()
    erros: list[str] = []
    try:
        cliente.preparar_laboratorio()
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge", headless=True)
            for movel, vp in ((False, {"width": 1440, "height": 900}), (True, {"width": 390, "height": 844})):
                ctx = nav.new_context(viewport=vp, locale="pt-BR", is_mobile=movel, has_touch=movel)
                pg = ctx.new_page()
                pg.on("pageerror", lambda e: erros.append(str(e)))
                pg.goto(BASE + "/", wait_until="networkidle")
                r = pg.request.post(BASE + "/api/c/assinatura", data={"plano": "essencial", "chave": f"previa-{movel}"})
                assert r.ok, r.status
                roteiro(pg, movel)
                ctx.close()
            nav.close()
    finally:
        proc.kill()
        proc.wait(timeout=20)
    resultados.append(("sem erro de JavaScript", not erros, "; ".join(erros[:3])))
    for nome, ok, det in resultados:
        print(("OK    " if ok else "FALHA ") + nome + ("" if ok else f" -> {det}"))
    falhas = sum(1 for _, ok, _ in resultados if not ok)
    print(f"\n{len(resultados) - falhas} de {len(resultados)} passaram. Capturas: {cliente.SAIDA}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
