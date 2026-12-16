"""Produtos em alta (Missão 10, fase E; antes "Radar", Missão 7): uma camada de descoberta independente de fonte.

Fontes avaliadas com prova em docs/FONTES_PRODUTOS.md (TikTok Shop Affiliate API, Shopee Afiliados, Mercado Livre,
Amazon Creators API, Awin, Lomadee, FastMoss/Kalodata, raspagem). Nenhuma fonte gratuita com direito de mostrar os
dados a clientes pode ser ligada sem conta, credencial, aprovação ou contrato: **nada foi ativado**.

Só a DEMONSTRAÇÃO funciona, e só para a conta de demonstração:
- produtos genéricos (sem marca), com ilustração desenhada aqui pelo código (direitos próprios, nenhuma foto de
  terceiros), nome, categoria, preço marcado como exemplo, fonte "Demonstração" e "dados de exemplo";
- nenhuma métrica inventada (comissão, nota, vendas, tendência): sem fonte licenciada, seriam números falsos;
- "Criar vídeo" copia a ilustração para os envios do cliente (`POST /api/c/radar/{id}/foto`), como uma foto enviada
  por ele, que pode ser trocada ou removida. O assistente avisa que é foto de demonstração.

O caminho real é o do cliente: importar por link (importar.py) ou enviar a foto.
Cada fonte implementa `buscar(...)` e `detalhe(id)` com o mesmo formato; trocar de fonte não muda a tela.
"""
from __future__ import annotations

import struct
import unicodedata
import zlib
from functools import lru_cache

from fastapi import APIRouter, Request
from fastapi.responses import Response

import limites

router = APIRouter()
CATEGORIAS = {"casa": "Casa e cozinha", "beleza": "Beleza", "moda": "Moda", "eletronicos": "Eletrônicos",
              "fitness": "Esporte e fitness", "pet": "Pet"}
ORDENS = {"nome": "Nome (A–Z)", "preco": "Menor preço", "preco_desc": "Maior preço"}
FONTES = [
    {"id": "tiktok_shop_affiliate", "nome": "TikTok Shop — Affiliate API (Partner Center)", "disponivel": False,
     "motivo": "exige app aprovado no Partner Center, afiliado conectado e, para vários afiliados, CNPJ com histórico"},
    {"id": "shopee_afiliados", "nome": "Shopee Afiliados — Open API", "disponivel": False,
     "motivo": "exige conta de afiliado aprovada e leitura dos termos sobre uso das imagens fora da divulgação"},
    {"id": "awin", "nome": "Awin — feeds de produtos", "disponivel": False,
     "motivo": "exige cadastro como publisher e aprovação de cada loja"},
    {"id": "mercado_livre", "nome": "Mercado Livre — API de busca", "disponivel": False,
     "motivo": "busca restrita a apps certificados"},
    {"id": "demonstracao", "nome": "Demonstração (dados de exemplo)", "disponivel": True, "motivo": ""},
]
FONTE_NOME = "Demonstração"
ATUALIZADO = "dados de exemplo"
AVISO = ("Demonstração: produtos de exemplo, com ilustração e preço de exemplo. Nenhuma fonte de produtos em alta está "
         "contratada; nada aqui é número real de vendas.")

