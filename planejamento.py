"""Planejamento de publicações (Missão 10): o cliente escolhe um vídeo pronto, o dia e a hora, e prepara a descrição e as
hashtags DAQUELA publicação. É um calendário de trabalho, não uma fila de envio.

O que este módulo NÃO faz:
- não publica nem envia nada ao TikTok (nenhuma tarefa de fundo lê esta tabela);
- não exige conta do TikTok conectada;
- não usa a franquia, não reserva gasto e não chama provedor;
- chegar a hora marcada NÃO é publicar: o plano passa a "Pronto para compartilhar" (estado derivado na leitura) e o
  cliente leva o vídeo ao TikTok (compartilhar, baixar, copiar o texto). Quem diz que publicou é o cliente
  ("Publicação informada por você"); "Publicado — confirmado pelo TikTok" fica reservado para a verificação real, que
  não existe enquanto `envio_tiktok.REAL` for False (nenhuma rota deste módulo chega nesse estado).

Cada plano guarda o próprio texto (o mesmo vídeo pode ir a datas diferentes com descrições diferentes). O mesmo vídeo
no mesmo minuto não entra duas vezes; a mesma `chave` devolve o mesmo plano (clique duplo, rede instável).

Vídeo excluído: os planos ativos dele são cancelados com o motivo (nada fica órfão no calendário)."""
from __future__ import annotations

import json
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Request

import financeiro
import limites
import publicacao
from common import json_body

router = APIRouter()
API = "/api/c/planos-publicacao"

ESTADOS = {
    "planejado": "Planejado",
    "pronto": "Pronto para compartilhar",                       # derivado: planejado + a hora chegou
    "aguardando_tiktok": "Aguardando finalização no TikTok",
    "informado": "Publicação informada por você",
    "confirmado": "Publicado — confirmado pelo TikTok",         # reservado: só a verificação real (inexistente hoje)
    "falhou": "Não deu certo",
    "cancelado": "Cancelado",
}
# o que o próprio cliente pode declarar, a partir de cada estado guardado ("pronto" nunca é guardado)
TRANSICOES = {
    "planejado": {"aguardando_tiktok", "informado", "falhou", "cancelado"},
    "aguardando_tiktok": {"informado", "falhou", "cancelado", "planejado"},
    "informado": {"planejado"},                                  # desfazer "marquei por engano"
    "falhou": {"planejado", "cancelado"},
    "cancelado": set(),
    "confirmado": set(),
}
EDITAVEIS = ("planejado", "falhou")                              # texto, data e vídeo só mudam antes de ir ao TikTok
INATIVOS = ("cancelado", "falhou")
TEXTO_MAX = 2200                                                 # descrição + hashtags (limite do TikTok, UTF-16)
HORIZONTE_S = 366 * 24 * 3600
TOLERANCIA_S = 5 * 60                                            # relógio do navegador um pouco atrasado
MAX_ATIVOS = 300
_FUSO = re.compile(r"^(UTC|[A-Za-z][A-Za-z_]+(/[A-Za-z0-9_+\-]+){1,2})$")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS planos_publicacao (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL, video TEXT NOT NULL, legenda TEXT NOT NULL, hashtags TEXT NOT NULL,
  quando INTEGER NOT NULL, fuso TEXT NOT NULL, estado TEXT NOT NULL, motivo TEXT NOT NULL DEFAULT '',
  chave TEXT NOT NULL, criado INTEGER NOT NULL, atualizado INTEGER NOT NULL, UNIQUE (cliente, chave));
CREATE UNIQUE INDEX IF NOT EXISTS plano_unico ON planos_publicacao (cliente, video, quando)
  WHERE estado NOT IN ('cancelado', 'falhou');
