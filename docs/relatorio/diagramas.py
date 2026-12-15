"""Gera os diagramas SVG do relatório geral (monocromáticos, sem dependências)."""
import sys, pathlib
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent)
F = 'font-family="Segoe UI, Inter, Arial, sans-serif"'
def caixa(x, y, w, h, titulo, sub="", forte=False):
    fundo, cor, cor2 = ("#202226", "#FFFFFF", "#C9CED6") if forte else ("#FFFFFF", "#15171B", "#676D78")
    t = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fundo}" stroke="#C9CED6"/>'
    t += f'<text x="{x + w / 2}" y="{y + (h / 2 - 2 if sub else h / 2 + 5)}" text-anchor="middle" {F} font-size="14" font-weight="600" fill="{cor}">{titulo}</text>'
    for k, linha in enumerate(sub.split("|") if sub else []):
        t += f'<text x="{x + w / 2}" y="{y + h / 2 + 15 + 14 * k}" text-anchor="middle" {F} font-size="11.5" fill="{cor2}">{linha}</text>'
    return t
def seta(x1, y1, x2, y2, rot=""):
    t = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#879AB5" stroke-width="1.8" marker-end="url(#p)"/>'
    if rot:
        t += f'<text x="{(x1 + x2) / 2 + 6}" y="{(y1 + y2) / 2 - 5}" {F} font-size="11" fill="#676D78">{rot}</text>'
    return t
def svg(w, h, corpo, titulo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{titulo}">'
            '<defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
            '<path d="M0 0L10 5L0 10z" fill="#879AB5"/></marker></defs>'
            f'<rect width="{w}" height="{h}" fill="#F5F6F8"/><text x="20" y="30" {F} font-size="16" font-weight="700" fill="#15171B">{titulo}</text>{corpo}</svg>')

# 1. arquitetura
c = ""
c += caixa(20, 60, 230, 70, "Navegador do cliente", "React 19 · /painel/ (estático)")
c += caixa(20, 160, 230, 70, "Navegador do dono", "laboratório · só 127.0.0.1")
c += caixa(310, 100, 220, 90, "FastAPI (app.py)", "/api/c → comercial.py|/api/lab → laboratorio.py", True)
c += seta(250, 95, 310, 130); c += seta(250, 195, 310, 165)
c += caixa(590, 50, 230, 70, "criador.py", "roteiro · cenas · montagem")
c += caixa(590, 140, 230, 70, "financeiro.py (SQLite)", "reserva atômica · razão")
c += caixa(590, 230, 230, 70, "planos · registro · simulador", "regras, preços, cenários")
c += seta(530, 125, 590, 85); c += seta(530, 145, 590, 175); c += seta(530, 170, 590, 255)
c += caixa(880, 30, 250, 60, "fal.ai (principal)", "vídeo · voz ElevenLabs · quadro POV")
c += caixa(880, 105, 250, 60, "Runware (complementar)", "preços conferidos · só Premium (em validação)")
c += caixa(880, 180, 250, 60, "OpenRouter :free / Gemini", "leitura do produto e roteiro")
c += caixa(880, 255, 250, 60, "FFmpeg + libass (local)", "1080×1920 · legendas ASS")
for y in (60, 135, 210, 285):
    c += seta(820, 85, 880, y)
c += caixa(310, 250, 220, 60, "data/ (fora do git)", "mídia, vídeos, banco")
c += seta(420, 190, 420, 250)
c += f'<text x="20" y="350" {F} font-size="11.5" fill="#676D78">Chaves só no .env (servidor). O navegador do cliente nunca recebe provedor, modelo, custo ou chave. Publicação no TikTok: simulada.</text>'
(OUT / "arquitetura.svg").write_text(svg(1150, 370, c, "Arquitetura"), encoding="utf-8")

# 2. fluxo de criação
c = ""
passos = [("Foto + modo", "obrigatórios"), ("Leitura do produto", "LLM gratuito"), ("Roteiro", "regras do modo|e do idioma"),
          ("Narração", "opcional · ElevenLabs"), ("Cenas de IA", "1 clipe por cena|teto por vídeo"), ("Portões de QC", "defeito fatal → refaz 1×"),
          ("Montagem", "FFmpeg 1080×1920|legendas ASS"), ("Entrega", "franquia −1 só|se deu certo")]
for i, (a, b) in enumerate(passos):
    x = 20 + (i % 4) * 280; y = 60 + (i // 4) * 120
    c += caixa(x, y, 230, 80, a, b, forte=(i in (4, 6)))
    if i % 4 != 3:
        c += seta(x + 230, y + 40, x + 280, y + 40)
c += seta(825, 140, 135, 180)
c += f'<text x="20" y="300" {F} font-size="11.5" fill="#676D78">Cada chamada paga passa por reserva e autorização no razão antes de sair. Sem narração: nenhuma chamada de voz nem reconhecimento de fala.</text>'
(OUT / "fluxo_criacao.svg").write_text(svg(1150, 320, c, "Fluxo de criação de um anúncio"), encoding="utf-8")

# 3. portão financeiro
c = ""
c += caixa(20, 60, 220, 80, "Pedido do cliente", "plano ativo · franquia")
c += caixa(290, 60, 220, 80, "Reserva atômica", "vídeo + orçamento|numa transação", True)
c += caixa(560, 60, 220, 80, "Autorização", "antes de cada chamada|cabe no teto?")
c += caixa(830, 60, 280, 80, "Gasto registrado", "custo real ou de tabela|pendência até responder")
c += seta(240, 100, 290, 100); c += seta(510, 100, 560, 100); c += seta(780, 100, 830, 100)
c += caixa(560, 180, 220, 70, "Recusa", "nada é enviado")
c += seta(670, 140, 670, 180, "não cabe")
c += caixa(830, 180, 280, 70, "Liquidação", "entregue: −1 vídeo · falhou: devolve")
c += seta(970, 140, 970, 180)
(OUT / "portao_financeiro.svg").write_text(svg(1130, 270, c, "Controle financeiro por pedido"), encoding="utf-8")
print("ok")
