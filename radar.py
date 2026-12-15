"""Radar de produtos (Missão 7, fase 5): uma camada de descoberta independente de fornecedor.

Fontes avaliadas (docs/pesquisa/MISSAO_7_FONTES.md):
  - TikTok Shop Affiliate APIs (Partner Center): busca de produtos com colaboração aberta por categoria, comissão e
    palavra-chave. BLOQUEADA: exige cadastro e aprovação no Partner Center; o Brasil não está confirmado.
  - FastMoss REST API: "a partir de US$ 0,01 por chamada". BLOQUEADA: os termos de redistribuição (mostrar os dados a
    clientes do Cenara) não foram encontrados; sem eles, nada de exibir nem de guardar ranking para vários clientes.
  - Raspagem (SearchAPI, Apify etc.): DESCARTADA (proibida na missão).
Só a DEMONSTRAÇÃO funciona: produtos e números fictícios, genéricos (sem marca), sempre rotulados.

Cada fonte implementa `buscar(filtros)` e `detalhe(id)` com o mesmo formato; trocar de fonte não muda a tela.
"""
from __future__ import annotations

import unicodedata

from fastapi import APIRouter, Request

router = APIRouter()
CATEGORIAS = {"casa": "Casa e cozinha", "beleza": "Beleza", "moda": "Moda", "eletronicos": "Eletrônicos",
              "fitness": "Esporte e fitness", "pet": "Pet"}
ORDENS = {"tendencia": "Em alta", "comissao": "Maior comissão", "preco": "Menor preço"}
FONTES = [
    {"id": "tiktok_shop_affiliate", "nome": "TikTok Shop — Affiliate APIs (Partner Center)", "disponivel": False,
     "motivo": "exige cadastro e aprovação no Partner Center; disponibilidade no Brasil não confirmada"},
    {"id": "fastmoss", "nome": "FastMoss REST API", "disponivel": False,
     "motivo": "termos de redistribuição dos dados a clientes não encontrados; sem eles, não se mostra nada"},
    {"id": "demonstracao", "nome": "Demonstração (dados fictícios)", "disponivel": True, "motivo": ""},
]

# produtos FICTÍCIOS: nomes genéricos, sem marca; números inventados para mostrar a tela
_DEMO = [
    ("garrafa-termica", "Garrafa térmica de aço 500 ml", "casa", "49,90", 12, 4.6, 38, "subindo"),
    ("mini-processador", "Mini processador de alimentos recarregável", "casa", "79,90", 15, 4.3, 52, "subindo"),
    ("organizador-gaveta", "Organizador de gaveta em acrílico (kit 6)", "casa", "34,90", 18, 4.5, 21, "estável"),
    ("escova-secadora", "Escova secadora de cabelo 3 em 1", "beleza", "119,90", 10, 4.4, 61, "subindo"),
    ("serum-vitamina-c", "Sérum facial com vitamina C 30 ml", "beleza", "59,90", 20, 4.2, 17, "estável"),
    ("vestido-midi", "Vestido midi de viscose estampado", "moda", "89,90", 16, 4.1, 44, "subindo"),
    ("camisa-linho", "Camisa masculina de linho", "moda", "99,90", 14, 4.5, 12, "nova"),
    ("fone-bluetooth", "Fone sem fio com estojo de carga", "eletronicos", "89,90", 8, 4.0, 73, "caindo"),
    ("luz-led-selfie", "Anel de luz LED para celular", "eletronicos", "39,90", 11, 4.3, 29, "estável"),
    ("elastico-treino", "Kit de elásticos de treino (5 níveis)", "fitness", "44,90", 17, 4.6, 33, "subindo"),
    ("garrafa-motivacional", "Garrafa de 2 L com marcação de horário", "fitness", "39,90", 19, 4.4, 26, "estável"),
    ("comedouro-lento", "Comedouro lento para cães", "pet", "29,90", 22, 4.7, 15, "nova"),
]
AVISO = "Demonstração: produtos e números fictícios, criados para mostrar como o radar funciona."


def _norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def _item(t) -> dict:
    pid, nome, cat, preco, comissao, nota, vendas, tend = t
    return {"id": pid, "nome": nome, "categoria": cat, "categoria_nome": CATEGORIAS[cat], "preco": f"R$ {preco}",
            "preco_num": float(preco.replace(",", ".")), "comissao_pct": comissao, "avaliacao": nota,
            "indice_vendas": vendas, "tendencia": tend, "demonstracao": True}


class Demonstracao:
    """A fonte de demonstração: filtra e ordena os produtos fictícios."""

    def buscar(self, q: str = "", categoria: str = "", ordem: str = "tendencia", comissao_min: int = 0) -> list[dict]:
        itens = [_item(t) for t in _DEMO]
        if q:
            termos = _norm(q).split()
            itens = [x for x in itens if all(t in _norm(x["nome"] + " " + x["categoria_nome"]) for t in termos)]
        if categoria in CATEGORIAS:
            itens = [x for x in itens if x["categoria"] == categoria]
        itens = [x for x in itens if x["comissao_pct"] >= comissao_min]
        peso = {"subindo": 3, "nova": 2, "estável": 1, "caindo": 0}
        chave = {"comissao": lambda x: (-x["comissao_pct"], x["preco_num"]),
                 "preco": lambda x: (x["preco_num"], -x["comissao_pct"])}.get(
            ordem, lambda x: (-peso[x["tendencia"]], -x["indice_vendas"]))
        return sorted(itens, key=chave)

    def detalhe(self, pid: str) -> dict | None:
        t = next((t for t in _DEMO if t[0] == pid), None)
        if not t:
            return None
        x = _item(t)
        modo = "moda" if x["categoria"] == "moda" else "pov_review"
        return {**x, "modo_sugerido": modo,
                "por_que": f"Tendência {x['tendencia']} e comissão de {x['comissao_pct']}% (números fictícios).",
                "ideias": ["Mostre o produto em uso real, de perto", "Gancho com o problema que ele resolve",
                           "Preço e comissão conferidos na loja antes de publicar"]}


FONTE = Demonstracao()


def _so_demo(request: Request) -> dict | None:
    import comercial                                   # evita import circular
    c = comercial._cliente(request)
    if c and c.get("simulado"):
        return None
    return {"disponivel": False, "demonstracao": False, "fontes": FONTES,
            "motivo": "O radar de produtos depende de uma fonte de dados licenciada, que ainda não está contratada. "
                      "Nenhum produto é mostrado até lá."}


@router.get("/api/c/radar")
async def radar(request: Request, q: str = "", categoria: str = "", ordem: str = "tendencia", comissao_min: int = 0):
    bloqueio = _so_demo(request)
    if bloqueio:
        return bloqueio
    return {"disponivel": True, "demonstracao": True, "aviso": AVISO, "fontes": FONTES, "categorias": CATEGORIAS,
            "ordens": ORDENS, "produtos": FONTE.buscar(q[:80], categoria, ordem, max(0, min(int(comissao_min), 100)))}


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
