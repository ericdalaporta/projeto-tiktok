"""Teste de ponta a ponta da ÁREA DO CLIENTE (React) no navegador (Edge ou Chrome instalados), com o servidor falso:
nada é gerado de verdade, nenhuma chamada sai do computador e a produção é a SIMULADA (local, marcada).

Como uma pessoa: assinar o plano (simulado) → franquia de 30 → galeria com os sete modos → POV Review → enviar a foto
(erro de arquivo inválido antes) → sair salva o rascunho e ele continua de Meus vídeos → narração desligada esconde as vozes → ouvir a prévia → escolher a voz → legendas e
estilo → idioma do vídeo em inglês não muda o idioma do aplicativo → revisão sem custo → um clique cria um pedido só,
com todas as opções no corpo → progresso sem porcentagem inventada → baixar → editar o texto do post sem gastar →
publicar (SIMULAÇÃO): conectar conta de demonstração, privacidade sem padrão, consentimento, agendar, cancelar,
publicar → 30 vira 29 → idioma do aplicativo e tema persistidos → o dono vê o gasto simulado no laboratório.
Em cada página confere que o cliente não vê provedor, modelo, custo, saldo nem o laboratório.

Uso (o Playwright fica num ambiente separado; não é dependência do app):
    pw/Scripts/python tests/e2e/cliente.py [python do app] [porta]
Sai com 0 se tudo passou. Relatório e capturas em <pasta temporária>/e2e. Precisa de web/painel (npm run build).
"""
from __future__ import annotations

