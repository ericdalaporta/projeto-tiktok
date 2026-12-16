"""Capturas da área do cliente (React) em cinco tamanhos de tela, claro e escuro, com conferências de usabilidade.

Sobe o servidor FALSO (tests/e2e/servidor_falso.py: nada é gerado de verdade, nenhuma chamada sai do computador,
produção SIMULADA e marcada) com dados temporários. A foto do "produto" é uma ilustração sintética desenhada aqui
(SVG → PNG), sem marca nem imagem de terceiros. Prepara pela API: um cliente com plano, dois anúncios prontos, um em
produção (o servidor falso segura o vídeo), uma conta de DEMONSTRAÇÃO do TikTok e uma publicação agendada (simulada).

Fotografa: início vazio (sem plano) e com dados, biblioteca vazia e cheia, as três etapas da criação (produto e modo,
erro de envio, personalização com vozes e legendas, revisão), a Moda, o aviso "Salvar sua criação?" ao sair, Meus
vídeos com rascunhos, vídeo em produção, vídeo pronto, publicações (com calendário), radar, configurações,
carregamento, erro (vídeo inexistente) e as abas do laboratório (só no computador, tema claro).
Missão 10: calendário com planos, detalhe do plano com o painel de compartilhar, editor do plano, Produtos em alta
(com o erro de importar um link do TikTok, recusado sem rede) e a criação aberta com a foto de demonstração.

Em cada página confere: rolagem horizontal, alvos de toque menores que 40 px no celular, botões/links sem nome
acessível, imagens sem texto alternativo, campos sem rótulo e erros de JavaScript.

Uso (o Playwright fica num ambiente separado; não é dependência do app):
    pw/Scripts/python docs/ui/capturas.py <python do app> <porta> <pasta de saída> [raiz do código] [telas] [temas]
telas: separadas por vírgula (ex.: 1440x900,390x844); temas: light,dark.
"""
from __future__ import annotations

import json
import re
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

PYTHON = sys.argv[1]
PORTA = int(sys.argv[2])
SAIDA = Path(sys.argv[3])
RAIZ = Path(sys.argv[4]).resolve() if len(sys.argv) > 4 and sys.argv[4] else Path(__file__).resolve().parents[2]
BASE = f"http://127.0.0.1:{PORTA}"
DATA = Path(tempfile.mkdtemp(prefix="tss-capturas-"))
TODAS = {"1920x1080": (1920, 1080, False), "1440x900": (1440, 900, False), "1366x768": (1366, 768, False),
         "390x844": (390, 844, True), "360x800": (360, 800, True)}
TELAS = {k: TODAS[k] for k in (sys.argv[5].split(",") if len(sys.argv) > 5 and sys.argv[5] else TODAS)}
TEMAS = sys.argv[6].split(",") if len(sys.argv) > 6 and sys.argv[6] else ["light", "dark"]
# "tela": só o que cabe na janela (barra lateral e barras fixas no lugar certo); padrão: a página inteira
PAGINA_INTEIRA = not (len(sys.argv) > 7 and sys.argv[7] == "tela")
ABAS_LAB = ("visao", "provedores", "modelos", "vozes", "modos", "qualidade", "piloto", "financeiro", "comercial", "publicacao")

