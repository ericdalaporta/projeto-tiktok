"""Teste de ponta a ponta no navegador (Edge ou Chrome instalados), com provedores falsos: nada é gerado de verdade e
nenhuma chamada sai do computador.

Sobe tests/e2e/servidor_falso.py numa pasta de dados temporária e percorre o fluxo inteiro como uma pessoa:
envio da foto, leitura e correção do produto, roteiro, edição da fala, narração, confirmação do custo, geração das
cenas, revisão, troca de cena por arquivo, volta para uma versão anterior, estilo da legenda, montagem local, download,
recuperação depois de o app fechar no meio e reabertura pela lista. Depois, as falhas: provedor fora do ar, cota
esgotada, saldo insuficiente (com o plano menor), pedido duplicado e arquivo inválido. As mensagens sobre cobrança são
conferidas contra o estado real (pedido enviado ou não).

Uso (o Playwright fica num ambiente separado; não é dependência do app):
    python -m venv pw && pw/Scripts/python -m pip install playwright==1.66.0
    pw/Scripts/python tests/e2e/fluxo.py [python do app] [porta]
Sai com 0 se tudo passou. Relatório e capturas em <pasta temporária>/e2e.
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

from playwright.sync_api import TimeoutError as Demorou
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
PYTHON = sys.argv[1] if len(sys.argv) > 1 else str(RAIZ / ".venv" / "Scripts" / "python.exe")
PORTA = int(sys.argv[2]) if len(sys.argv) > 2 else 8799
BASE = f"http://127.0.0.1:{PORTA}"
DATA = Path(tempfile.mkdtemp(prefix="tss-e2e-"))
SAIDA = DATA / "e2e"
FIX = DATA / "fixtures"


# ── servidor falso ─────────────────────────────────────────────────────────────────────────
class Servidor:
    def __init__(self) -> None:
        self.proc = None

    def subir(self) -> None:
        env = {**os.environ, "DATA_DIR": str(DATA), "PYTHONIOENCODING": "utf-8"}
        log = open(DATA / "servidor.log", "ab")
        self.proc = subprocess.Popen([PYTHON, str(RAIZ / "tests" / "e2e" / "servidor_falso.py"), str(PORTA)],
                                     cwd=RAIZ, env=env, stdout=log, stderr=subprocess.STDOUT)
        for _ in range(120):
            try:
                urllib.request.urlopen(BASE + "/api/v/estado", timeout=2)
                return
            except OSError:
                time.sleep(0.5)
        raise RuntimeError("o servidor de teste não subiu (veja servidor.log)")

    def derrubar(self) -> None:
        """Fecha o app de repente, como uma queda (sem desligamento educado)."""
        if self.proc:
            self.proc.kill()
            self.proc.wait(timeout=20)
            self.proc = None


PAGINA = None


def pausa(segundos: float) -> None:
    """Espera sem travar o navegador: na API síncrona do Playwright, as requisições da página (que passam pela rota
    que bloqueia chamadas externas) só andam enquanto o teste está dentro de uma chamada do Playwright."""
    if PAGINA is not None:
        PAGINA.wait_for_timeout(segundos * 1000)
    else:
        time.sleep(segundos)


def controlar(**campos) -> None:
    arq = DATA / "falso.json"
    atual = json.loads(arq.read_text("utf-8")) if arq.exists() else {}
    tmp = arq.with_suffix(".tmp")
    tmp.write_text(json.dumps({**atual, **campos}), "utf-8")
    os.replace(tmp, arq)


def chamadas() -> dict:
    try:
        return json.loads((DATA / "falso_chamadas.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def api(caminho: str, metodo: str = "GET", corpo: dict | None = None) -> tuple[int, dict]:
    pedido = urllib.request.Request(BASE + caminho, method=metodo, data=json.dumps(corpo).encode() if corpo else None,
                                    headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def esperar_render(vid: str, antes: str, limite: float = 240) -> dict:
    """Espera uma montagem nova (render diferente de `antes`) e a produção parada."""
    fim = time.time() + limite
    while time.time() < fim:
        _, v = api(f"/api/v/videos/{vid}")
        if (v.get("render") or {}).get("url") != antes and not (v.get("job") or {}).get("rodando"):
            return v
        pausa(0.5)
    raise AssertionError("a montagem nova não apareceu a tempo")


def esperar_job(vid: str, limite: float = 240) -> dict:
    fim = time.time() + limite
    while time.time() < fim:
        _, v = api(f"/api/v/videos/{vid}")
        if not (v.get("job") or {}).get("rodando"):
            return v
        pausa(0.5)
    raise AssertionError("a produção não terminou a tempo")


# ── execução ───────────────────────────────────────────────────────────────────────────────
resultados: list[dict] = []


def main() -> int:
    SAIDA.mkdir(parents=True, exist_ok=True)
    servidor = Servidor()
    servidor.subir()
    problemas_da_pagina: list[str] = []
    externas: list[str] = []
    try:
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
            global PAGINA
            PAGINA = pagina
            pagina.on("pageerror", lambda e: problemas_da_pagina.append(f"erro de JavaScript: {e}"))
            pagina.on("response", lambda r: r.status >= 500 and problemas_da_pagina.append(f"{r.status} em {r.url}"))

            def so_local(rota):               # o navegador também não fala com nada fora do computador
                url = rota.request.url
                if url.startswith(BASE) or url.startswith(("data:", "blob:")):
                    return rota.continue_()
                externas.append(url)
                return rota.abort()
            contexto.route("**/*", so_local)
            roteiro_de_testes(pagina, servidor)
            navegador.close()
    finally:
        servidor.derrubar()
    if problemas_da_pagina:
        resultados.append({"passo": "página sem erros de JavaScript nem 5xx", "ok": False, "detalhe": problemas_da_pagina[:8]})
    resultados.append({"passo": "nenhuma requisição para fora do computador", "ok": not externas, "detalhe": externas[:5]})
    (SAIDA / "relatorio.json").write_text(json.dumps({"resultados": resultados, "chamadas_falsas": chamadas()},
                                                     ensure_ascii=False, indent=1), "utf-8")
    falhas = [r for r in resultados if not r["ok"]]
    for r in resultados:
        print(("OK   " if r["ok"] else "FALHA") + " " + r["passo"] + ("" if r["ok"] else f" -> {r.get('detalhe')}"))
    print(f"\n{len(resultados) - len(falhas)} de {len(resultados)} passaram. Relatório: {SAIDA / 'relatorio.json'}")
    return 1 if falhas else 0


def roteiro_de_testes(pagina, servidor: Servidor) -> None:
    n = [0]

    @contextmanager
    def passo(nome: str):
        n[0] += 1
        inicio = time.time()
        print(f"-> {nome}", flush=True)
        try:
            yield
            resultados.append({"passo": nome, "ok": True, "segundos": round(time.time() - inicio, 1)})
        except Exception as exc:              # noqa: BLE001 — registra e segue para os outros passos
            linha = traceback.extract_tb(exc.__traceback__)[-1]
            onde = next((f.lineno for f in reversed(traceback.extract_tb(exc.__traceback__)) if f.filename == __file__), linha.lineno)
            resultados.append({"passo": nome, "ok": False,
                               "detalhe": f"linha {onde}: {type(exc).__name__}: {str(exc)[:300]}"})
        finally:
            try:
                pagina.screenshot(path=str(SAIDA / f"{n[0]:02d}.png"), full_page=True)
            except Exception:                 # noqa: BLE001
                pass

    def botao(nome: str, dentro=None):
        return (dentro or pagina).get_by_role("button", name=nome, exact=True)

    def aviso() -> str:
        el = pagina.locator("#aviso")
        el.wait_for(state="visible", timeout=15000)
        return el.inner_text()

    def enviar_foto(arquivo: Path) -> None:
        with pagina.expect_file_chooser() as fc:
            pagina.click(".solta")
        fc.value.set_files(str(arquivo))

    estado = {"vid": ""}

    def video() -> dict:
        return api(f"/api/v/videos/{estado['vid']}")[1]

    def cena(i: int):
        return pagina.locator(f"#edicao [data-cena='{video()['roteiro']['cenas'][i]['id']}']")

    # 1. envio da foto
    with passo("1. envio da foto do produto"):
        pagina.goto(BASE + "/laboratorio/estudio/criar", wait_until="networkidle")
        pagina.check("input[name=modo][value=gratuito]")
        enviar_foto(FIX / "produto.png")
        pagina.wait_for_function("() => [...document.querySelectorAll('button')].some(b => b.textContent === 'Criar roteiro' && !b.disabled)", timeout=20000)
        botao("Criar roteiro").click()
        pagina.wait_for_url("**/video/*", timeout=20000)
        estado["vid"] = pagina.url.rstrip("/").split("/")[-1]
        pagina.wait_for_selector("#gancho", timeout=60000)

    # 2. leitura do produto e correção
    with passo("2. produto reconhecido e corrigido pela pessoa"):
        pagina.click("summary:has-text('Dados do produto')")
        assert pagina.input_value("input[name=nome]") == "Garrafa térmica azul"
        pagina.fill("input[name=preco]", "R$ 49,90")
        botao("Salvar e gerar outro roteiro").click()
        pagina.wait_for_timeout(500)
        v = esperar_job(estado["vid"])
        assert v["produto"]["preco"] == "R$ 49,90", v["produto"]["preco"]

    # 3. roteiro
    with passo("3. roteiro com 3 cenas e conferência sem alegações graves"):
        pagina.reload(wait_until="networkidle")
        pagina.wait_for_selector("[data-cena] textarea[name=narracao]")
        assert pagina.locator("[data-cena] textarea[name=narracao]").count() == 3
        assert not [x for x in video()["validacao"] if x["gravidade"] == "grave"], video()["validacao"]

    # 4. edição do roteiro
    with passo("4. edição da fala salva no projeto"):
        nova = "Sua água esquenta antes do almoço? Veja esta garrafa térmica azul de aço inox."
        campo = pagina.locator("[data-cena] textarea[name=narracao]").first
        campo.fill(nova)
        campo.press("Tab")
        pagina.wait_for_timeout(1200)
        assert video()["roteiro"]["cenas"][0]["narracao"] == nova

    # 5. narração e aprovação
    with passo("5. narração gravada, ouvida e aprovada"):
        botao("Gravar narração").click()
        pagina.wait_for_selector("#narracao audio", timeout=60000)
        aprovar = botao("Aprovar narração")
        assert aprovar.is_disabled()                       # só depois de ouvir até o fim
        pagina.eval_on_selector("#narracao audio", "a => a.dispatchEvent(new Event('ended'))")
        aprovar.click()
        pagina.wait_for_selector("text=Gerar meu vídeo", timeout=20000)
        assert video()["aprovada"]

    # 6. confirmação do custo
    with passo("6. custo confirmado: créditos da conta Magic Hour e como cada cena será feita"):
        pagina.wait_for_function("() => document.getElementById('custo').textContent.includes('créditos Magic Hour')", timeout=20000)
        antes = chamadas().get("envios", 0)
        botao("Gerar meu vídeo").click()
        dialogo = pagina.locator("dialog")
        dialogo.wait_for(timeout=15000)
        texto = dialogo.inner_text()
        assert "Confirme o custo" in texto and "288 créditos Magic Hour" in texto, texto
        dialogo.locator("summary:has-text('Como cada cena será feita')").click()
        assert dialogo.locator("li").count() == 3
        assert chamadas().get("envios", 0) == antes        # nada foi enviado antes de confirmar
        dialogo.locator("button.principal").click()

    # 7. geração das cenas e montagem
    with passo("7. cenas geradas (3 envios) e vídeo montado, com aviso de uso pessoal"):
        pagina.wait_for_selector("h1:has-text('Seu vídeo está pronto')", timeout=240000)
        assert chamadas().get("envios") == 3, chamadas()
        assert pagina.locator("text=Somente para uso pessoal").count() >= 1
        v = video()
        assert v["render"] and v["uso_pessoal"]

    # 8. revisão de qualidade
    with passo("8. revisão de cada cena (IA e medição local) visível"):
        v = video()
        assert all((c.get("qc") or {}).get("estado") == "feita" for c in v["roteiro"]["cenas"]), [c.get("qc") for c in v["roteiro"]["cenas"]]
        assert pagina.locator("#edicao summary:has-text('Por quê')").count() == 3

    # 9. troca de cena por arquivo
    with passo("9. cena 2 trocada por um arquivo da pessoa, sem custo"):
        envios = chamadas().get("envios")
        render = video()["render"]["url"]
        with pagina.expect_file_chooser() as fc:
            cena(1).get_by_role("button", name="Trocar por arquivo (sem custo)").click()
        fc.value.set_files(str(FIX / "meu_clipe.mp4"))
        v = esperar_render(estado["vid"], render)
        pagina.wait_for_selector("h1:has-text('Seu vídeo')", timeout=60000)
        assert v["roteiro"]["cenas"][1]["clipe"]["arquivo"]
        assert len(v["roteiro"]["cenas"][1].get("anteriores") or []) == 1     # o clipe de IA ficou nas versões
        assert chamadas().get("envios") == envios

    # 10. voltar para uma versão anterior
    with passo("10. versão anterior da cena 2 restaurada, sem custo"):
        pagina.reload(wait_until="networkidle")
        c2 = cena(1)
        c2.locator("summary:has-text('Versões desta cena')").click()
        c2.get_by_role("button", name="Usar esta versão").first.click()
        assert "sem custo" in aviso()
        assert not video()["roteiro"]["cenas"][1]["clipe"]["arquivo"]

    # 11 e 12. estilo da legenda e montagem local
    with passo("11-12. estilo da legenda trocado e vídeo montado de novo no app, sem IA"):
        v = video()
        envios, textos, render = chamadas().get("envios"), chamadas().get("textos"), v["render"]["url"]
        anteriores = len(v.get("montagens_anteriores") or [])
        sel = pagina.locator("#edicao select[name=legenda]")
        outra = sel.locator("option").nth(1).get_attribute("value")
        sel.select_option(outra)
        botao("Aplicar no vídeo (sem custo)").click()
        v = esperar_render(estado["vid"], render)
        pagina.wait_for_selector("h1:has-text('Seu vídeo')", timeout=60000)
        assert v["edicao"]["legenda"] == outra and v["render"]["url"] != render
        assert len(v.get("montagens_anteriores") or []) == anteriores + 1
        assert chamadas().get("envios") == envios and chamadas().get("textos") == textos

    # 13. download
    with passo("13. download do MP4"):
        pagina.reload(wait_until="networkidle")
        with pagina.expect_download() as d:
            botao("Baixar MP4").click()
        caminho = d.value.path()
        assert caminho and Path(caminho).stat().st_size > 20_000

    # falha: pedido duplicado
    with passo("F1. pedido duplicado: um só envio e um só débito"):
        id1 = video()["roteiro"]["cenas"][0]["id"]
        envios = chamadas().get("envios")
        corpo = json.dumps({"fase": "video", "etapas": [{"etapa": "cena", "cena": id1}], "confirmado": True,
                            "max_creditos": 0, "max_externo": 96})
        status = pagina.evaluate("""async ([url, corpo]) => {
            const um = () => fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: corpo}).then(r => r.status);
            return Promise.all([um(), um()]); }""", [f"{BASE}/api/v/videos/{estado['vid']}/gerar", corpo])
        assert sorted(status) == [200, 409], status
        esperar_job(estado["vid"])
        assert chamadas().get("envios") == envios + 1, (chamadas(), envios)

    # falha: saldo insuficiente, com o plano menor
    with passo("F2. saldo insuficiente: plano menor oferecido, nada enviado sem escolha"):
        controlar(saldo=50)
        envios = chamadas().get("envios")
        pagina.reload(wait_until="networkidle")
        c1 = cena(0)
        c1.locator("summary:has-text('Gerar de novo com IA')").click()
        c1.get_by_role("button", name="Refazer esta cena (mostra o custo antes)").click()
        dialogo = pagina.locator("dialog")
        dialogo.wait_for(timeout=15000)
        texto = dialogo.inner_text()
        assert "Saldo menor que o plano" in texto and "50 créditos Magic Hour" in texto and "Nada foi enviado" in texto, texto
        botao("Voltar", dialogo).click()
        id1, id2 = (c["id"] for c in video()["roteiro"]["cenas"][:2])
        st, r = api(f"/api/v/videos/{estado['vid']}/gerar", "POST", {"fase": "video", "etapas": [{"etapa": "cena", "cena": id1}],
                                                                     "confirmado": True, "max_creditos": 0, "max_externo": 96})
        assert st == 402 and "50" in r["error"]["message"], (st, r)
        assert chamadas().get("envios") == envios

    with passo("F3. saldo para 1 de 2 cenas: plano menor mantém a mais importante e só vale com confirmação"):
        controlar(saldo=100)
        envios = chamadas().get("envios")
        pedido = [{"etapa": "cena", "cena": id1}, {"etapa": "cena", "cena": id2}]
        _, p = api(f"/api/v/videos/{estado['vid']}/plano", "POST", {"fase": "video", "etapas": pedido})
        alt = p["alternativa"]
        assert alt["cenas_ia"] == [1] and alt["cenas_foto"] == [2] and alt["total"]["externo"] == 96, alt
        assert not any(c.get("so_foto") for c in video()["roteiro"]["cenas"])       # ver o plano não muda nada
        st, _ = api(f"/api/v/videos/{estado['vid']}/gerar", "POST", {"fase": "video", "etapas": pedido, "confirmado": True,
                                                                     "max_creditos": 0, "max_externo": 96,
                                                                     "foto_nas_cenas": alt["foto_nas_cenas"][:0]})
        assert st == 402                                     # sem aceitar o plano menor, o teto não cobre
        st, _ = api(f"/api/v/videos/{estado['vid']}/gerar", "POST", {"fase": "video", "etapas": pedido, "confirmado": True,
                                                                     "max_creditos": 0, "max_externo": 96,
                                                                     "foto_nas_cenas": alt["foto_nas_cenas"]})
        assert st == 200, st
        v = esperar_job(estado["vid"])
        assert chamadas().get("envios") == envios + 1 and v["roteiro"]["cenas"][1].get("so_foto"), (chamadas(), envios)
        controlar(saldo=500)

    # 14. recuperação depois de o app fechar no meio
    with passo("14. app fechado no meio: mensagem certa e retomada sem novo envio nem nova confirmação"):
        controlar(video_espera=1)
        envios = chamadas().get("envios")
        pagina.reload(wait_until="networkidle")
        c1 = cena(0)
        c1.locator("summary:has-text('Gerar de novo com IA')").click()
        c1.get_by_role("button", name="Refazer esta cena (mostra o custo antes)").click()
        dialogo = pagina.locator("dialog")
        dialogo.wait_for(timeout=15000)
        dialogo.locator("button.principal").click()
        fim = time.time() + 60
        while chamadas().get("envios") == envios and time.time() < fim:
            pausa(0.3)
        assert chamadas().get("envios") == envios + 1
        servidor.derrubar()
        controlar(video_espera=0)
        servidor.subir()
        pagina.goto(f"{BASE}/laboratorio/estudio/video/{estado['vid']}", wait_until="networkidle")
        pagina.wait_for_selector("text=A produção foi interrompida", timeout=20000)
        assert "Nada foi cobrado" not in pagina.inner_text("body")
        _, p = api(f"/api/v/videos/{estado['vid']}/plano", "POST", {"fase": "video", "etapas": [{"etapa": "cena", "cena": id1}]})
        item = next(i for i in p["itens"] if i["etapa"] == "cena")
        assert item["externo"] == 0 and "sem novo envio" in item["rotulo"] and not p["total"]["precisa_confirmar"], p
        retomadas = chamadas().get("retomadas", 0)
        c1 = cena(0)
        c1.locator("summary:has-text('Gerar de novo com IA')").click()
        c1.get_by_role("button", name="Refazer esta cena (mostra o custo antes)").click()
        pagina.wait_for_timeout(800)
        assert pagina.locator("dialog").count() == 0                  # sem novo custo, sem diálogo
        esperar_job(estado["vid"])
        assert chamadas().get("envios") == envios + 1 and chamadas().get("retomadas") == retomadas + 1, chamadas()

    # erro depois do envio: a mensagem não diz que nada foi cobrado
    with passo("F4. falha depois do envio: mensagem diz que o consumo pode ter acontecido"):
        controlar(video="falha_depois_do_envio")
        envios = chamadas().get("envios")
        st, _ = api(f"/api/v/videos/{estado['vid']}/gerar", "POST", {"fase": "video", "etapas": [{"etapa": "cena", "cena": id1}],
                                                                     "confirmado": True, "max_creditos": 0, "max_externo": 96})
        assert st == 200
        v = esperar_job(estado["vid"])
        erro = v["job"]["erro"] + " " + v["roteiro"]["cenas"][0]["erro"]
        assert chamadas().get("envios") == envios + 1
        assert "Nada foi cobrado" not in erro and "pode já ter acontecido" in erro, erro
        controlar(video="ok")

    # 15. reabrir pela lista
    with passo("15. projeto reaberto pela lista Meus vídeos"):
        pagina.goto(BASE + "/laboratorio/estudio/videos", wait_until="networkidle")
        pagina.locator(f"a[href='/laboratorio/estudio/video/{estado['vid']}']").click()
        pagina.wait_for_selector("h1:has-text('Seu vídeo')", timeout=20000)

    # falhas na criação: provedor fora do ar, cota esgotada e arquivo inválido
    with passo("F5. arquivo que não é imagem: recusado com mensagem clara"):
        pagina.goto(BASE + "/laboratorio/estudio/criar", wait_until="networkidle")
        enviar_foto(FIX / "nao_e_imagem.png")
        msg = aviso()
        assert msg and "error" not in msg.lower(), msg

    with passo("F6. provedor de texto fora do ar: mensagem em português e dados para preencher à mão"):
        controlar(texto="503")
        pagina.goto(BASE + "/laboratorio/estudio/criar", wait_until="networkidle")
        pagina.check("input[name=modo][value=gratuito]")
        enviar_foto(FIX / "produto.png")
        pagina.wait_for_function("() => [...document.querySelectorAll('button')].some(b => b.textContent === 'Criar roteiro' && !b.disabled)", timeout=20000)
        botao("Criar roteiro").click()
        pagina.wait_for_url("**/video/*", timeout=20000)
        erro = pagina.locator(".msg.erro").first
        erro.wait_for(timeout=60000)
        assert "indisponível" in erro.inner_text(), erro.inner_text()

    with passo("F7. cota gratuita esgotada: mensagem de limite, sem dizer que nada foi cobrado"):
        controlar(texto="429")
        pagina.fill("input[name=nome]", "Garrafa azul")         # a leitura falhou: a pessoa preenche o nome
        botao("Escrever roteiro").click()
        pagina.wait_for_function("() => [...document.querySelectorAll('.msg.erro')].some(e => e.textContent.includes('limite de uso'))", timeout=60000)
        assert "Nada foi cobrado" not in pagina.inner_text("body")
        controlar(texto="ok")


if __name__ == "__main__":
    sys.exit(main())
