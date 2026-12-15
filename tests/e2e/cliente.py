"""Teste de ponta a ponta da ÁREA DO CLIENTE no navegador (Edge ou Chrome instalados), com o servidor falso: nada é
gerado de verdade, nenhuma chamada sai do computador e a produção é a SIMULADA (local, marcada).

Os 12 passos, como uma pessoa: escolher o plano → pagamento simulado → franquia de 60 → enviar o print → ouvir a
prévia → escolher a voz → "Criar meu vídeo" → confirmar uma vez → geração (simulada) → baixar → 60 vira 59 → o dono
vê o gasto no laboratório. Depois confere que nenhuma página do cliente mostra provedor, modelo, custo ou saldo.

Uso (o Playwright fica num ambiente separado; não é dependência do app):
    pw/Scripts/python tests/e2e/cliente.py [python do app] [porta]
Sai com 0 se tudo passou. Relatório e capturas em <pasta temporária>/e2e.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
PYTHON = sys.argv[1] if len(sys.argv) > 1 else str(RAIZ / ".venv" / "Scripts" / "python.exe")
PORTA = int(sys.argv[2]) if len(sys.argv) > 2 else 8798
BASE = f"http://127.0.0.1:{PORTA}"
DATA = Path(tempfile.mkdtemp(prefix="tss-e2e-cliente-"))
SAIDA = DATA / "e2e"
FIX = DATA / "fixtures"
VOZES = ("julia", "gui", "sara", "bruno")
# o que o cliente nunca pode ver numa página (texto visível ou HTML)
PROIBIDOS = ("fal.ai", "fal-ai", "elevenlabs", "longcat", "mischief", "gemini", "openrouter", "magic hour", "runware",
             "wavespeed", "us$", "usd", "custo", "margem", "provedor", "modelo", "saldo", "crédito", "nota técnica",
             "chave de api", "api key", "/api/lab", "laboratório")


def api(caminho: str, metodo: str = "GET", corpo: dict | None = None) -> tuple[int, dict]:
    pedido = urllib.request.Request(BASE + caminho, method=metodo, data=json.dumps(corpo).encode() if corpo else None,
                                    headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def subir():
    env = {**os.environ, "DATA_DIR": str(DATA), "PYTHONIOENCODING": "utf-8"}
    env.pop("TSS_WEB", None)
    log = open(DATA / "servidor.log", "ab")
    proc = subprocess.Popen([PYTHON, str(RAIZ / "tests" / "e2e" / "servidor_falso.py"), str(PORTA)], cwd=RAIZ, env=env,
                            stdout=log, stderr=subprocess.STDOUT)
    for _ in range(120):
        try:
            urllib.request.urlopen(BASE + "/saude", timeout=2)
            return proc
        except OSError:
            time.sleep(0.5)
    proc.kill()
    raise RuntimeError("o servidor de teste não subiu (veja servidor.log)")


def preparar_laboratorio() -> None:
    """O dono, no próprio computador: produção simulada ligada e prévias de TESTE (locais) visíveis."""
    st, _ = api("/api/lab/config", "POST", {"producao_simulada": True})
    assert st == 200, st
    for v in VOZES:
        assert api(f"/api/lab/vozes/{v}/previa-teste", "POST")[0] == 200
        assert api(f"/api/lab/vozes/{v}", "POST", {"visivel": True})[0] == 200


resultados: list[dict] = []


def main() -> int:
    SAIDA.mkdir(parents=True, exist_ok=True)
    proc = subir()
    problemas: list[str] = []
    externas: list[str] = []
    try:
        preparar_laboratorio()
        with sync_playwright() as pw:
            navegador = None
            for canal in ("msedge", "chrome"):
                try:
                    navegador = pw.chromium.launch(channel=canal, headless=True)
                    break
                except Exception:              # noqa: BLE001 — tenta o outro navegador instalado
                    continue
            if not navegador:
                print("Nenhum navegador instalado (Edge ou Chrome).")
                return 2
            contexto = navegador.new_context(viewport={"width": 1280, "height": 900}, locale="pt-BR", accept_downloads=True)
            pagina = contexto.new_page()
            pagina.on("pageerror", lambda e: problemas.append(f"erro de JavaScript: {e}"))
            pagina.on("response", lambda r: r.status >= 500 and problemas.append(f"{r.status} em {r.url}"))

            def so_local(rota):
                url = rota.request.url
                if url.startswith(BASE) or url.startswith(("data:", "blob:")):
                    return rota.continue_()
                externas.append(url)
                return rota.abort()
            contexto.route("**/*", so_local)
            passos(pagina, contexto)
            navegador.close()
    finally:
        proc.kill()
        proc.wait(timeout=20)
    if problemas:
        resultados.append({"passo": "páginas sem erro de JavaScript nem 5xx", "ok": False, "detalhe": problemas[:8]})
    resultados.append({"passo": "nenhuma requisição para fora do computador", "ok": not externas, "detalhe": externas[:5]})
    (SAIDA / "relatorio.json").write_text(json.dumps({"resultados": resultados}, ensure_ascii=False, indent=1), "utf-8")
    falhas = [r for r in resultados if not r["ok"]]
    for r in resultados:
        print(("OK   " if r["ok"] else "FALHA") + " " + r["passo"] + ("" if r["ok"] else f" -> {r.get('detalhe')}"))
    print(f"\n{len(resultados) - len(falhas)} de {len(resultados)} passaram. Relatório: {SAIDA / 'relatorio.json'}")
    return 1 if falhas else 0


def passos(pagina, contexto) -> None:
    n = [0]
    estado: dict = {"pedidos_anuncio": 0, "previas": []}
    pagina.on("request", lambda r: r.method == "POST" and r.url.endswith("/api/c/anuncios")
              and estado.__setitem__("pedidos_anuncio", estado["pedidos_anuncio"] + 1))
    pagina.on("response", lambda r: "/api/c/vozes/" in r.url and r.url.endswith("/previa")
              and estado["previas"].append(r.status))

    @contextmanager
    def passo(nome: str):
        n[0] += 1
        inicio = time.time()
        print(f"-> {nome}", flush=True)
        try:
            yield
            resultados.append({"passo": nome, "ok": True, "segundos": round(time.time() - inicio, 1)})
        except Exception as exc:              # noqa: BLE001 — registra e segue
            onde = next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__)) if f.filename == __file__), 0)
            resultados.append({"passo": nome, "ok": False, "detalhe": f"linha {onde}: {type(exc).__name__}: {str(exc)[:300]}"})
        finally:
            try:
                pagina.screenshot(path=str(SAIDA / f"{n[0]:02d}.png"), full_page=True)
            except Exception:                 # noqa: BLE001
                pass

    def botao(nome: str):
        return pagina.get_by_role("button", name=nome, exact=True)

    def sem_vazamento(onde: str) -> None:
        html = pagina.content().lower()
        texto = pagina.inner_text("body").lower()
        achados = [p for p in PROIBIDOS if p in texto or p in html]
        assert not achados, f"{onde}: {achados}"

    with passo("1. escolher o plano Essencial"):
        pagina.goto(BASE + "/meu-plano", wait_until="networkidle")
        assert "Conta simulada" in pagina.inner_text("#quem") or "conta simulada" in pagina.inner_text("#quem")
        pagina.locator("button[data-plano=essencial]").click()
        pagina.wait_for_selector("dialog[open]")
        assert "Pagamento simulado" in pagina.inner_text("dialog")

    with passo("2. pagamento simulado (R$ 59,90)"):
        assert "59.90" in pagina.inner_text("dialog") or "59,90" in pagina.inner_text("dialog")
        botao("Confirmar pagamento simulado").click()
        pagina.wait_for_selector("text=Pagamento simulado aprovado.")

    with passo("3. franquia de 60 vídeos"):
        pagina.wait_for_selector("text=60 vídeos restantes")
        st, conta = api("/api/lab/painel")
        cli = [c for c in conta["financeiro"]["clientes"] if c["plano"] == "essencial"]
        assert len(cli) == 1 and cli[0]["videos_restantes"] == 60 and cli[0]["pago_centavos"] == 5990, cli
        sem_vazamento("Meu plano")

    with passo("4. enviar o print do produto (com recorte opcional e detalhes)"):
        pagina.goto(BASE + "/", wait_until="networkidle")
        with pagina.expect_file_chooser() as fc:
            pagina.locator(".envio").click()
        fc.value.set_files(str(FIX / "produto.png"))
        pagina.wait_for_function("() => { const b = [...document.querySelectorAll('button')].find(x => x.textContent === 'Continuar'); return b && !b.disabled; }",
                                 timeout=30000)
        botao("Recortar o produto (opcional)").click()
        assert pagina.locator(".recorte").count() == 1
        pagina.get_by_label("Nome do produto").fill("Garrafa térmica azul")
        pagina.get_by_label("Preço").fill("R$ 59,90")
        sem_vazamento("Criar vídeo (passo 1)")
        botao("Continuar").click()

    with passo("4b. escolher o formato POV Demonstração (narração e legendas ligadas)"):
        pagina.wait_for_selector("label.escolha[data-formato=pov_demonstracao]")
        assert pagina.locator("label.escolha[data-formato]").count() == 4
        pagina.locator("label.escolha[data-formato=pov_demonstracao]").click()
        assert pagina.locator("input[name=formato][value=pov_demonstracao]").is_checked()
        pagina.get_by_role("switch", name="Narração").uncheck()          # sem narração: as vozes somem
        assert pagina.locator(".voz").count() == 0
        pagina.get_by_role("switch", name="Narração").check()
        pagina.locator("details.mais summary").click()
        assert pagina.locator("details.mais select").count() == 2       # ambiente e som de fundo

    with passo("5. ouvir a prévia de uma voz"):
        pagina.wait_for_selector(".voz[data-voz=julia]")
        assert pagina.locator(".voz").count() == len(VOZES)
        pagina.locator(".voz[data-voz=julia] .tocar").click()
        fim = time.time() + 10
        while not estado["previas"] and time.time() < fim:
            pagina.wait_for_timeout(200)
        assert estado["previas"] and estado["previas"][0] in (200, 206), estado["previas"]   # 206: áudio por partes
        sem_vazamento("Escolha a voz")

    with passo("6. escolher a voz"):
        pagina.locator(".voz[data-voz=julia]").click()
        assert pagina.locator(".voz[data-voz=julia]").get_attribute("aria-checked") == "true"
        botao("Continuar").click()

    with passo("7. resumo e \"Criar meu vídeo\""):
        pagina.wait_for_selector("#criar:not([disabled])", timeout=30000)
        resumo = pagina.inner_text("main")
        for esperado in ("15 segundos", "Júlia", "Boa", "60 → 59", "10 segundos", "POV Demonstração", "No vídeo"):
            assert esperado in resumo, (esperado, resumo)
        sem_vazamento("Confirme seu vídeo")
        assert estado["pedidos_anuncio"] == 0
        pagina.locator("#criar").click()

    with passo("8. confirmar uma vez"):
        pagina.wait_for_selector("dialog[open]")
        assert "Se algo der errado" in pagina.inner_text("dialog")
        botao("Sim, criar meu vídeo").click()
        pagina.wait_for_url("**/anuncio/*", timeout=30000)
        assert estado["pedidos_anuncio"] == 1, estado
        estado["vid"] = pagina.url.rsplit("/", 1)[-1]

    with passo("9. geração (simulada) com as mensagens de progresso"):
        textos = set()
        fim = time.time() + 300
        while time.time() < fim:
            if pagina.locator("text=Seu anúncio está pronto").count():
                break
            if pagina.locator(".progresso").count():
                try:                                   # a tela é redesenhada a cada consulta
                    textos.add(pagina.inner_text(".cartao h2", timeout=1000).strip())
                    principal = pagina.inner_text("main", timeout=1000)
                except Exception:                     # noqa: BLE001
                    principal = ""
                assert "%" not in principal, "porcentagem inventada"
            assert not pagina.locator("text=não terminou").count(), pagina.inner_text("main")
            pagina.wait_for_timeout(400)
        pagina.wait_for_selector("text=Seu anúncio está pronto", timeout=5000)
        validos = {"Analisando seu produto", "Criando seu roteiro", "Preparando a narração", "Gerando o vídeo",
                   "Adicionando as legendas", "Finalizando seu anúncio", "Preparando…",
                   "Preparando as cenas em primeira pessoa"}
        assert textos and textos <= validos, textos
        estado["etapas_vistas"] = sorted(textos)

    with passo("10. baixar o vídeo"):
        with pagina.expect_download() as d:
            pagina.locator("#baixar").click()
        destino = SAIDA / d.value.suggested_filename
        d.value.save_as(str(destino))
        assert destino.suffix == ".mp4" and destino.stat().st_size > 50_000, (destino, destino.stat().st_size)
        assert destino.read_bytes()[4:8] == b"ftyp"
        sem_vazamento("Seu anúncio está pronto")

    with passo("10b. editar detalhes (legenda e hashtags) sem usar vídeo do plano"):
        pagina.locator("details.editar summary").click()
        pagina.get_by_label("Hashtags").fill("#garrafa #tiktokshop")
        botao("Salvar alterações").click()
        pagina.wait_for_selector("text=Alterações salvas.")
        st, a = api(f"/api/lab/painel")
        ped = [p for p in a["financeiro"]["pedidos"] if p["video"] == estado["vid"]]
        assert len(ped) == 1, ped                                  # nenhum pedido novo
        assert not pagina.locator("text=Você mudou as falas").count()

    with passo("10c. publicar no TikTok (simulação): conectar, agendar, cancelar e publicar"):
        pagina.wait_for_selector("section.publicar")
        botao("Conectar conta do TikTok").click()
        pagina.wait_for_selector("dialog[open]")
        assert "Nunca pedimos sua senha" in pagina.inner_text("dialog")
        botao("Conectar (simulação)").click()
        pagina.wait_for_selector("section.publicar select[aria-label='Quem pode ver']")
        publicar = pagina.locator("section.publicar .linha-botoes .botao.principal")
        assert publicar.is_disabled()                                   # sem privacidade escolhida (sem padrão)
        assert pagina.locator("section.publicar select[aria-label='Quem pode ver']").input_value() == ""
        pagina.locator("section.publicar select[aria-label='Quem pode ver']").select_option("SELF_ONLY")
        assert publicar.is_disabled()                                   # falta o consentimento
        ia = pagina.locator("section.publicar label", has_text="Conteúdo gerado por IA").locator("input")
        assert ia.is_checked() and ia.is_disabled()
        pagina.locator("section.publicar label", has_text="Agendar").locator("input").check()
        pagina.locator("section.publicar label", has_text="Revisei o vídeo").locator("input").check()
        assert not publicar.is_disabled() and publicar.inner_text() == "Agendar publicação"
        publicar.click()
        pagina.wait_for_selector("section.publicar .pub >> text=Agendada", timeout=15000)
        botao("Cancelar").click()
        botao("Cancelar publicação").click()
        pagina.wait_for_selector("section.publicar .pub >> text=Cancelada", timeout=15000)
        pagina.locator("section.publicar select[aria-label='Quem pode ver']").select_option("SELF_ONLY")
        pagina.locator("section.publicar label", has_text="Revisei o vídeo").locator("input").check()
        publicar.click()
        pagina.wait_for_selector("section.publicar .pub >> text=Publicada", timeout=60000)
        sem_vazamento("Publicar no TikTok")

    with passo("11. 60 vídeos viram 59"):
        assert "59 vídeos" in pagina.inner_text("main")
        pagina.goto(BASE + "/meu-plano", wait_until="networkidle")
        pagina.wait_for_selector("text=59 vídeos restantes")
        for caminho in ("/meus-videos", "/minha-conta", f"/anuncio/{estado['vid']}"):
            pagina.goto(BASE + caminho, wait_until="networkidle")
            pagina.wait_for_timeout(600)
            sem_vazamento(caminho)

    with passo("12. o dono vê o gasto no laboratório"):
        pagina.goto(BASE + "/laboratorio", wait_until="networkidle")
        pagina.wait_for_selector("#clientes")
        st, d = api("/api/lab/painel")
        f = d["financeiro"]
        ped = [p for p in f["pedidos"] if p["video"] == estado["vid"]]
        assert ped and ped[0]["estado"] == "entregue" and ped[0]["simulado"] == 1, ped
        assert ped[0]["gasto_micro"] > 0 and f["gasto_real_micro"] == 0, f
        simulados = [g for g in ped[0]["gastos"] if g["simulado"]]
        reais = [g for g in ped[0]["gastos"] if not g["simulado"]]       # o texto gratuito: chamada real de US$ 0
        assert simulados and all(g["origem"] == "simulado" for g in simulados), ped[0]["gastos"]
        assert sum(g["usd_micro"] for g in reais) == 0, reais
        texto = pagina.inner_text("#clientes")
        assert "entregue" in texto and "simulado" in texto
        assert re.search(r"US\$ 0\.\d{4}", texto), "gasto do pedido não aparece"


if __name__ == "__main__":
    sys.exit(main())