import json
import os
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
# o que o cliente nunca pode ver numa página (texto visível)
PROIBIDOS = ("fal.ai", "fal-ai", "elevenlabs", "longcat", "mischief", "gemini", "openrouter", "magic hour", "runware",
             "wavespeed", "us$", "usd", "custo", "margem", "provedor", "saldo", "crédito", "nota técnica",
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
    if not (RAIZ / "web" / "painel" / "index.html").is_file():
        raise RuntimeError("falta o pacote da área do cliente: rode npm run build em frontend/")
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
            contexto = navegador.new_context(viewport={"width": 1366, "height": 900}, locale="pt-BR",
                                             accept_downloads=True, timezone_id="America/Sao_Paulo")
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
            passos(pagina)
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


def passos(pagina) -> None:
    n = [0]
    estado: dict = {"pedidos": [], "previas": []}
    pagina.on("request", lambda r: r.method == "POST" and r.url.endswith("/api/c/anuncios")
              and estado["pedidos"].append(json.loads(r.post_data or "{}")))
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

    def tid(nome: str):
        return pagina.get_by_test_id(nome)

    def visivel(seletor: str):
        return pagina.locator(f"{seletor} >> visible=true").first

    def sem_vazamento(onde: str) -> None:
        texto = pagina.inner_text("body").lower()
        achados = [p for p in PROIBIDOS if p in texto]
        assert not achados, f"{onde}: {achados}"

    with passo("1. assinar o plano Essencial em Configurações (pagamento simulado); Premium em validação"):
        pagina.goto(BASE + "/configuracoes", wait_until="networkidle")
        assert tid("subscribe-premium").is_disabled()                       # plano em validação não se assina
        tid("subscribe-essencial").click()
        pagina.wait_for_selector("text=Plano ativado (simulação).")
        st, painel = api("/api/lab/painel")
        cli = [c for c in painel["financeiro"]["clientes"] if c["plano"] == "essencial"]
        assert len(cli) == 1 and cli[0]["videos_restantes"] == 30 and cli[0]["pago_centavos"] == 7999, cli
        assert "R$ 79,99" in pagina.inner_text("main").replace("\xa0", " ")
        sem_vazamento("Configurações")

    with passo("2. início com a franquia de 30 e o botão principal; navegação com cinco seções"):
        pagina.goto(BASE + "/", wait_until="networkidle")
        assert "30" in tid("home-allowance").inner_text()
        nav = visivel("nav[aria-label='Navegação principal']")
        assert nav.get_by_role("link").count() == 5 and "Meu plano" not in nav.inner_text()
        tid("home-cta").click()
        pagina.wait_for_url("**/criar")

    with passo("3. produto e modo: nenhum modo pré-escolhido; exemplos rotulados; envio inválido recusado"):
        pagina.evaluate("Object.keys(localStorage).filter(k => k.startsWith('cenara.criacao')).forEach(k => localStorage.removeItem(k))")
        pagina.reload(wait_until="networkidle")
        modos = pagina.locator("[role=radio][data-mode]")
        assert sorted(modos.evaluate_all("els => els.map(e => e.dataset.mode)")) == sorted(
            ["auto", "pov_unboxing", "pov_review", "ugc_review", "cinematico", "demonstracao", "moda"])
        assert pagina.locator("[role=radio][data-mode][aria-checked=true]").count() == 0
        assert pagina.locator("[data-mode] >> text=Exemplo").count() == 7
        corpo = pagina.inner_text("main")
        for removido in ("clipes ilustrativos", "Usar um produto já enviado", "Ctrl+V", "Rascunho salvo", "Descartar", "Etapa 1"):
            assert removido not in corpo, removido
        assert tid("next").is_disabled()
        arquivo = pagina.locator("[data-testid=upload-photo] input[type=file]")
        arquivo.set_input_files(str(FIX / "nao_e_imagem.png"))
        pagina.wait_for_selector("text=Envie uma imagem PNG, JPG ou WEBP.")
        arquivo.set_input_files(str(FIX / "produto.png"))
        pagina.wait_for_selector("[data-testid=upload-photo] img", timeout=30000)
        assert tid("next").is_disabled()                                     # falta o modo
        pagina.locator("[data-mode=pov_review]").click()
        assert pagina.locator("[data-mode=pov_review]").get_attribute("aria-checked") == "true"
        corpo = pagina.inner_text("main").lower()
        for removido in ("recortar", "ambiente", "som de fundo", "música", "formato do vídeo", "proporção", "resolução"):
            assert removido not in corpo, removido
        tid("details-toggle").click()
        pagina.get_by_label("Nome", exact=True).fill("Garrafa térmica azul")
        pagina.wait_for_function("() => !document.querySelector('[data-testid=next]').disabled", timeout=30000)
        sem_vazamento("Produto e modo")

    with passo("4. a criação sobrevive a recarregar a página"):
        pagina.reload(wait_until="networkidle")
        assert pagina.locator("[data-mode=pov_review]").get_attribute("aria-checked") == "true"
        assert pagina.locator("[data-testid=upload-photo] img").count() == 1

    with passo("4b. sair pede para salvar; o rascunho fica em Meus vídeos e continua de onde parou"):
        visivel("nav[aria-label='Navegação principal']").get_by_role("link", name="Meus vídeos").click()
        tid("exit-dialog").wait_for()
        tid("exit-stay").click()
        tid("exit-dialog").wait_for(state="detached")
        assert "/criar" in pagina.url
        visivel("nav[aria-label='Navegação principal']").get_by_role("link", name="Meus vídeos").click()
        tid("exit-save").click()
        pagina.wait_for_url("**/meus-videos?aba=rascunhos")                  # cai direto na aba Rascunhos
        rascunho = pagina.locator("[data-testid=draft-card]").first
        rascunho.wait_for()
        assert "Garrafa térmica azul" in rascunho.inner_text()
        assert pagina.locator("[data-testid=ad-thumb]").count() == 0          # vídeos e rascunhos nunca empilhados
        assert tid("tab-count-rascunhos").inner_text().strip() == "1"
        st, painel = api("/api/lab/painel")
        assert painel["financeiro"]["pedidos"] == [] and estado["pedidos"] == []      # rascunho não usa a franquia
        rascunho.get_by_role("link", name="Continuar a edição de Garrafa térmica azul").click()
        pagina.wait_for_url("**/criar?rascunho=*")
        pagina.wait_for_selector("[data-mode=pov_review][aria-checked=true]")
        assert pagina.locator("[data-testid=upload-photo] img").count() == 1
        tid("next").click()

    with passo("5. narração desligada esconde as vozes; ligada, ouvir a prévia"):
        pagina.wait_for_selector("[data-testid=voice-library]")
        tid("toggle-narration").click()
        assert tid("toggle-narration").get_attribute("aria-checked") == "false"
        assert pagina.locator("[data-testid=voice-library]").count() == 0
        tid("toggle-narration").click()
        pagina.wait_for_selector("[data-voice=julia]")
        assert pagina.locator("[data-voice]").count() == len(VOZES)
        pagina.get_by_role("button", name="Ouvir Júlia").click()
        fim = time.time() + 10
        while not estado["previas"] and time.time() < fim:
            pagina.wait_for_timeout(200)
        assert estado["previas"] and estado["previas"][0] in (200, 206), estado["previas"]   # 206: áudio por partes
        assert tid("next").is_disabled()                                     # sem voz escolhida, não segue

    with passo("6. escolher a voz, as legendas e o estilo (15 estilos)"):
        pagina.get_by_role("radio", name="Escolher Júlia").click()
        tid("toggle-captions").click()
        assert pagina.locator("[role=radiogroup][aria-label='Estilo das legendas']").count() == 0
        tid("toggle-captions").click()
        estilos = pagina.locator("[role=radiogroup][aria-label='Estilo das legendas'] [role=radio]")
        assert estilos.count() == 6                                          # Missão 9: compacta, 6 + "Ver todos"
        pagina.get_by_role("button", name="Ver todos os estilos (15)").click()
        assert estilos.count() == 15
        pagina.get_by_role("radio", name="Dinâmico").click()
        sem_vazamento("Personalização")

    with passo("7. idioma do vídeo em inglês não muda o idioma do aplicativo"):
        grupo = pagina.locator("[role=radiogroup][aria-label='Idioma do vídeo']")
        grupo.get_by_role("radio", name="English (US)").click()
        assert pagina.evaluate("document.documentElement.lang") == "pt-BR"
        assert pagina.get_by_role("heading", name="Idioma do vídeo").count() == 1
        grupo.get_by_role("radio", name="Português (Brasil)").click()
        pagina.wait_for_selector("[data-voice=julia]")
        if pagina.locator("[data-voice=julia] [role=radio][aria-checked=true]").count() == 0:
            pagina.get_by_role("radio", name="Escolher Júlia").click()
        tid("next").click()

    with passo("8. revisão sem custo e um clique cria um pedido só, com todas as opções"):
        pagina.wait_for_selector("[data-testid=create-submit]:not([disabled])", timeout=30000)
        resumo = tid("summary").inner_text()
        for esperado in ("POV Review", "Júlia", "Português (Brasil)", "Dinâmico"):
            assert esperado in resumo, (esperado, resumo)
        assert "R$" not in resumo and "US$" not in resumo, resumo                  # custo nunca aparece
        sem_vazamento("Revisar")
        assert estado["pedidos"] == []
        tid("create-submit").dblclick()
        pagina.wait_for_url("**/anuncio/*", timeout=30000)
        pagina.wait_for_timeout(800)
        corpo = estado["pedidos"][0]
        assert {k: corpo.get(k) for k in ("formato", "narracao", "legendas", "estilo_legenda", "idioma", "voz", "nome")} == {
            "formato": "pov_review", "narracao": True, "legendas": True, "estilo_legenda": "dinamica",
            "idioma": "pt-BR", "voz": "julia", "nome": "Garrafa térmica azul"}, corpo
        assert corpo.get("confirmado") is True and corpo.get("chave"), corpo
        st, painel = api("/api/lab/painel")
        assert len(painel["financeiro"]["pedidos"]) == 1, painel["financeiro"]["pedidos"]   # clique duplo: um pedido
        assert pagina.evaluate("Object.keys(localStorage).filter(k => k.startsWith('cenara.criacao'))") == []
        assert tid("exit-dialog").count() == 0                                   # gerar não pergunta se quer salvar
        estado["vid"] = pagina.url.rsplit("/", 1)[-1]

    with passo("9. progresso (simulado) sem porcentagem inventada, até o vídeo pronto"):
        fim = time.time() + 300
        vistos = 0
        while time.time() < fim:
            if tid("player").count():
                break
            if tid("steps").count():
                vistos += 1
                assert "%" not in pagina.inner_text("main"), "porcentagem inventada"
            pagina.wait_for_timeout(400)
        tid("player").wait_for(timeout=5000)
        assert vistos > 0, "as etapas de produção não apareceram"

    with passo("10. baixar o vídeo"):
        with pagina.expect_download() as d:
            tid("download").click()
        destino = SAIDA / d.value.suggested_filename
        d.value.save_as(str(destino))
        assert destino.suffix == ".mp4" and destino.stat().st_size > 50_000, (destino, destino.stat().st_size)
        assert destino.read_bytes()[4:8] == b"ftyp"
        sem_vazamento("Vídeo pronto")
        # o roteiro "da IA" falsa termina chamando para o carrinho: a correção local tira a frase e o texto na tela,
        # então o vídeo novo não precisa do aviso de carrinho (Missão 10, fase D)
        assert tid("share-panel").count() == 1 and tid("share-cart-warning").count() == 0
        assert "carrinho" not in pagina.locator("main").inner_text().lower()

    with passo("11. planejar a publicação pelo vídeo (caminho A), sem usar vídeo do plano"):
        assert tid("post-suggestion").locator("textarea").count() == 0     # sem editor concorrente no vídeo
        tid("plan-from-video").click()
        tid("plan-editor").wait_for()
        pagina.wait_for_function("() => document.querySelector('[data-testid=plan-text]').value.length > 0", timeout=10000)
        # a IA falsa sugere #tiktokshop: sem produto vinculado, a hashtag de loja sai da sugestão (Missão 10)
        tags = tid("plan-tags").input_value().lower()
        assert "#achadinhos" in tags and "tiktokshop" not in tags, tags
        tid("plan-text").fill("Garrafa térmica azul, gelada o dia todo.\n\nVídeo criado com IA.")
        tid("plan-save").click()
        tid("plan-editor").wait_for(state="detached")
        tid("video-plans").wait_for()
        assert "Planejado" in tid("video-plans").inner_text()
        st, painel = api("/api/lab/painel")
        assert len(painel["financeiro"]["pedidos"]) == 1                    # nenhum pedido novo

    with passo("12. publicar no TikTok (SIMULAÇÃO): conectar, agendar, cancelar e publicar"):
        tid("sim-section").locator("summary").click()                       # a simulação fica recolhida e separada
        tid("connect-demo").click()
        tid("privacy").wait_for()
        assert "Simulado" in tid("publish-panel").inner_text()
        envio = tid("publish-submit")
        assert envio.is_disabled()                                          # sem privacidade escolhida (sem padrão)
        assert tid("privacy").inner_text().strip() == "Escolha quem pode ver"
        for s in tid("publish-panel").get_by_role("switch").all():          # interações e divulgação desligadas
            assert s.get_attribute("aria-checked") == "false"
        tid("privacy").click()
        pagina.get_by_role("option", name="Só eu").click()
        assert envio.is_disabled()                                          # falta o consentimento
        tid("publish-panel").get_by_role("button", name="Agendar", exact=True).click()
        tid("consent").check()
        assert not envio.is_disabled() and envio.inner_text().strip() == "Agendar (simulação)"
        envio.click()
        pagina.wait_for_selector("[data-testid=publication][data-state=agendada]", timeout=15000)
        tid("publish-panel").get_by_role("button", name="Cancelar publicação").click()
        pagina.wait_for_selector("[data-testid=publication][data-state=cancelada]", timeout=15000)
        tid("publish-panel").get_by_role("button", name="Publicar agora").click()
        tid("consent").check()
        envio.click()
        pagina.wait_for_selector("[data-testid=publication][data-state=publicada]", timeout=60000)
        assert "Publicada (simulação)" in tid("publish-panel").inner_text()
        sem_vazamento("Publicar no TikTok")

    with passo("12b. Publicações: o plano no calendário, planejar no dia (caminho B) e informar o envio ao TikTok"):
        pagina.goto(BASE + "/publicacoes", wait_until="networkidle")
        tid("calendar").wait_for()
        assert pagina.locator("[data-testid=calendar-entry]").count() + pagina.locator("[data-testid=plan-row]").count() >= 1
        corpo = pagina.inner_text("main")
        assert "Post com produto" not in corpo and "TikTok Shop" not in corpo   # nada depende do carrinho
        tid("plan-on-day").click()
        tid("plan-editor").wait_for()
        tid("plan-video").click()
        pagina.get_by_role("option").first.click()
        pagina.wait_for_function("() => document.querySelector('[data-testid=plan-text]').value.length > 0", timeout=10000)
        tid("plan-save").click()
        tid("plan-editor").wait_for(state="detached")
        pagina.locator("[data-testid=day-panel] [data-testid=plan-row]").first.click()
        tid("plan-detail").wait_for()
        assert "confirmado pelo TikTok" not in tid("plan-detail").inner_text()
        tid("plan-to-aguardando_tiktok").click()
        pagina.wait_for_selector("[data-testid=plan-detail] [data-testid=plan-state][data-state=aguardando_tiktok]", timeout=10000)
        pagina.keyboard.press("Escape")
        st, painel = api("/api/lab/painel")
        assert len(painel["financeiro"]["pedidos"]) == 1                    # planejar não usa a franquia
        sem_vazamento("Publicações")

    with passo("12c. Produtos em alta: exemplo sem métrica vira foto trocável; link do TikTok ou interno recusado sem rede"):
        pagina.goto(BASE + "/radar", wait_until="networkidle")
        tid("radar-list").wait_for()
        texto = tid("radar-list").inner_text().lower()
        assert not any(p in texto for p in ("comissão", "tendência", "subindo", "vendas", "★")), texto[:300]
        assert "preço de exemplo" in texto and "dados de exemplo" in texto
        pagina.wait_for_function("() => { const i = document.querySelector('[data-testid=radar-card] img'); "
                                 "return i && i.complete && i.naturalWidth === 720; }", timeout=10000)
        tid("import-url").fill("https://www.tiktok.com/@loja/video/1")
        tid("import-submit").click()
        tid("import-error").wait_for()
        assert "TikTok" in tid("import-error").inner_text()
        tid("import-url").fill("https://127.0.0.1/admin")
        tid("import-submit").click()
        pagina.wait_for_function("() => (document.querySelector('[data-testid=import-error]')?.textContent || '')"
                                 ".includes('endereço do site')", timeout=10000)
        pagina.locator("[data-testid=radar-card][data-id=garrafa-termica] [data-testid=radar-create]").click()
        pagina.wait_for_url("**/criar")
        tid("demo-photo-notice").wait_for()
        assert pagina.locator("[data-testid=upload-photo] img").count() == 1
        st, painel = api("/api/lab/painel")
        assert len(painel["financeiro"]["pedidos"]) == 1                    # nada foi gerado
        sem_vazamento("Produtos em alta")
        pagina.evaluate("Object.keys(localStorage).filter(k => k.startsWith('cenara.criacao'))"
                        ".forEach(k => localStorage.removeItem(k))")

    with passo("13. 30 vídeos viram 29; nenhuma página mostra dado técnico; endereços antigos levam a Configurações"):
        pagina.goto(BASE + "/", wait_until="networkidle")
        assert "29" in tid("home-allowance").inner_text()
        pagina.goto(BASE + "/meu-plano", wait_until="networkidle")
        pagina.wait_for_url("**/configuracoes*")
        for caminho in ("/meus-videos", "/publicacoes", "/configuracoes", f"/anuncio/{estado['vid']}"):
            pagina.goto(BASE + caminho, wait_until="networkidle")
            pagina.wait_for_timeout(500)
            sem_vazamento(caminho)
        pagina.goto(BASE + "/publicacoes", wait_until="networkidle")
        assert "simulação" in pagina.inner_text("main").lower()

    with passo("14. idioma do aplicativo e tema persistem; idioma do vídeo continua pt-BR"):
        visivel("[data-testid=language-menu]").click()
        tid("lang-en").click()
        pagina.wait_for_function("() => document.documentElement.lang === 'en'")
        visivel("[data-testid=theme-menu]").click()
        tid("theme-dark").click()
        pagina.reload(wait_until="networkidle")
        assert pagina.evaluate("document.documentElement.lang") == "en"
        assert pagina.evaluate("document.documentElement.classList.contains('dark')")
        assert pagina.get_by_role("link", name="Create video").count() >= 1
        pagina.goto(BASE + "/criar", wait_until="networkidle")
        pagina.evaluate("Object.keys(localStorage).filter(k => k.startsWith('cenara.criacao')).forEach(k => localStorage.removeItem(k))")
        pagina.reload(wait_until="networkidle")
        pagina.locator("[data-mode=cinematico]").click()
        pagina.locator("[data-testid=upload-photo] input[type=file]").set_input_files(str(FIX / "produto.png"))
        pagina.wait_for_function("() => !document.querySelector('[data-testid=next]').disabled", timeout=30000)
        tid("next").click()
        grupo = pagina.locator("[role=radiogroup][aria-label='Video language']")
        assert grupo.get_by_role("radio", name="Português (Brasil)").get_attribute("aria-checked") == "true"
        visivel("[data-testid=language-menu]").click()
        tid("lang-pt-BR").click()
        visivel("[data-testid=theme-menu]").click()
        tid("theme-light").click()

    with passo("15. o dono vê o gasto simulado no laboratório"):
        st, d = api("/api/lab/painel")
        f = d["financeiro"]
        ped = [p for p in f["pedidos"] if p["video"] == estado["vid"]]
        assert ped and ped[0]["estado"] == "entregue" and ped[0]["simulado"] == 1, ped
        assert ped[0]["gasto_micro"] > 0 and f["gasto_real_micro"] == 0, f
        simulados = [g for g in ped[0]["gastos"] if g["simulado"]]
        reais = [g for g in ped[0]["gastos"] if not g["simulado"]]       # o texto gratuito: chamada real de US$ 0
        assert simulados and all(g["origem"] == "simulado" for g in simulados), ped[0]["gastos"]
        assert sum(g["usd_micro"] for g in reais) == 0, reais
        pagina.goto(BASE + "/laboratorio#financeiro", wait_until="networkidle")
        pagina.wait_for_timeout(800)
        assert "simulado" in pagina.inner_text("body").lower()


if __name__ == "__main__":
    sys.exit(main())
