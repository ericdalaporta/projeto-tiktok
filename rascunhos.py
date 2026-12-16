"""Rascunhos da criação (Missão 8): o cliente guarda uma criação incompleta e continua depois, em "Meus vídeos".

Um rascunho NÃO é um pedido de produção: guardar, abrir, editar ou apagar não usa a franquia, não reserva gasto, não
chama nenhum provedor, não cria tarefa e não cria cobrança. Gerar continua exigindo a confirmação explícita da criação.

Isolamento: cada rascunho é do cliente do cookie (outro cliente recebe 404). As fotos citadas no rascunho precisam ser
do próprio cliente: enviadas por ele (tabela `envios`) ou já usadas num vídeo dele. A autorização de imagem da Moda
nunca é guardada: vale para um vídeo e é confirmada de novo na hora de gerar."""
from __future__ import annotations

import json
import time
import uuid

from fastapi import APIRouter, Request

import criador
import direcao
import financeiro
import library
import limites
import moda
from common import json_body

router = APIRouter()
API = "/api/c/rascunhos"
MAX_POR_CLIENTE = 50
FOTOS = ("foto", "embalagem", "referencia", "pessoa")
TEXTOS = {"nome": 80, "preco": 40, "caracteristicas": 2000, "info": 600, "voz": 40, "texto_tela": 90,
          # de onde veio o produto (Missão 10): link importado ou "demonstracao", o site e a foto de exemplo (só texto
          # para mostrar o aviso; nunca vira link nem pedido)
          "origem": 300, "origem_nome": 80, "foto_demo": 120}
LOGICOS = ("narracao", "legendas")
TITULO_MAX = 80               # o nome do RASCUNHO (Renomear); não muda o nome do produto usado no vídeo


def registrar_envio(cid: str, url: str) -> None:
    """Quem enviou cada arquivo (só a primeira vez conta: um arquivo nunca muda de dono)."""
    with financeiro.transacao() as con:
        con.execute("INSERT OR IGNORE INTO envios (url, cliente, criado) VALUES (?, ?, ?)", (url, cid, int(time.time())))


def arquivo_do_cliente(cid: str, url: str) -> bool:
    """A imagem existe e é deste cliente: enviada por ele, ou (envio antigo, sem dono registrado) usada num vídeo dele."""
    path = criador._meu_arquivo(url)
    if not path or not library.content_type_of(path).startswith("image/"):
        return False
    dono = financeiro._ler("SELECT cliente FROM envios WHERE url = ?", (url,))
    if dono:
        return dono[0]["cliente"] == cid
    for v in criador._meus():
        if v.get("cliente") == cid and url in (v.get("print"), v.get("embalagem_img"), v.get("referencia_img"),
                                               (v.get("opcoes") or {}).get("pessoa")):
            return True
    return False


def limpar(cid: str, bruto: object) -> dict:
    """Só os campos conhecidos da criação, com tipo e tamanho conferidos; valor estranho vira o padrão (nunca erro
    silencioso de produção: um rascunho só guarda escolhas)."""
    if not isinstance(bruto, dict):
        raise financeiro.Recusa(400, "Rascunho inválido.")
    d: dict = {}
    modo = str(bruto.get("mode") or "")
    d["mode"] = modo if modo in direcao.FORMATOS else ""
    for k in FOTOS:
        url = str(bruto.get(k) or "")
        if url and not arquivo_do_cliente(cid, url):
            raise financeiro.Recusa(400, "Uma das fotos do rascunho não foi encontrada. Envie de novo.")
        d[k] = url
    for k, n in TEXTOS.items():
        d[k] = str(bruto.get(k) or "")[:n]
    for k in LOGICOS:
        d[k] = bruto.get(k) is not False
    idioma = str(bruto.get("idioma") or "pt-BR")
    d["idioma"] = idioma if idioma in direcao.IDIOMAS else "pt-BR"
    estilo = str(bruto.get("estilo_legenda") or "padrao")
    d["estilo_legenda"] = estilo if estilo in criador.LEGENDAS else "padrao"
    em = str(bruto.get("estilo_moda") or moda.PADRAO)
    d["estilo_moda"] = em if em in moda.ESTILOS else moda.PADRAO
    pm = str(bruto.get("pessoa_moda") or "")
    d["pessoa_moda"] = pm if pm in moda.PESSOAS else ""        # sem escolha continua sem escolha (nada de padrão)
    d["autorizacao_pessoa"] = False                         # confirmada de novo ao gerar
    return d


def _etapa(bruto: object) -> int:
    try:
        n = int(bruto)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0
    return n if 0 <= n <= 2 else 0


def _titulo(bruto: object) -> str:
    return " ".join(str(bruto or "").split())[:TITULO_MAX]


def _item(r: dict, completo: bool = False) -> dict:
    d = json.loads(r["dados"])
    out = {"id": r["id"], "etapa": r["etapa"], "modo": d.get("mode") or "", "foto": d.get("foto") or "",
           "nome": d.get("nome") or "", "titulo": d.get("titulo") or "", "criado": r["criado"],
           "atualizado": r["atualizado"]}
    if completo:
        out["dados"] = d
    return out


