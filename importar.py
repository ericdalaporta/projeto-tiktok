"""Importar um produto por link (Missão 10, fase E). O cliente cola o link da página do produto (ou de uma imagem) e a
Cenara busca **essa página**, uma vez, com `buscador` (https, só endereço público, IP fixado, robots.txt, limites).

- Lê OpenGraph (`og:title`, `og:image`, `product:price:amount`...), JSON-LD `Product` e `<title>` com `html.parser`.
- Os metadados são DADO NÃO CONFIÁVEL: entidades decodificadas, tags, URLs e caracteres de controle retirados,
  frases que tentam dar ordens à IA retiradas (`direcao.sem_instrucoes`), tamanhos limitados. Eles só **preenchem
  campos editáveis** da criação; no roteiro entram como o texto que o cliente digitaria, entre os marcadores de dado.
- A imagem passa pela mesma conferência de um envio (tipo pelo conteúdo, decodificação, dimensões) e fica registrada
  como do cliente. Se falhar, a importação continua sem foto, com aviso.
- TikTok é recusado com educação (não há leitura de produto por link para apps como a Cenara); nada de navegador
  automatizado, API privada ou raspagem.
- Não usa a franquia, não reserva gasto e não chama provedor de IA.
"""
from __future__ import annotations

import asyncio
import html
import json
import re
import shutil
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlsplit

from fastapi import APIRouter, Body, Request

import buscador
import criador
import direcao
import financeiro
import hospedagem
import library
import limites
import rascunhos
from providers import ProviderError

router = APIRouter()
API = "/api/c/importar"
MAX_HTML = 1_500_000
MAX_IMAGEM = 10 * 2**20
TIPOS_HTML = ("text/html", "application/xhtml+xml")
TIPOS_IMAGEM = ("image/png", "image/jpeg", "image/webp")
MAX_JSONLD = 20                       # blocos JSON-LD lidos por página
MAX_JSONLD_BYTES = 300_000            # por bloco
TRANSPORTE = None                     # os testes trocam a rede por um transporte falso (nada sai do computador)
LIMITES_TEXTO = {"nome": 80, "preco": 40, "descricao": 600, "categoria": 60, "marca": 60, "site": 60}

_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_TAG = re.compile(r"<[^>]{0,2000}>")
_CONTROLE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f​-‏‪-‮⁠-⁩﻿]")
_NUMERO = re.compile(r"\d[\d.,\s\xa0]*")


def _numero(texto: str) -> Optional[float]:
    """O primeiro número do texto, com vírgula ou ponto decimal: "1.299,90", "1,299.90", "1299.9", "49,90"."""
    m = _NUMERO.search(texto)
    if not m:
        return None
    txt = re.sub(r"[\s\xa0]", "", m.group(0)).rstrip(".,")
    seps = [i for i, c in enumerate(txt) if c in ".,"]
    if seps:
        ultimo = seps[-1]
        depois = len(txt) - ultimo - 1
        mesma = len({txt[i] for i in seps}) == 1
        if mesma and (depois == 3 or len(seps) > 1):          # só milhar: "1.299", "1,299,000"
            txt = re.sub(r"[.,]", "", txt)
        else:                                                  # o último separador é o decimal
            txt = re.sub(r"[.,]", "", txt[:ultimo]) + "." + txt[ultimo + 1:]
    try:
        return float(txt)
    except ValueError:
        return None


def limpar_texto(valor: object, limite: int) -> str:
    """Texto de um site qualquer, pronto para virar campo editável: sem HTML, URL, controle nem ordem para a IA."""
    if isinstance(valor, (list, tuple)):
        valor = " ".join(str(x) for x in valor[:5] if isinstance(x, (str, int, float)))
    if not isinstance(valor, (str, int, float)):
        return ""
    t = html.unescape(str(valor)[:20_000])
    t = _TAG.sub(" ", t)
    t = _URL.sub(" ", t)
    t = _CONTROLE.sub("", t)                  # invisíveis e de direção (bidi) somem sem deixar espaço
    t = " ".join(t.split())
    t = " ".join(direcao.sem_instrucoes(t)[0].split())
    if len(t) > limite:
        t = t[:limite].rsplit(" ", 1)[0].rstrip(" ,;:-") if " " in t[:limite] else t[:limite]
    return t.strip()