CREATE INDEX IF NOT EXISTS planos_do_cliente ON planos_publicacao (cliente, quando);
"""
_iniciado: set[str] = set()


@contextmanager
def _tx():
    con = publicacao._abrir()
    try:
        destino = str(publicacao.caminho())
        if destino not in _iniciado:
            con.executescript(ESQUEMA)
            _iniciado.add(destino)
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def _agora(agora: Optional[float] = None) -> int:
    return int(agora if agora is not None else time.time())


def _iso(t: int) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _quando(valor, agora: int) -> int:
    """Data ISO 8601 COM fuso (o navegador manda em UTC) → segundos UTC, no minuto. Sem fuso, no passado ou longe
    demais: recusa (adivinhar o fuso marcaria a hora errada)."""
    try:
        d = datetime.fromisoformat(str(valor or "").replace("Z", "+00:00"))
    except ValueError:
        raise financeiro.Recusa(400, "Escolha a data e a hora.") from None
    if d.tzinfo is None:
        raise financeiro.Recusa(400, "Data e hora sem fuso horário.")
    s = int(d.timestamp())
    s -= s % 60
    if s < agora - TOLERANCIA_S:
        raise financeiro.Recusa(400, "Escolha um horário no futuro.")
    if s > agora + HORIZONTE_S:
        raise financeiro.Recusa(400, "Planeje para no máximo um ano à frente.")
    return s


def _mesma_hora(valor, atual: int) -> bool:
    """O pedido repete a hora já marcada (editar só o texto de um plano cuja hora passou não é "hora no passado")."""
    try:
        d = datetime.fromisoformat(str(valor or "").replace("Z", "+00:00"))
    except ValueError:
        return False
    return d.tzinfo is not None and int(d.timestamp()) // 60 == int(atual) // 60


def _fuso(valor) -> str:
    f = str(valor or "UTC")[:64]
    return f if _FUSO.match(f) else "UTC"


def _hashtags(valor) -> list[str]:
    import comercial
    brutas = valor if isinstance(valor, list) else re.split(r"[\s,]+", str(valor or ""))
    brutas = [str(x) for x in brutas if str(x).strip().lstrip("#")]
    tags = comercial.hashtags_validas(brutas, limite=100)
    if len(tags) > comercial.HASHTAGS_MAX:
        raise financeiro.Recusa(400, f"Use no máximo {comercial.HASHTAGS_MAX} hashtags.")
    return tags


def _texto(legenda, tags: list[str]) -> str:
    texto = str(legenda or "").replace("\r\n", "\n").strip()
    completo = f"{texto}\n\n{' '.join(tags)}".strip()
    if publicacao._utf16(completo) > TEXTO_MAX:
        raise financeiro.Recusa(400, f"A descrição com as hashtags passa de {TEXTO_MAX} caracteres.")
    return texto


def _apagado(vid: str) -> bool:
    """O arquivo do vídeo não existe mais. Falha passageira de leitura (arquivo sendo salvo no Windows, outra sessão
    no modo hospedado) NÃO conta: o plano aparece com o vídeo indisponível e nada muda (revisão da Missão 10)."""
    import criador
    try:
        return not criador._arquivo(vid).exists()
    except Exception:                                   # noqa: BLE001 — identificador inválido: não há vídeo
        return True


# ── o vídeo do plano ──────────────────────────────────────────────────────────────────────
def _video(cid: str, vid: str) -> Optional[dict]:
    """O anúncio do cliente como ele vê (None se não existe ou é de outro cliente)."""
    import comercial
    import criador
    try:
        v = criador.carregar(vid)
    except Exception:                                   # noqa: BLE001 — apagado ou ilegível
        return None
    if v.get("cliente") != cid:
        return None
    a = comercial.anuncio_para_cliente(v)
    r = v.get("roteiro") or {}
    a["_sugestao"] = (r.get("legenda_sugerida") or a["legenda"], list(r.get("hashtags_sugeridas") or a["hashtags"]))
    a["_pessoa_real"] = bool((v.get("opcoes") or {}).get("pessoa"))
    return a


def _video_pronto(cid: str, vid: str) -> dict:
    a = _video(cid, str(vid or ""))
    if not a:
        raise financeiro.Recusa(404, "Vídeo não encontrado.")
    if a["estado"] != "pronto" or not a["video"]:
        raise financeiro.Recusa(409, "Só vídeos prontos podem ser planejados.")
    return a


def _resumo_video(a: Optional[dict]) -> dict:
    if not a:
        return {"existe": False, "pronto": False}
    return {"existe": True, "pronto": a["estado"] == "pronto" and bool(a["video"]), "nome": a["nome"],
            "capa": a["capa"], "foto": a["foto"], "video": a["video"], "arquivo": a["arquivo"],
            "duracao_s": a["duracao_s"], "modo": a["modo"], "pessoa_real": a["_pessoa_real"],
            "chamada_carrinho": a["chamada_carrinho"]}


def _publico(r: sqlite3.Row | dict, a: Optional[dict], agora: int) -> dict:
    estado = r["estado"]
    if estado == "planejado" and r["quando"] <= agora:
        estado = "pronto"
    tags = json.loads(r["hashtags"])
    sugestao = a["_sugestao"] if a else None
    return {"id": r["id"], "video": r["video"], "estado": estado, "estado_nome": ESTADOS[estado],
            "quando": _iso(r["quando"]), "fuso": r["fuso"], "legenda": r["legenda"], "hashtags": tags,
            "texto_editado": bool(sugestao) and (r["legenda"], tags) != (sugestao[0], sugestao[1]),
            "editavel": r["estado"] in EDITAVEIS, "proximos": sorted(TRANSICOES.get(r["estado"], set())),
            "motivo": r["motivo"], "criado": r["criado"], "atualizado": r["atualizado"], "video_info": _resumo_video(a)}


def _linha(con, cid: str, pid: str) -> dict:
    r = con.execute("SELECT * FROM planos_publicacao WHERE id = ? AND cliente = ?", (pid, cid)).fetchone()
    if not r:
        raise financeiro.Recusa(404, "Publicação planejada não encontrada.")
    return dict(r)


def _conflito() -> financeiro.Recusa:
    return financeiro.Recusa(409, "Este vídeo já está planejado para esse dia e horário.")


# ── operações ─────────────────────────────────────────────────────────────────────────────
def criar(cid: str, body: dict, agora: Optional[float] = None) -> dict:
    t = _agora(agora)
    chave = str(body.get("chave") or "")
    if not re.fullmatch(r"[\w-]{8,80}", chave):
        raise financeiro.Recusa(400, "Pedido sem identificação. Recarregue a página e tente de novo.")
    with _tx() as con:
        antigo = con.execute("SELECT * FROM planos_publicacao WHERE cliente = ? AND chave = ?", (cid, chave)).fetchone()
    if antigo:                                          # mesmo pedido de novo: o mesmo plano, nada duplicado
        return _publico(antigo, _video(cid, antigo["video"]), t)
    a = _video_pronto(cid, body.get("video"))
    quando = _quando(body.get("quando"), t)
    sug_legenda, sug_tags = a["_sugestao"]
    # texto inicial: o que veio do editor; sem nada, o texto atual do vídeo (a sugestão ou o que o cliente já ajustou)
    tags = _hashtags(body["hashtags"]) if "hashtags" in body else list(a["hashtags"] or sug_tags)
    legenda = _texto(body["legenda"] if "legenda" in body else (a["legenda"] or sug_legenda), tags)
    pid = uuid.uuid4().hex
    try:
        with _tx() as con:
            n = con.execute("SELECT COUNT(*) FROM planos_publicacao WHERE cliente = ? AND estado NOT IN "
                            "('cancelado', 'falhou', 'informado', 'confirmado')", (cid,)).fetchone()[0]
            if n >= MAX_ATIVOS:
                raise financeiro.Recusa(409, f"Você já tem {MAX_ATIVOS} publicações planejadas.")
            con.execute("INSERT INTO planos_publicacao (id, cliente, video, legenda, hashtags, quando, fuso, estado, "
                        "chave, criado, atualizado) VALUES (?, ?, ?, ?, ?, ?, ?, 'planejado', ?, ?, ?)",
                        (pid, cid, a["id"], legenda, json.dumps(tags, ensure_ascii=False), quando,
                         _fuso(body.get("fuso")), chave, t, t))
            r = _linha(con, cid, pid)
    except sqlite3.IntegrityError:
        with _tx() as con:                              # corrida com o mesmo pedido: devolve o que entrou
            antigo = con.execute("SELECT * FROM planos_publicacao WHERE cliente = ? AND chave = ?", (cid, chave)).fetchone()
        if antigo:
            return _publico(antigo, _video(cid, antigo["video"]), t)
        raise _conflito() from None
    return _publico(r, a, t)


def editar(cid: str, pid: str, body: dict, agora: Optional[float] = None) -> dict:
    t = _agora(agora)
    with _tx() as con:
        r = _linha(con, cid, pid)
    if r["estado"] not in EDITAVEIS:
        raise financeiro.Recusa(409, "Esta publicação já foi levada ao TikTok e não pode ser editada.")
    a = _video_pronto(cid, body["video"]) if body.get("video") and body["video"] != r["video"] else _video(cid, r["video"])
    if not a:
        raise financeiro.Recusa(409, "O vídeo desta publicação foi excluído.")
    novo = dict(r)
    if body.get("restaurar_texto"):
        novo["legenda"], tags = a["_sugestao"][0], list(a["_sugestao"][1])
    else:
        tags = _hashtags(body["hashtags"]) if "hashtags" in body else json.loads(r["hashtags"])
        if "legenda" in body:
            novo["legenda"] = body["legenda"]
    novo["legenda"] = _texto(novo["legenda"], tags)
    novo["hashtags"] = json.dumps(tags, ensure_ascii=False)
    novo["video"] = a["id"]
    if "quando" in body and not _mesma_hora(body["quando"], r["quando"]):   # hora igual: nada a conferir
        novo["quando"] = _quando(body["quando"], t)
    if "fuso" in body:
        novo["fuso"] = _fuso(body["fuso"])
    if r["estado"] == "falhou":                         # remarcar o que não deu certo volta ao planejamento
        novo["estado"], novo["motivo"] = "planejado", ""
    try:
        with _tx() as con:
            cur = con.execute("UPDATE planos_publicacao SET video = ?, legenda = ?, hashtags = ?, quando = ?, fuso = ?, "
                        "estado = ?, motivo = ?, atualizado = ? WHERE id = ? AND cliente = ? AND estado = ?",
                        (novo["video"], novo["legenda"], novo["hashtags"], novo["quando"], novo["fuso"], novo["estado"],
                         novo["motivo"], t, pid, cid, r["estado"]))
            if cur.rowcount != 1:                      # a situação mudou no meio (outra aba): nada foi salvo
                raise financeiro.Recusa(409, "Este plano mudou enquanto você editava. Abra de novo e confira.")
            r2 = _linha(con, cid, pid)
    except sqlite3.IntegrityError:
        raise _conflito() from None
    return _publico(r2, a, t)


def mudar_estado(cid: str, pid: str, estado: str, agora: Optional[float] = None) -> dict:
    """O cliente declara o que fez no TikTok. "confirmado" e "pronto" nunca vêm daqui."""
    t = _agora(agora)
    try:
        with _tx() as con:
            r = _linha(con, cid, pid)
            if estado not in TRANSICOES.get(r["estado"], set()):
                raise financeiro.Recusa(409, "Esta mudança não é possível agora.")
            con.execute("UPDATE planos_publicacao SET estado = ?, motivo = '', atualizado = ? WHERE id = ? AND cliente = ?",
                        (estado, t, pid, cid))
            r = _linha(con, cid, pid)
    except sqlite3.IntegrityError:                      # voltar a planejado num horário que já tem o mesmo vídeo
        raise _conflito() from None
    return _publico(r, _video(cid, r["video"]), t)


def cancelar(cid: str, pid: str, agora: Optional[float] = None) -> dict:
    return mudar_estado(cid, pid, "cancelado", agora)


def ao_apagar_video(cid: str, vid: str, agora: Optional[float] = None) -> int:
    """O vídeo foi excluído: os planos ativos dele são cancelados com o motivo (o histórico conta o que houve)."""
    t = _agora(agora)
    with _tx() as con:
        cur = con.execute("UPDATE planos_publicacao SET estado = 'cancelado', motivo = 'O vídeo foi excluído.', "
                          "atualizado = ? WHERE cliente = ? AND video = ? AND estado IN ('planejado', "
                          "'aguardando_tiktok', 'falhou')", (t, cid, vid))
        return cur.rowcount


def ativos_do_video(cid: str, vid: str) -> int:
    with _tx() as con:
        return con.execute("SELECT COUNT(*) FROM planos_publicacao WHERE cliente = ? AND video = ? AND estado IN "
                           "('planejado', 'aguardando_tiktok')", (cid, vid)).fetchone()[0]


def listar(cid: str, video: str = "", agora: Optional[float] = None) -> list[dict]:
    t = _agora(agora)
    sql, args = "SELECT * FROM planos_publicacao WHERE cliente = ?", [cid]
    if video:
        sql, args = sql + " AND video = ?", args + [video]
    with _tx() as con:
        linhas = [dict(r) for r in con.execute(sql + " ORDER BY quando LIMIT 1000", args)]
    videos: dict[str, Optional[dict]] = {}
    out = []
    for r in linhas:
        if r["video"] not in videos:
            videos[r["video"]] = _video(cid, r["video"])
        a = videos[r["video"]]
        if a is None and r["estado"] in ("planejado", "aguardando_tiktok", "falhou") and _apagado(r["video"]):
            ao_apagar_video(cid, r["video"], t)        # vídeo sumiu por outro caminho: conserta na leitura
            r = {**r, "estado": "cancelado", "motivo": "O vídeo foi excluído."}
        out.append(_publico(r, a, t))
    return out


# ── rotas ─────────────────────────────────────────────────────────────────────────────────
def _cid(request: Request) -> str:
    import comercial
    return comercial._exigir(request)["id"]


@router.get(API)
async def rota_listar(request: Request, video: str = ""):
    cid = _cid(request)
    return {"planos": listar(cid, video[:64]), "estados": ESTADOS, "real": False}


@router.post(API)
async def rota_criar(request: Request):
    cid = _cid(request)
    limites.conferir("plano", request, cid)
    return criar(cid, await json_body(request))


@router.patch(API + "/{pid}")
async def rota_editar(request: Request, pid: str):
    cid = _cid(request)
    limites.conferir("plano", request, cid)
    return editar(cid, pid, await json_body(request))


@router.post(API + "/{pid}/estado")
async def rota_estado(request: Request, pid: str):
    cid = _cid(request)
    limites.conferir("plano", request, cid)
    body = await json_body(request)
    return mudar_estado(cid, pid, str(body.get("estado") or ""))


@router.post(API + "/{pid}/cancelar")
async def rota_cancelar(request: Request, pid: str):
    cid = _cid(request)
    limites.conferir("plano", request, cid)
    return cancelar(cid, pid)