# produtos de EXEMPLO: nomes genéricos, sem marca; (id, nome, categoria, preço de exemplo, descrição, desenho, cor)
_DEMO = [
    ("garrafa-termica", "Garrafa térmica de aço 500 ml", "casa", "49,90",
     "Garrafa de aço com tampa de rosca, para levar bebida no dia a dia.", "garrafa", (47, 111, 128)),
    ("mini-processador", "Mini processador de alimentos recarregável", "casa", "79,90",
     "Processador pequeno de bancada, com copo transparente e lâminas.", "caixa", (196, 98, 64)),
    ("organizador-gaveta", "Organizador de gaveta em acrílico (kit 6)", "casa", "34,90",
     "Kit de divisórias transparentes para organizar gavetas.", "caixa", (120, 132, 150)),
    ("escova-secadora", "Escova secadora de cabelo 3 em 1", "beleza", "119,90",
     "Escova com cabo e cerdas, para secar e modelar.", "escova", (176, 84, 120)),
    ("serum-vitamina-c", "Sérum facial com vitamina C 30 ml", "beleza", "59,90",
     "Frasco conta-gotas de vidro âmbar com sérum facial.", "frasco", (200, 140, 52)),
    ("vestido-midi", "Vestido midi de viscose estampado", "moda", "89,90",
     "Vestido midi de alça, em viscose estampada.", "roupa", (92, 120, 196)),
    ("camisa-linho", "Camisa masculina de linho", "moda", "99,90",
     "Camisa de manga longa em linho, cor clara.", "camisa", (164, 150, 120)),
    ("fone-bluetooth", "Fone sem fio com estojo de carga", "eletronicos", "89,90",
     "Par de fones sem fio com estojo que carrega.", "estojo", (60, 64, 72)),
    ("luz-led-selfie", "Anel de luz LED para celular", "eletronicos", "39,90",
     "Anel de luz com suporte para celular.", "anel", (230, 190, 70)),
    ("elastico-treino", "Kit de elásticos de treino (5 níveis)", "fitness", "44,90",
     "Cinco faixas elásticas de cores diferentes para treino.", "anel", (210, 80, 70)),
    ("garrafa-motivacional", "Garrafa de 2 L com marcação de horário", "fitness", "39,90",
     "Garrafa grande com marcações ao longo do corpo.", "garrafa", (64, 160, 120)),
    ("comedouro-lento", "Comedouro lento para cães", "pet", "29,90",
     "Tigela com relevo interno para o cão comer mais devagar.", "tigela", (110, 90, 170)),
]


def _norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def _item(t) -> dict:
    pid, nome, cat, preco, desc, _, _ = t
    return {"id": pid, "nome": nome, "categoria": cat, "categoria_nome": CATEGORIAS[cat], "preco": f"R$ {preco}",
            "preco_num": float(preco.replace(",", ".")), "preco_exemplo": True, "descricao": desc,
            "imagem": f"/api/c/radar/{pid}/imagem.png", "imagem_ilustracao": True, "fonte": FONTE_NOME,
            "atualizado": ATUALIZADO, "demonstracao": True,
            "modo_sugerido": "moda" if cat == "moda" else "pov_review"}


class Demonstracao:
    """A fonte de demonstração: filtra e ordena os produtos de exemplo (nenhuma métrica)."""

    def buscar(self, q: str = "", categoria: str = "", ordem: str = "nome") -> list[dict]:
        itens = [_item(t) for t in _DEMO]
        if q:
            termos = _norm(q).split()
            itens = [x for x in itens if all(t in _norm(x["nome"] + " " + x["categoria_nome"]) for t in termos)]
        if categoria in CATEGORIAS:
            itens = [x for x in itens if x["categoria"] == categoria]
        chave = {"preco": lambda x: (x["preco_num"], _norm(x["nome"])),
                 "preco_desc": lambda x: (-x["preco_num"], _norm(x["nome"]))}.get(ordem, lambda x: _norm(x["nome"]))
        return sorted(itens, key=chave)

    def detalhe(self, pid: str) -> dict | None:
        t = next((t for t in _DEMO if t[0] == pid), None)
        if not t:
            return None
        return {**_item(t), "ideias": ["Mostre o produto de perto, com o detalhe que mais chama atenção",
                                       "Use a foto real do seu produto no lugar da ilustração",
                                       "Confira preço e disponibilidade na sua loja antes de publicar"]}


FONTE = Demonstracao()