def formatar_preco(valor: object, moeda: object = "") -> str:
    """"R$ 49,90" a partir de "49.90", "49,90", 49.9 ou "1.299,90"; outra moeda fica com o código dela."""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        numero = float(valor)
    else:
        numero = _numero(str(valor or ""))
        if numero is None:
            return ""
    if not 0 < numero < 10_000_000:
        return ""
    codigo = re.sub(r"[^A-Z]", "", str(moeda or "").upper())[:3]
    inteiro, centavos = f"{numero:,.2f}".split(".")
    br = inteiro.replace(",", ".") + "," + centavos
    return f"R$ {br}" if codigo in ("", "BRL") else f"{codigo} {br}"


class _Leitor(HTMLParser):
    """Só o que interessa: <meta>, <title> e <script type="application/ld+json">. O resto é ignorado."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.titulo = ""
        self.jsonld: list[str] = []
        self._titulo = False
        self._script: Optional[list[str]] = None

    def handle_starttag(self, tag, attrs):
        a = {str(k).lower(): str(v or "") for k, v in attrs}
        if tag == "meta":
            chave = (a.get("property") or a.get("name") or a.get("itemprop") or "").strip().lower()
            if chave and "content" in a and chave not in self.meta and len(self.meta) < 300:
                self.meta[chave] = a["content"][:5000]
        elif tag == "title" and not self.titulo:
            self._titulo = True
        elif tag == "script" and a.get("type", "").strip().lower() == "application/ld+json" and len(self.jsonld) < MAX_JSONLD:
            self._script = []

    def handle_endtag(self, tag):
        if tag == "title":
            self._titulo = False
        elif tag == "script" and self._script is not None:
            self.jsonld.append("".join(self._script)[:MAX_JSONLD_BYTES])
            self._script = None

    def handle_data(self, data):
        if self._titulo and len(self.titulo) < 1000:
            self.titulo += data
        if self._script is not None and sum(map(len, self._script)) < MAX_JSONLD_BYTES:
            self._script.append(data)


def _produtos_jsonld(no: object, profundidade: int = 0):
    """Os objetos schema.org Product (ou ProductGroup) em qualquer lugar do JSON-LD (lista, @graph, aninhado)."""
    if profundidade > 6:
        return
    if isinstance(no, list):
        for x in no[:50]:
            yield from _produtos_jsonld(x, profundidade + 1)
    elif isinstance(no, dict):
        tipo = no.get("@type")
        tipos = tipo if isinstance(tipo, list) else [tipo]
        if any(str(t).rsplit("/", 1)[-1] in ("Product", "ProductGroup") for t in tipos):
            yield no
        for k in ("@graph", "mainEntity", "itemListElement", "item"):
            if k in no:
                yield from _produtos_jsonld(no[k], profundidade + 1)


def _primeiro_texto(v: object) -> str:
    if isinstance(v, dict):
        return _primeiro_texto(v.get("name") or v.get("url") or v.get("contentUrl") or "")
    if isinstance(v, list):
        return next((t for t in (_primeiro_texto(x) for x in v[:5]) if t), "")
    return str(v) if isinstance(v, (str, int, float)) else ""


def _imagens(v: object) -> list[str]:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [x for x in (v.get("url"), v.get("contentUrl")) if isinstance(x, str)]
    if isinstance(v, list):
        return [u for x in v[:5] for u in _imagens(x)]
    return []


_INICIO_TAG = re.compile(r"<(meta|title|script)\b", re.I)


def _trechos(texto: str) -> str:
    """Recorta, em uma passada linear, só <meta ...>, <title>…</title> e <script ld+json>…</script>, cada pedaço com
    tamanho limitado. O html.parser é muito lento (pior que quadrático) com marcação malformada feita de propósito
    (ex.: "<a" repetido): ele só recebe esses pedaços, nunca a página inteira (revisão da Missão 10)."""
    partes: list[str] = []
    metas = scripts = 0
    titulo = False
    for m in _INICIO_TAG.finditer(texto):
        ini, tag = m.start(), m.group(1).lower()
        fim_tag = texto.find(">", m.end(), m.end() + 4000)
        if fim_tag < 0:
            continue
        if tag == "meta" and metas < 400:
            metas += 1
            partes.append(texto[ini:fim_tag + 1])
        elif tag == "title" and not titulo:
            fim = _achar(texto, "</title", fim_tag, 2000)
            if fim > 0:
                titulo = True
                partes.append(texto[ini:fim] + "</title>")
        elif tag == "script" and scripts < MAX_JSONLD and "ld+json" in texto[ini:fim_tag].lower():
            fim = _achar(texto, "</script", fim_tag, MAX_JSONLD_BYTES)
            if fim > 0:
                scripts += 1
                partes.append(texto[ini:fim] + "</script>")
    return "\n".join(partes)


def _achar(texto: str, alvo: str, de: int, ate: int) -> int:
    """Posição de `alvo` (sem diferenciar maiúsculas) entre `de` e `de + ate`, ou -1. Só olha a janela limitada."""
    janela = texto[de:de + ate + len(alvo)]
    i = janela.lower().find(alvo)
    return de + i if i >= 0 else -1


def ler_pagina(corpo: bytes, charset: str, url_final: str) -> dict:
    """Os dados de produto de uma página (todos limpos) e os links candidatos à foto, na ordem de preferência."""
    try:
        texto = corpo.decode(charset or "utf-8", "replace")
    except LookupError:                                   # charset desconhecido: utf-8, trocando o que não decodificar
        texto = corpo.decode("utf-8", "replace")
    leitor = _Leitor()
    try:
        leitor.feed(_trechos(texto))                       # só as tags úteis: o parser nunca vê a página inteira
        leitor.close()
    except Exception:                                    # noqa: BLE001 — HTML quebrado: fica o que deu para ler
        pass
    produto: dict = {}
    for bloco in leitor.jsonld:
        try:
            dados = json.loads(bloco)
        except (ValueError, RecursionError):
            continue
        produto = next(_produtos_jsonld(dados), None) or {}
        if produto:
            break
    m = leitor.meta
    oferta = produto.get("offers") or {}
    if isinstance(oferta, list):
        oferta = oferta[0] if oferta and isinstance(oferta[0], dict) else {}
    if not isinstance(oferta, dict):
        oferta = {}
    preco = formatar_preco(oferta.get("price") or oferta.get("lowPrice") or m.get("product:price:amount")
                           or m.get("og:price:amount") or "",
                           oferta.get("priceCurrency") or m.get("product:price:currency") or m.get("og:price:currency"))
    marca = produto.get("brand")
    dados = {
        "nome": limpar_texto(_primeiro_texto(produto.get("name")) or m.get("og:title") or m.get("twitter:title")
                             or leitor.titulo, LIMITES_TEXTO["nome"]),
        "preco": preco,
        "descricao": limpar_texto(_primeiro_texto(produto.get("description")) or m.get("og:description")
                                  or m.get("description") or "", LIMITES_TEXTO["descricao"]),
        "categoria": limpar_texto(_primeiro_texto(produto.get("category")), LIMITES_TEXTO["categoria"]),
        "marca": limpar_texto(_primeiro_texto(marca), LIMITES_TEXTO["marca"]),
        "site": limpar_texto(m.get("og:site_name") or "", LIMITES_TEXTO["site"]),
    }
    candidatas = _imagens(produto.get("image")) + [m[k] for k in ("og:image:secure_url", "og:image", "twitter:image")
                                                   if m.get(k)]
    fotos = []
    for c in candidatas:
        u = urljoin(url_final, html.unescape(c.strip()))
        if u.startswith("https://") and u not in fotos:
            fotos.append(u)
    dados["fotos"] = fotos[:3]
    return dados


async def guardar_imagem(conteudo: bytes, cid: str) -> str:
    """Guarda uma imagem para o cliente com a mesma conferência de um envio: tipo pelo conteúdo, arquivo que abre de
    verdade e dimensões. O arquivo fica registrado como dele (um rascunho só cita fotos do próprio cliente)."""
    tipo = criador.tipo_pelo_conteudo(conteudo[:64])
    if tipo not in TIPOS_IMAGEM:
        raise financeiro.Recusa(415, "A imagem não é PNG, JPG ou WEBP.")
    work = tempfile.mkdtemp(prefix="importar-")
    try:
        path = Path(work, "foto." + library.EXTENSIONS[tipo])
        path.write_bytes(conteudo)
        await criador.conferir_midia(path, tipo)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    hospedagem.contar_envio(hospedagem.sessao.get(), len(conteudo))
    url = library.save_file(conteudo, tipo)
    rascunhos.registrar_envio(cid, url)
    return url


def _buscar(url: str) -> dict:
    """A parte de rede (síncrona, roda numa thread): a página e, se houver, a imagem do produto."""
    sessao = buscador.Sessao(TRANSPORTE)
    r = sessao.buscar(url, lambda t: t in TIPOS_HTML or t in TIPOS_IMAGEM,
                      lambda t: MAX_IMAGEM if t in TIPOS_IMAGEM else MAX_HTML)
    if r.tipo in TIPOS_IMAGEM:                                  # link direto para uma imagem
        return {"url": r.url, "dados": {"nome": "", "preco": "", "descricao": "", "categoria": "", "marca": "",
                                        "site": ""}, "imagem": r.corpo, "so_imagem": True}
    dados = ler_pagina(r.corpo, r.charset, r.url)
    imagem, aviso = b"", ""
    for foto in dados.pop("fotos"):
        try:
            imagem = sessao.buscar(foto, lambda t: t in TIPOS_IMAGEM, MAX_IMAGEM).corpo
            break
        except buscador.Recusado as e:
            aviso = e.msg
    return {"url": r.url, "dados": dados, "imagem": imagem, "aviso_foto": aviso, "so_imagem": False}


def origem_publica(url: str) -> dict:
    """De onde veio, para mostrar e guardar no rascunho: o site e o link sem busca nem fragmento (sem rastreadores)."""
    p = urlsplit(url)
    host = (p.hostname or "")[:120]
    return {"url": f"https://{host}{p.path}"[:300], "site": host[4:] if host.startswith("www.") else host}


@router.post(API)
async def importar(request: Request, body: dict = Body(...)):
    import comercial                                     # evita import circular
    cid = comercial._exigir(request)["id"]
    limites.conferir("importar", request, cid)
    url = str((body or {}).get("url") or "").strip()
    try:
        buscador.conferir_url(url)                       # recusa rápida, antes de qualquer rede
        r = await asyncio.to_thread(_buscar, url)
    except buscador.Recusado as e:
        raise financeiro.Recusa(422, e.msg) from None
    dados, avisos, foto = r["dados"], [], ""
    if r["imagem"]:
        try:
            foto = await guardar_imagem(r["imagem"], cid)
        except (financeiro.Recusa, ProviderError):
            avisos.append("A foto da página não pôde ser usada. Envie a foto do produto.")
    elif r.get("aviso_foto"):
        avisos.append(f"A foto não foi importada: {r['aviso_foto']}")
    else:
        avisos.append("A página não tem foto do produto. Envie a foto.")
    if r["so_imagem"]:
        avisos.append("Só a foto foi importada. Preencha o nome e o preço.")
    elif not dados["nome"]:
        avisos.append("Não encontramos o nome do produto nessa página. Preencha à mão.")
    detalhes = "\n".join(x for x in (f"Marca: {dados['marca']}" if dados["marca"] else "",
                                      f"Categoria: {dados['categoria']}" if dados["categoria"] else "",
                                      dados["descricao"]) if x)
    return {"nome": dados["nome"], "preco": dados["preco"], "caracteristicas": detalhes[:2000], "foto": foto,
            "origem": origem_publica(r["url"]), "avisos": avisos, "demonstracao": False}