# uma garrafa ilustrada, sem marca: a "foto do produto" das capturas
PRODUTO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200">
<defs><linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eeece6"/><stop offset="1" stop-color="#d9d5cb"/></linearGradient>
<linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1f4f5c"/><stop offset=".45" stop-color="#3f8597"/><stop offset="1" stop-color="#173c46"/></linearGradient>
<linearGradient id="t" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#2a2a2e"/><stop offset=".5" stop-color="#55555c"/><stop offset="1" stop-color="#1c1c20"/></linearGradient>
<radialGradient id="s" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#000" stop-opacity=".28"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient></defs>
<rect width="900" height="1200" fill="url(#f)"/><ellipse cx="450" cy="1010" rx="230" ry="38" fill="url(#s)"/>
<rect x="330" y="250" width="240" height="760" rx="70" fill="url(#g)"/>
<rect x="352" y="300" width="22" height="640" rx="11" fill="#fff" opacity=".22"/>
<rect x="365" y="150" width="170" height="130" rx="26" fill="url(#t)"/>
<rect x="395" y="110" width="110" height="60" rx="18" fill="url(#t)"/>
<rect x="330" y="560" width="240" height="110" fill="#f4f1ea" opacity=".92"/>
<rect x="370" y="598" width="160" height="10" rx="5" fill="#1f4f5c" opacity=".7"/><rect x="395" y="622" width="110" height="8" rx="4" fill="#1f4f5c" opacity=".45"/>
</svg>"""

CONFERIR = """(movel) => {
  const out = {largura_documento: document.documentElement.scrollWidth, largura_tela: innerWidth,
               toque_pequeno: [], sem_nome: [], imagem_sem_alt: [], campo_sem_rotulo: []};
  const visivel = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none"; };
  const nome = (e) => (e.getAttribute("aria-label") || e.getAttribute("title") || e.textContent || e.value || "").trim();
  const rotulo = (e) => (e.id && document.querySelector(`label[for="${e.id}"]`)) || e.closest("label") ||
    e.getAttribute("aria-label") || e.getAttribute("aria-labelledby") || e.getAttribute("title");
  const curto = (e) => (e.outerHTML || "").slice(0, 90);
  for (const e of document.querySelectorAll("button, a[href], [role=button], [role=radio], [role=tab], [role=switch], input[type=checkbox], select")) {
    if (!visivel(e)) continue;
    const r = e.getBoundingClientRect();
    if (movel && (r.height < 40 || r.width < 40) && !e.closest("p, li, dd") && e.tagName !== "INPUT") out.toque_pequeno.push(`${Math.round(r.width)}×${Math.round(r.height)} ${curto(e)}`);
    if ((e.tagName === "BUTTON" || e.tagName === "A") && !nome(e) && !e.querySelector("img[alt]:not([alt=''])")) out.sem_nome.push(curto(e));
  }
  for (const e of document.querySelectorAll("img")) if (visivel(e) && !e.hasAttribute("alt")) out.imagem_sem_alt.push(curto(e));
  for (const e of document.querySelectorAll("input:not([type=hidden]):not([type=file]), textarea, select:not([aria-hidden=true])"))
    if (visivel(e) && !rotulo(e)) out.campo_sem_rotulo.push(curto(e));
  return out;
}"""


def subir():
    # LIMITES=0: as capturas repetem os mesmos passos em cada tamanho e tema; o limite de tentativas tem testes próprios
    env = {**os.environ, "DATA_DIR": str(DATA), "PYTHONIOENCODING": "utf-8", "LIMITES": "0"}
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


def controle(**k) -> None:
    arq = DATA / "falso.json"
    atual = json.loads(arq.read_text("utf-8")) if arq.exists() else {}
    arq.write_text(json.dumps({**atual, **k}), "utf-8")


def desenhar_produto(nav) -> Path:
    destino = DATA / "fixtures" / "garrafa.png"
    pg = nav.new_page(viewport={"width": 900, "height": 1200})
    pg.set_content(f"<body style='margin:0'>{PRODUTO_SVG}</body>")
    pg.screenshot(path=str(destino))
    pg.close()
    return destino


def esperar(req, vid: str, limite: float = 300) -> dict:
    fim = time.time() + limite
    while time.time() < fim:
        a = req.get(BASE + f"/api/c/anuncios/{vid}").json()
        if a["estado"] != "produzindo":
            assert a["estado"] == "pronto", a
            return a
        time.sleep(1)
    raise RuntimeError("o anúncio não ficou pronto")


def preparar(req, foto: Path) -> dict:
    """Produção simulada, vozes com prévia de teste, plano Essencial pago (simulado), dois anúncios prontos, um em
    produção, uma conta de demonstração e uma publicação agendada."""
    assert req.post(BASE + "/api/lab/config", data={"producao_simulada": True}).ok
    for v in ("julia", "gui", "sara", "bruno"):
        assert req.post(BASE + f"/api/lab/vozes/{v}/previa-teste").ok
        assert req.post(BASE + f"/api/lab/vozes/{v}", data={"visivel": True}).ok
    assert req.get(BASE + "/api/c/conta").ok                         # cria a sessão do cliente (cookie)
    r = req.post(BASE + "/api/c/assinatura", data={"plano": "essencial", "chave": "captura-1"})
    assert r.ok, r.text()
    r = req.post(BASE + "/api/v/upload", multipart={"file": {"name": "garrafa.png", "mimeType": "image/png",
                                                             "buffer": foto.read_bytes()}})
    assert r.ok, r.text()
    url = r.json()["url"]
    pedidos = [
        {"chave": "captura-a", "foto": url, "voz": "julia", "nome": "Garrafa térmica 500 ml", "preco": "R$ 59,90",
         "caracteristicas": "Mantém gelado por 24 h\nTampa com trava", "formato": "pov_review", "narracao": True,
         "legendas": True, "estilo_legenda": "padrao", "idioma": "pt-BR"},
        {"chave": "captura-b", "foto": url, "nome": "Garrafa térmica (vitrine)", "formato": "cinematico",
         "narracao": False, "legendas": True, "estilo_legenda": "minima", "idioma": "pt-BR"},
    ]
    prontos = []
    for p in pedidos:
        r = req.post(BASE + "/api/c/anuncios", data={**p, "confirmado": True})
        assert r.ok, r.text()
        prontos.append(esperar(req, r.json()["id"]))
    controle(video_espera=1, video_espera_max=3600)                   # o próximo fica "em produção" até o fim
    r = req.post(BASE + "/api/c/anuncios", data={"chave": "captura-c", "foto": url, "voz": "gui", "formato": "auto",
                                                 "narracao": True, "legendas": True, "confirmado": True,
                                                 "nome": "Garrafa térmica (automático)"})
    assert r.ok, r.text()
    produzindo = r.json()["id"]
    conta = req.post(BASE + "/api/c/tiktok/contas", data={"apelido": "loja_demonstracao", "simulada": True})
    assert conta.ok, conta.text()
    cid = conta.json()["id"]
    quando = (datetime.now(timezone.utc) + timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
    r = req.post(BASE + f"/api/c/anuncios/{prontos[0]['id']}/publicacoes",
                 data={"chave": "captura-pub", "conta": cid, "privacidade": "SELF_ONLY", "consentimento": True,
                       "legenda": prontos[0]["legenda"], "hashtags": prontos[0]["hashtags"],
                       "quando": quando.isoformat().replace("+00:00", "Z")})
    assert r.ok, r.text()
    # Missão 10: planos de publicação (sem conta conectada): dois no mesmo dia e um dois dias depois, em Brasília
    planos = []
    for i, (video, dias, hora) in enumerate(((prontos[0], 1, 18), (prontos[1], 1, 12), (prontos[0], 2, 9))):
        dia = datetime.now(timezone(timedelta(hours=-3))) + timedelta(days=dias)
        quando = dia.replace(hour=hora, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        r = req.post(BASE + "/api/c/planos-publicacao",
                     data={"chave": f"captura-plano-{i}", "video": video["id"], "fuso": "America/Sao_Paulo",
                           "quando": quando.isoformat().replace("+00:00", "Z")})
        assert r.ok, r.text()
        planos.append(r.json()["id"])
    return {"pronto": prontos[0]["id"], "produzindo": produzindo, "plano": planos[0]}


def main() -> int:
    SAIDA.mkdir(parents=True, exist_ok=True)
    proc = subir()
    relatorio: dict = {"raiz": str(RAIZ), "telas": {}}
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge", headless=True)
            foto = desenhar_produto(nav)
            base = nav.new_context()                     # a sessão do cliente (cookie) vale para todas as telas
            ids = preparar(base.request, foto)
            sessao = base.storage_state()
            base.close()
            paginas = {"inicio": "/", "meus-videos": "/meus-videos", "anuncio-pronto": f"/anuncio/{ids['pronto']}",
                       "produzindo": f"/anuncio/{ids['produzindo']}", "publicacoes": "/publicacoes",
                       "configuracoes": "/configuracoes", "radar": "/radar",
                       "meus-videos-aba-rascunhos": "/meus-videos?aba=rascunhos",
                       "erro-video-inexistente": "/anuncio/" + "0" * 32}
            for tela, (w, h, movel) in TELAS.items():
                for tema in TEMAS:
                    chave = f"{tela}_{tema}"
                    rel = relatorio["telas"].setdefault(chave, {})
                    erros: list[str] = []

                    def contexto(estado):
                        ctx = nav.new_context(viewport={"width": w, "height": h}, locale="pt-BR", storage_state=estado,
                                              device_scale_factor=1, is_mobile=movel, has_touch=movel,
                                              color_scheme=tema, reduced_motion="reduce",
                                              timezone_id="America/Sao_Paulo")
                        ctx.add_init_script(f"try{{localStorage.setItem('cenara.tema','{tema}');"
                                            "localStorage.setItem('cenara.idioma','pt-BR')}catch(e){}")
                        pg = ctx.new_page()
                        pg.on("pageerror", lambda e: erros.append(str(e)[:200]))
                        return ctx, pg

                    def foto_de(pg, nome, inteira=None):
                        pg.wait_for_timeout(500)
                        pg.screenshot(path=str(SAIDA / f"{nome}_{chave}.png"),
                                      full_page=PAGINA_INTEIRA if inteira is None else inteira)
                        rel[nome] = pg.evaluate(CONFERIR, movel)

                    # sem plano: início vazio e biblioteca vazia (outro navegador, outra sessão)
                    ctx, pg = contexto(None)
                    pg.goto(BASE + "/", wait_until="networkidle")
                    foto_de(pg, "inicio-vazio")
                    pg.goto(BASE + "/meus-videos", wait_until="networkidle")
                    foto_de(pg, "meus-videos-vazio")
                    ctx.close()

                    ctx, pg = contexto(sessao)
                    for nome, caminho in paginas.items():
                        pg.goto(BASE + caminho, wait_until="networkidle")
                        foto_de(pg, nome)
                    # carregando: a lista de vídeos demora a responder
                    pg.route("**/api/c/anuncios*", lambda rota: (time.sleep(2.5), rota.continue_()))
                    pg.goto(BASE + "/meus-videos", wait_until="commit")
                    pg.wait_for_timeout(900)
                    pg.screenshot(path=str(SAIDA / f"carregando_{chave}.png"), full_page=False)
                    pg.unroute("**/api/c/anuncios*")
                    # Missão 10: planejar pelo vídeo (editor), o plano aberto e o compartilhar com o texto do plano
                    pg.goto(BASE + f"/anuncio/{ids['pronto']}", wait_until="networkidle")
                    pg.get_by_test_id("plan-from-video").click()
                    pg.get_by_test_id("plan-editor").wait_for()
                    foto_de(pg, "plano-editor", inteira=False)
                    pg.keyboard.press("Escape")
                    pg.get_by_test_id("plan-editor").wait_for(state="detached")
                    pg.goto(BASE + f"/publicacoes?plano={ids['plano']}", wait_until="networkidle")
                    pg.get_by_test_id("plan-detail").wait_for()
                    foto_de(pg, "plano-detalhe", inteira=False)
                    pg.get_by_test_id("plan-share").click()
                    pg.get_by_test_id("share-panel").wait_for()
                    pg.get_by_test_id("share-panel").scroll_into_view_if_needed()
                    foto_de(pg, "plano-compartilhar", inteira=False)
                    # Produtos em alta: link do TikTok recusado (sem rede) e "Criar vídeo" com a foto de demonstração
                    pg.goto(BASE + "/radar", wait_until="networkidle")
                    pg.get_by_test_id("import-url").fill("https://www.tiktok.com/@loja/video/1")
                    pg.get_by_test_id("import-submit").click()
                    pg.get_by_test_id("import-error").wait_for()
                    foto_de(pg, "radar-importar-erro", inteira=False)
                    pg.locator("[data-testid=radar-card][data-id=garrafa-termica] [data-testid=radar-create]").click()
                    pg.wait_for_url("**/criar")
                    pg.get_by_test_id("demo-photo-notice").wait_for()
                    foto_de(pg, "criar-produto-demonstracao")
                    # criação, como uma pessoa: produto e modo → personalização → revisar e gerar
                    pg.goto(BASE + "/criar", wait_until="networkidle")
                    pg.evaluate("Object.keys(localStorage).filter(k => k.startsWith('cenara.criacao')).forEach(k => localStorage.removeItem(k))")
                    pg.reload(wait_until="networkidle")
                    foto_de(pg, "criar-1-inicio")
                    pg.locator("[data-testid=upload-photo] input[type=file]").set_input_files(str(DATA / "fixtures" / "nao_e_imagem.png"))
                    pg.wait_for_timeout(1500)
                    foto_de(pg, "criar-1-erro-envio")
                    pg.locator("[data-testid=upload-photo] input[type=file]").set_input_files(str(foto))
                    pg.wait_for_selector("[data-testid=upload-photo] img", timeout=30000)
                    pg.locator("[data-mode=pov_unboxing]").first.click()
                    pg.get_by_test_id("details-toggle").click()
                    pg.get_by_label("Nome", exact=True).fill("Garrafa térmica 500 ml")
                    pg.wait_for_function("() => !document.querySelector('[data-testid=next]').disabled", timeout=30000)
                    foto_de(pg, "criar-1-produto-modo")
                    pg.get_by_test_id("next").click()
                    pg.wait_for_selector("[data-testid=voice-library]")
                    pg.get_by_role("radio", name="Escolher Júlia").first.click()
                    foto_de(pg, "criar-2-personalizacao")
                    # Missão 9: todas as vozes e todos os estilos de legenda abertos (transbordo dentro do contêiner)
                    todas = pg.get_by_role("button", name=re.compile(r"^Todas as vozes"))
                    if todas.count():
                        todas.first.click()
                    pg.get_by_role("button", name=re.compile(r"^Ver todos os estilos")).first.click()
                    foto_de(pg, "criar-2-tudo-aberto")
                    pg.get_by_test_id("next").click()
                    pg.wait_for_selector("[data-testid=summary]")
                    pg.wait_for_timeout(800)
                    foto_de(pg, "criar-3-revisao")
                    # Missão 7: a Moda (sem voz; estilo, quem veste, texto na tela)
                    pg.get_by_role("button", name="Voltar").first.click()
                    pg.get_by_role("button", name="Voltar").first.click()
                    pg.locator("[data-mode=moda]").first.click()
                    pg.wait_for_timeout(300)
                    foto_de(pg, "criar-1-moda")
                    pg.get_by_test_id("next").click()
                    pg.wait_for_selector("[data-testid=fashion-options]")
                    pg.locator("[data-style=lookbook]").first.click()
                    pg.get_by_test_id("fashion-wearer").get_by_role("radio", name="Mulher").click()   # Missão 9: obrigatório
                    pg.get_by_test_id("fashion-text").fill("Vestido midi · tecido leve")
                    foto_de(pg, "criar-2-moda")
                    pg.get_by_test_id("next").click()
                    pg.wait_for_selector("[data-testid=summary]")
                    pg.wait_for_timeout(800)
                    foto_de(pg, "criar-3-moda")
                    # Missão 8: sair no meio pergunta se quer salvar; o rascunho aparece em Meus vídeos
                    menu = pg.locator("nav[aria-label='Navegação principal'] >> visible=true").first
                    menu.get_by_role("link", name="Meus vídeos").click()
                    pg.get_by_test_id("exit-dialog").wait_for()
                    pg.wait_for_timeout(400)
                    pg.screenshot(path=str(SAIDA / f"criar-sair-modal_{chave}.png"), full_page=False)
                    pg.get_by_test_id("exit-save").click()
                    pg.wait_for_url("**/meus-videos?aba=rascunhos")
                    pg.get_by_test_id("drafts-grid").wait_for()
                    foto_de(pg, "meus-videos-rascunhos")
                    rel["_erros_js"] = erros
                    if not movel and tema == "light" and tela in ("1440x900", "1920x1080"):
                        for aba in ABAS_LAB:
                            pg.goto(BASE + f"/laboratorio#{aba}", wait_until="networkidle")
                            pg.wait_for_timeout(700)
                            pg.screenshot(path=str(SAIDA / f"lab-{aba}_{tela}.png"), full_page=PAGINA_INTEIRA)
                    ctx.close()
            nav.close()
    finally:
        controle(video_espera=0)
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
            print(f"{tela:15} {nome:24} rolagem_lateral={'SIM' if larga else 'não'} toque<40={len(r['toque_pequeno'])} "
                  f"sem_nome={len(r['sem_nome'])} img_sem_alt={len(r['imagem_sem_alt'])} "
                  f"campo_sem_rotulo={len(r['campo_sem_rotulo'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