# ── ilustração de exemplo (PNG feito aqui, só biblioteca padrão) ─────────────────────────────────
class _Tela:
    """Desenho simples por faixas horizontais: retângulo arredondado, elipse e trapézio, sobre um degradê."""

    def __init__(self, w: int, h: int, topo: tuple, base: tuple):
        self.w, self.h = w, h
        self.px = bytearray()
        for y in range(h):
            k = y / max(1, h - 1)
            cor = bytes(int(a + (b - a) * k) for a, b in zip(topo, base))
            self.px += cor * w

    def _faixa(self, y: int, x0: float, x1: float, cor: tuple) -> None:
        if not 0 <= y < self.h:
            return
        a, b = max(0, int(round(x0))), min(self.w, int(round(x1)))
        if b > a:
            i = (y * self.w + a) * 3
            self.px[i:i + (b - a) * 3] = bytes(cor) * (b - a)

    def retangulo(self, x0, y0, x1, y1, r, cor) -> None:
        for y in range(int(y0), int(y1)):
            dy = max(y0 + r - y, y - (y1 - r), 0)
            dx = r - (max(0.0, r * r - dy * dy) ** 0.5) if dy else 0
            self._faixa(y, x0 + dx, x1 - dx, cor)

    def elipse(self, cx, cy, rx, ry, cor) -> None:
        for y in range(int(cy - ry), int(cy + ry) + 1):
            k = 1 - ((y - cy) / ry) ** 2
            if k > 0:
                d = rx * k ** 0.5
                self._faixa(y, cx - d, cx + d, cor)

    def trapezio(self, y0, y1, topo: tuple, base: tuple, cor) -> None:
        for y in range(int(y0), int(y1)):
            k = (y - y0) / max(1, y1 - y0)
            self._faixa(y, topo[0] + (base[0] - topo[0]) * k, topo[1] + (base[1] - topo[1]) * k, cor)

    def png(self) -> bytes:
        linhas = b"".join(b"\x00" + bytes(self.px[y * self.w * 3:(y + 1) * self.w * 3]) for y in range(self.h))

        def bloco(tag: bytes, dados: bytes) -> bytes:
            return struct.pack(">I", len(dados)) + tag + dados + struct.pack(">I", zlib.crc32(tag + dados) & 0xFFFFFFFF)
        return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
                + bloco(b"IDAT", zlib.compress(linhas, 9)) + bloco(b"IEND", b""))


def _mistura(cor: tuple, alvo: tuple, k: float) -> tuple:
    return tuple(int(a + (b - a) * k) for a, b in zip(cor, alvo))


@lru_cache(maxsize=32)
def ilustracao(pid: str) -> bytes | None:
    """A ilustração de exemplo do produto (720×960, PNG). Determinística: o mesmo id dá sempre os mesmos bytes."""
    t = next((t for t in _DEMO if t[0] == pid), None)
    if not t:
        return None
    desenho, cor = t[5], t[6]
    branco, preto = (255, 255, 255), (20, 20, 24)
    w, h = 720, 960
    tela = _Tela(w, h, _mistura(cor, branco, 0.86), _mistura(cor, branco, 0.70))
    claro, escuro, sombra = _mistura(cor, branco, 0.35), _mistura(cor, preto, 0.35), _mistura(cor, preto, 0.55)
    tela.elipse(w / 2, 800, 210, 28, _mistura(cor, branco, 0.55))
    if desenho == "garrafa":
        tela.retangulo(270, 220, 450, 300, 20, escuro)
        tela.retangulo(240, 290, 480, 800, 70, cor)
        tela.retangulo(240, 500, 480, 580, 0, claro)
        tela.retangulo(268, 330, 288, 760, 10, _mistura(cor, branco, 0.25))
    elif desenho == "frasco":
        tela.elipse(360, 250, 46, 56, escuro)
        tela.retangulo(330, 290, 390, 380, 8, sombra)
        tela.retangulo(250, 370, 470, 800, 46, cor)
        tela.retangulo(250, 520, 470, 640, 0, claro)
    elif desenho == "roupa":
        tela.retangulo(280, 200, 310, 300, 10, escuro)
        tela.retangulo(410, 200, 440, 300, 10, escuro)
        tela.trapezio(290, 470, (255, 465), (275, 445), cor)
        tela.trapezio(470, 800, (275, 445), (170, 550), cor)
        tela.retangulo(275, 455, 445, 485, 6, claro)
    elif desenho == "camisa":
        tela.trapezio(260, 520, (250, 290), (150, 220), cor)          # mangas
        tela.trapezio(260, 520, (430, 470), (500, 570), cor)
        tela.retangulo(230, 250, 490, 720, 18, cor)
        tela.trapezio(240, 300, (310, 410), (335, 385), claro)        # gola
        tela.retangulo(354, 300, 366, 710, 0, escuro)                 # botões
    elif desenho == "escova":
        tela.retangulo(330, 470, 390, 800, 30, escuro)                # cabo
        tela.retangulo(270, 190, 450, 500, 90, cor)
        tela.retangulo(300, 230, 420, 460, 60, claro)
    elif desenho == "estojo":
        tela.retangulo(200, 430, 520, 790, 120, cor)
        tela.retangulo(200, 560, 520, 572, 0, escuro)
        tela.elipse(300, 360, 46, 70, claro)
        tela.elipse(420, 360, 46, 70, claro)
    elif desenho == "anel":
        tela.elipse(360, 470, 230, 230, cor)
        tela.elipse(360, 470, 170, 170, _mistura(cor, branco, 0.80))
        tela.retangulo(345, 700, 375, 800, 8, escuro)
    elif desenho == "tigela":
        tela.trapezio(520, 790, (150, 570), (230, 490), cor)
        tela.elipse(360, 520, 210, 40, escuro)
        tela.elipse(360, 524, 170, 26, _mistura(cor, preto, 0.15))
    else:                                                 # caixa
        tela.retangulo(190, 360, 530, 800, 26, cor)
        tela.trapezio(300, 360, (230, 490), (190, 530), claro)
        tela.retangulo(190, 520, 530, 534, 0, escuro)
    return tela.png()