def _meu(cid: str, rid: str) -> dict:
    linhas = financeiro._ler("SELECT * FROM rascunhos WHERE id = ? AND cliente = ?", (rid, cid))
    if not linhas:
        raise financeiro.Recusa(404, "Rascunho não encontrado.")
    return linhas[0]


def _cid(request: Request) -> str:
    import comercial          # import tardio: comercial importa módulos que importam este
    return comercial._exigir(request)["id"]


@router.get(API)
async def listar(request: Request):
    cid = _cid(request)
    linhas = financeiro._ler("SELECT * FROM rascunhos WHERE cliente = ? ORDER BY atualizado DESC", (cid,))
    return {"rascunhos": [_item(r) for r in linhas]}


@router.get(API + "/{rid}")
async def abrir(request: Request, rid: str):
    return _item(_meu(_cid(request), rid), completo=True)


@router.post(API)
async def criar(request: Request):
    cid = _cid(request)
    limites.conferir("rascunho", request, cid)
    body = await json_body(request)
    dados = limpar(cid, body.get("dados"))
    agora = int(time.time())
    rid = uuid.uuid4().hex
    with financeiro.transacao() as con:
        n = con.execute("SELECT COUNT(*) FROM rascunhos WHERE cliente = ?", (cid,)).fetchone()[0]
        if n >= MAX_POR_CLIENTE:
            raise financeiro.Recusa(409, f"Você já tem {MAX_POR_CLIENTE} rascunhos. Apague algum para guardar outro.")
        con.execute("INSERT INTO rascunhos (id, cliente, dados, etapa, criado, atualizado) VALUES (?, ?, ?, ?, ?, ?)",
                    (rid, cid, json.dumps(dados, ensure_ascii=False), _etapa(body.get("etapa")), agora, agora))
    return _item(_meu(cid, rid), completo=True)


@router.put(API + "/{rid}")
async def atualizar(request: Request, rid: str):
    cid = _cid(request)
    limites.conferir("rascunho", request, cid)
    antigo = json.loads(_meu(cid, rid)["dados"])
    body = await json_body(request)
    dados = limpar(cid, body.get("dados"))
    if antigo.get("titulo"):                  # o salvamento automático não apaga o nome dado em Renomear
        dados["titulo"] = antigo["titulo"]
    with financeiro.transacao() as con:
        con.execute("UPDATE rascunhos SET dados = ?, etapa = ?, atualizado = ? WHERE id = ? AND cliente = ?",
                    (json.dumps(dados, ensure_ascii=False), _etapa(body.get("etapa")), int(time.time()), rid, cid))
    return _item(_meu(cid, rid), completo=True)


@router.patch(API + "/{rid}")
async def renomear(request: Request, rid: str):
    """Renomear o rascunho (só o nome que aparece em "Meus vídeos"). Não abre a criação, não gasta, não usa a franquia."""
    cid = _cid(request)
    limites.conferir("rascunho", request, cid)
    dados = json.loads(_meu(cid, rid)["dados"])
    body = await json_body(request)
    titulo = _titulo(body.get("titulo"))
    if not titulo:
        raise financeiro.Recusa(400, "Dê um nome ao rascunho.")
    dados["titulo"] = titulo
    with financeiro.transacao() as con:
        con.execute("UPDATE rascunhos SET dados = ?, atualizado = ? WHERE id = ? AND cliente = ?",
                    (json.dumps(dados, ensure_ascii=False), int(time.time()), rid, cid))
    return _item(_meu(cid, rid))


@router.post(API + "/{rid}/duplicar")
async def duplicar(request: Request, rid: str):
    """Uma cópia independente do rascunho (novo id: editar a cópia nunca mexe no original). Sem produção e sem franquia."""
    cid = _cid(request)
    limites.conferir("rascunho", request, cid)
    r = _meu(cid, rid)
    dados = json.loads(r["dados"])
    base = dados.get("titulo") or dados.get("nome") or "Rascunho"
    sufixo = " (cópia)"
    dados["titulo"] = _titulo(base[: TITULO_MAX - len(sufixo)] + sufixo)
    agora = int(time.time())
    novo = uuid.uuid4().hex
    with financeiro.transacao() as con:
        n = con.execute("SELECT COUNT(*) FROM rascunhos WHERE cliente = ?", (cid,)).fetchone()[0]
        if n >= MAX_POR_CLIENTE:
            raise financeiro.Recusa(409, f"Você já tem {MAX_POR_CLIENTE} rascunhos. Apague algum para guardar outro.")
        con.execute("INSERT INTO rascunhos (id, cliente, dados, etapa, criado, atualizado) VALUES (?, ?, ?, ?, ?, ?)",
                    (novo, cid, json.dumps(dados, ensure_ascii=False), r["etapa"], agora, agora))
    return _item(_meu(cid, novo))


@router.delete(API + "/{rid}")
async def apagar(request: Request, rid: str):
    cid = _cid(request)
    _meu(cid, rid)
    with financeiro.transacao() as con:
        con.execute("DELETE FROM rascunhos WHERE id = ? AND cliente = ?", (rid, cid))
    return {"ok": True}