def _so_demo(request: Request) -> dict | None:
    import comercial                                   # evita import circular
    c = comercial._cliente(request)
    if c and c.get("simulado"):
        return None
    return {"disponivel": False, "demonstracao": False, "fontes": FONTES,
            "motivo": "A lista de produtos em alta depende de uma fonte de dados licenciada, que ainda não está "
                      "contratada. Enquanto isso, importe o produto pelo link da página ou envie a foto."}


@router.get("/api/c/radar")
async def radar(request: Request, q: str = "", categoria: str = "", ordem: str = "nome"):
    bloqueio = _so_demo(request)
    if bloqueio:
        return bloqueio
    return {"disponivel": True, "demonstracao": True, "aviso": AVISO, "fontes": FONTES, "categorias": CATEGORIAS,
            "ordens": ORDENS, "produtos": FONTE.buscar(q[:80], categoria, ordem)}


@router.get("/api/c/radar/{pid}/imagem.png")
async def imagem(request: Request, pid: str):
    from common import error
    if _so_demo(request):
        return error(404, "Imagem não encontrada.")
    png = ilustracao(pid)
    if png is None:
        return error(404, "Imagem não encontrada.")
    return Response(png, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.post("/api/c/radar/{pid}/foto")
async def foto(request: Request, pid: str):
    """Leva a ilustração de exemplo para a criação como uma foto do cliente (mesma conferência de um envio; ela pode
    ser trocada ou removida). Nada é gerado nem cobrado."""
    import comercial
    import importar
    from common import error
    cid = comercial._exigir(request)["id"]
    if _so_demo(request):
        return error(403, "Os produtos de exemplo só existem na conta de demonstração.")
    png = ilustracao(pid)
    if png is None:
        return error(404, "Produto não encontrado.")
    limites.conferir("envio", request, cid)
    return {"url": await importar.guardar_imagem(png, cid), "demonstracao": True}


@router.get("/api/c/radar/{pid}")
async def produto(request: Request, pid: str):
    bloqueio = _so_demo(request)
    if bloqueio:
        return bloqueio
    d = FONTE.detalhe(pid)
    if not d:
        from common import error
        return error(404, "Produto não encontrado.")
    return {"disponivel": True, "demonstracao": True, "aviso": AVISO, "produto": d}
