"""Publicação no TikTok — fundação, com a integração REAL desligada.

O que existe aqui (docs/TIKTOK_INTEGRACAO.md):
  - contas conectadas por cliente (hoje só SIMULADAS: nenhuma senha, cookie ou token de verdade é pedido ou guardado);
  - fila durável em SQLite (DATA_DIR/publicacao.db): cada publicação guarda o hash do ARQUIVO do vídeo e o hash dos
    metadados que o cliente aprovou. Se o vídeo ou os metadados mudarem, nada é publicado: pede nova aprovação;
  - idempotência (a mesma chave de clique devolve a mesma publicação) e bloqueio de duplicidade (o mesmo vídeo não vai
    duas vezes para a mesma conta enquanto uma publicação estiver ativa ou publicada);
  - agendamento guardado em UTC (o navegador mostra no fuso do cliente);
  - novas tentativas só para falhas temporárias, com espera crescente e limite;
  - token vencido: renova com o refresh token; refresh vencido: pede para reconectar a conta;
  - cancelamento; retomada depois de reiniciar (o que estava "enviando" sem id do provedor fica "incerta" e NUNCA é
    reenviado sozinho, para não publicar duas vezes); conciliação pelo status do provedor;
  - as regras da Content Posting API (privacidade escolhida pelo usuário e sem padrão, interações desligadas por
    padrão, divulgação comercial, rótulo de conteúdo gerado por IA, limite de duração e de posts por dia).

Nada aqui abre conexão de rede. A classe do provedor real recusa tudo até existir app aprovado no TikTok, o fluxo
OAuth oficial e a confirmação de que publicar mais tarde (agendado) é permitido pela revisão do app."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from fastapi import APIRouter, Request

import library
from common import error, json_body

router = APIRouter()
log = logging.getLogger("open-higgsfield")
API = "/api/c"

REAL = False                       # publicar de verdade: desligado até a aprovação do app (docs/TIKTOK_INTEGRACAO.md)
PRIVACIDADES = {"PUBLIC_TO_EVERYONE": "Todo mundo", "MUTUAL_FOLLOW_FRIENDS": "Amigos (seguidores mútuos)",
                "FOLLOWER_OF_CREATOR": "Seguidores", "SELF_ONLY": "Só eu"}
POSTS_POR_DIA = 15                 # "typically around 15 posts per day/creator account" (compartilhado entre apps)
INICIOS_POR_MINUTO = 6             # limite por token do /post/publish/video/init/
TITULO_MAX = 2200                  # em unidades UTF-16
TOKEN_S, REFRESH_S = 2 * 3600, 180 * 24 * 3600
ESPERAS = (60, 300, 900)           # novas tentativas de falha temporária: 1, 5 e 15 minutos; depois, falhou
AGENDA_MAX_S = 30 * 24 * 3600
TEMPORARIAS = {"internal", "rate_limit_exceeded"}
MOTIVOS = {  # códigos de falha documentados → frase para o cliente
    "internal": "O TikTok teve um erro interno. Vamos tentar de novo.",
    "rate_limit_exceeded": "Muitos envios em pouco tempo. Vamos tentar de novo em instantes.",
    "spam_risk_too_many_posts": "A conta atingiu o limite de publicações de hoje. Tente amanhã.",
    "spam_risk_user_banned_from_posting": "Esta conta está impedida de publicar agora.",
    "spam_risk_text": "O TikTok recusou o texto da publicação. Revise a legenda.",
    "spam_risk": "O TikTok recusou esta publicação.",
    "duration_check_failed": "O vídeo passa da duração permitida para esta conta.",
    "privacy_level_option_mismatch": "A privacidade escolhida não está disponível para esta conta.",
    "auth_removed": "A conta desconectou o app. Conecte de novo.",
    "publish_cancelled": "A publicação foi cancelada no TikTok.",
}
ESTADOS = {"agendada": "Agendada", "enviando": "Enviando", "processando": "Processando no TikTok",
           "publicada": "Publicada", "falhou": "Falhou", "cancelada": "Cancelada",
           "incerta": "Confira no TikTok", "reautorizar": "Reconecte a conta", "consentimento": "Aprove de novo"}
ATIVAS = ("agendada", "enviando", "processando", "incerta", "reautorizar", "consentimento")
DECLARACAO = "Ao publicar, você concorda com a Confirmação de Uso de Músicas do TikTok."
DECLARACAO_MARCA = ("Ao publicar, você concorda com a Política de Conteúdo de Marca e a Confirmação de Uso de "
                    "Músicas do TikTok.")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS contas (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL, provedor TEXT NOT NULL, simulado INTEGER NOT NULL,
  apelido TEXT NOT NULL, usuario TEXT NOT NULL, privada INTEGER NOT NULL DEFAULT 0, simular TEXT NOT NULL DEFAULT '',
  token_expira INTEGER NOT NULL, refresh_expira INTEGER NOT NULL, estado TEXT NOT NULL, criado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS publicacoes (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL, conta TEXT NOT NULL, video TEXT NOT NULL, arquivo TEXT NOT NULL,
  video_sha TEXT NOT NULL, metadados TEXT NOT NULL, metadados_sha TEXT NOT NULL, consentimento TEXT NOT NULL,
  consentido_em INTEGER NOT NULL, agendado INTEGER NOT NULL, estado TEXT NOT NULL, tentativas INTEGER NOT NULL DEFAULT 0,
  proxima INTEGER NOT NULL, id_remoto TEXT NOT NULL DEFAULT '', chave TEXT NOT NULL UNIQUE,
  erro TEXT NOT NULL DEFAULT '', criado INTEGER NOT NULL, atualizado INTEGER NOT NULL, publicado_em INTEGER);
CREATE UNIQUE INDEX IF NOT EXISTS uma_por_video ON publicacoes (conta, video_sha)
  WHERE estado NOT IN ('cancelada', 'falhou');
CREATE INDEX IF NOT EXISTS fila ON publicacoes (estado, proxima);
CREATE TABLE IF NOT EXISTS eventos (
  id INTEGER PRIMARY KEY AUTOINCREMENT, pub TEXT NOT NULL, em INTEGER NOT NULL, estado TEXT NOT NULL,
  detalhe TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS inicios (conta TEXT NOT NULL, em INTEGER NOT NULL);
"""
_iniciado: set[str] = set()


class Recusa(Exception):
    def __init__(self, status: int, mensagem: str):
        super().__init__(mensagem)
        self.status, self.mensagem = status, mensagem


class FalhaProvedor(Exception):
    def __init__(self, codigo: str):
        super().__init__(codigo)
        self.codigo = codigo


# ── banco ─────────────────────────────────────────────────────────────────────────────────
def caminho() -> Path:
    return library.data_dir() / "publicacao.db"


def _abrir() -> sqlite3.Connection:
    destino = caminho()
    destino.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(destino, timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    if str(destino) not in _iniciado:
        con.execute("PRAGMA journal_mode = WAL")
        con.executescript(ESQUEMA)
        _iniciado.add(str(destino))
    return con


@contextmanager
def _tx():
    con = _abrir()
    try:
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def _agora(agora: Optional[float] = None) -> int:
    return int(agora if agora is not None else time.time())


def _evento(con, pub: str, estado: str, detalhe: str = "", agora: Optional[float] = None) -> None:
    con.execute("INSERT INTO eventos (pub, em, estado, detalhe) VALUES (?, ?, ?, ?)",
                (pub, _agora(agora), estado, detalhe[:300]))


# ── provedores ────────────────────────────────────────────────────────────────────────────
class ProvedorSimulado:
    """Imita a Content Posting API (Direct Post) sem rede: creator_info, init, status e renovação de token. O campo
    `simular` da conta escolhe o comportamento: "" (tudo certo), "falha_temporaria" (internal duas vezes e depois
    publica), "falha_definitiva" (spam_risk_text), "token_vencido" (o refresh também venceu)."""
    nome = "tiktok-simulado"

    def criador(self, conta: dict, publicadas_24h: int) -> dict:
        privacidades = (["FOLLOWER_OF_CREATOR", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"] if conta["privada"] else
                        ["PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"])
        return {"creator_nickname": conta["apelido"], "creator_username": conta["usuario"],
                "privacy_level_options": privacidades, "comment_disabled": False,
                "duet_disabled": bool(conta["privada"]), "stitch_disabled": bool(conta["privada"]),
                "max_video_post_duration_sec": 600, "pode_publicar": publicadas_24h < POSTS_POR_DIA}

    def iniciar(self, conta: dict, pub: dict) -> str:
        if conta["simular"] == "falha_definitiva":
            raise FalhaProvedor("spam_risk_text")
        if conta["simular"] == "falha_temporaria" and pub["tentativas"] < 2:
            raise FalhaProvedor("internal")
        return "sim_" + hashlib.sha256(pub["id"].encode()).hexdigest()[:20]

    def status(self, conta: dict, id_remoto: str, desde: int, agora: int) -> dict:
        return {"status": "PUBLISH_COMPLETE" if agora - desde >= 5 else "PROCESSING_UPLOAD", "motivo": ""}

    def renovar(self, conta: dict, agora: int) -> tuple[int, int]:
        if conta["simular"] == "token_vencido" or conta["refresh_expira"] <= agora:
            raise FalhaProvedor("auth_removed")
        return agora + TOKEN_S, agora + REFRESH_S        # o refresh token é trocado a cada renovação


class ProvedorReal:
    """Content Posting API de verdade: DESLIGADO. Ligar exige app aprovado (auditoria), OAuth oficial (Login Kit,
    escopos video.publish/video.upload), tokens cifrados no servidor e a confirmação de que publicar no horário
    agendado é permitido. Ver docs/TIKTOK_INTEGRACAO.md."""
    nome = "tiktok"

    def _recusa(self, *_a, **_k):
        raise FalhaProvedor("integracao_desligada")
    criador = iniciar = status = renovar = _recusa


def provedor(conta: dict):
    """Conta simulada → simulador. Conta real → provedor real, que recusa tudo enquanto REAL = False."""
    return ProvedorSimulado() if conta["simulado"] else ProvedorReal()


def video_do_anuncio(video_id: str) -> Optional[str]:
    """A URL do vídeo final ATUAL do anúncio (None se não está pronto): a fila confere contra o que foi aprovado."""
    import comercial
    import criador
    try:
        a = comercial.anuncio_para_cliente(criador.carregar(video_id))
    except Exception:                                   # noqa: BLE001 — apagado ou ilegível: não publica
        return None
    return a["video"] if a["estado"] == "pronto" else None


# ── contas ────────────────────────────────────────────────────────────────────────────────
def _conta_publica(c: sqlite3.Row | dict) -> dict:
    c = dict(c)
    return {"id": c["id"], "apelido": c["apelido"], "usuario": c["usuario"], "simulada": bool(c["simulado"]),
            "privada": bool(c["privada"]), "estado": c["estado"],
            "precisa_reconectar": c["estado"] != "conectada"}


def conectar_simulada(cliente: str, apelido: str, privada: bool = False, simular: str = "",
                      agora: Optional[float] = None) -> dict:
    """Uma conta de DEMONSTRAÇÃO. A conexão real seria o OAuth oficial do TikTok (nunca senha ou cookie)."""
    apelido = " ".join(str(apelido or "").split())[:40] or "Minha loja (demonstração)"
    if simular not in ("", "falha_temporaria", "falha_definitiva", "token_vencido"):
        raise Recusa(400, "Simulação desconhecida.")
    t = _agora(agora)
    cid = "ct_" + uuid.uuid4().hex[:16]
    usuario = re.sub(r"[^a-z0-9_.]", "", apelido.lower().replace(" ", "_"))[:24] or "demo"
    refresh = t - 1 if simular == "token_vencido" else t + REFRESH_S
    token = t - 1 if simular == "token_vencido" else t + TOKEN_S
    with _tx() as con:
        con.execute("INSERT INTO contas VALUES (?, ?, 'tiktok', 1, ?, ?, ?, ?, ?, ?, 'conectada', ?)",
                    (cid, cliente, apelido, usuario, int(bool(privada)), simular, token, refresh, t))
        row = con.execute("SELECT * FROM contas WHERE id = ?", (cid,)).fetchone()
    return _conta_publica(row)


def contas(cliente: str) -> list[dict]:
    con = _abrir()
    try:
        rows = con.execute("SELECT * FROM contas WHERE cliente = ? AND estado != 'removida' ORDER BY criado",
                           (cliente,)).fetchall()
    finally:
        con.close()
    return [_conta_publica(r) for r in rows]


def _conta(con, cliente: str, conta_id: str) -> dict:
    row = con.execute("SELECT * FROM contas WHERE id = ? AND cliente = ? AND estado != 'removida'",
                      (conta_id, cliente)).fetchone()
    if not row:
        raise Recusa(404, "Conta não encontrada.")
    return dict(row)


def desconectar(cliente: str, conta_id: str) -> None:
    with _tx() as con:
        _conta(con, cliente, conta_id)
        con.execute("UPDATE contas SET estado = 'removida' WHERE id = ?", (conta_id,))
        for r in con.execute("SELECT id FROM publicacoes WHERE conta = ? AND estado IN ('agendada', 'reautorizar', "
                             "'consentimento')", (conta_id,)).fetchall():
            con.execute("UPDATE publicacoes SET estado = 'cancelada', erro = 'conta desconectada' WHERE id = ?",
                        (r["id"],))
            _evento(con, r["id"], "cancelada", "conta desconectada")


def _publicadas_24h(con, conta_id: str, agora: int) -> int:
    return con.execute("SELECT COUNT(*) FROM publicacoes WHERE conta = ? AND estado IN ('processando', 'publicada') "
                       "AND COALESCE(publicado_em, atualizado) > ?", (conta_id, agora - 86400)).fetchone()[0]


def criador(cliente: str, conta_id: str, agora: Optional[float] = None) -> dict:
    """O que a tela de publicação precisa mostrar, sempre lido na hora (creator_info)."""
    con = _abrir()
    try:
        c = _conta(con, cliente, conta_id)
        n = _publicadas_24h(con, conta_id, _agora(agora))
    finally:
        con.close()
    info = provedor(c).criador(c, n)
    info["privacidades"] = [{"id": k, "nome": PRIVACIDADES[k]} for k in info["privacy_level_options"]]
    return info


# ── publicações ───────────────────────────────────────────────────────────────────────────
def _sha_arquivo(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def _canonico(meta: dict) -> str:
    return json.dumps(meta, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()


def _iso(t: Optional[int]) -> Optional[str]:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def quando_utc(valor, agora: Optional[float] = None) -> int:
    """"agora" ou uma data ISO 8601 COM fuso (o navegador manda em UTC) → segundos UTC. Data sem fuso é recusada:
    adivinhar o fuso publicaria na hora errada."""
    t = _agora(agora)
    if valor in (None, "", "agora"):
        return t
    try:
        d = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        raise Recusa(400, "Data e hora inválidas.") from None
    if d.tzinfo is None:
        raise Recusa(400, "Data e hora sem fuso horário.")
    s = int(d.timestamp())
    if s < t - 60:
        raise Recusa(400, "Escolha um horário no futuro.")
    if s > t + AGENDA_MAX_S:
        raise Recusa(400, "Agende para no máximo 30 dias à frente.")
    return max(s, t)


def _utf16(texto: str) -> int:
    return len(texto.encode("utf-16-le")) // 2


def metadados(body: dict, info: dict, duracao_s: float) -> dict:
    """Os metadados exatos que o cliente aprova, conferidos contra as regras do creator_info e das diretrizes."""
    privacidade = str(body.get("privacidade") or "")
    if not privacidade:
        raise Recusa(400, "Escolha quem pode ver a publicação.")          # sem valor padrão (diretriz do TikTok)
    if privacidade not in info["privacy_level_options"]:
        raise Recusa(400, "Esta privacidade não está disponível para a conta.")
    legenda = str(body.get("legenda") or "").strip()
    tags = body.get("hashtags") or []
    tags = tags if isinstance(tags, list) else re.split(r"[\s,]+", str(tags))
    tags = [("#" + str(t).strip().lstrip("#"))[:40] for t in tags if str(t).strip("# ")][:10]
    titulo = (legenda + ("\n" + " ".join(tags) if tags else "")).strip()
    if _utf16(titulo) > TITULO_MAX:
        raise Recusa(400, f"A legenda com as hashtags passa de {TITULO_MAX} caracteres.")
    inter = {}
    for k, flag in (("comentarios", "comment_disabled"), ("dueto", "duet_disabled"), ("stitch", "stitch_disabled")):
        ligado = body.get(k) is True
        if ligado and info.get(flag):
            raise Recusa(400, "Esta interação está desligada nas configurações da conta.")
        inter[k] = ligado                                              # nenhuma vem marcada por padrão
    com = body.get("comercial") if isinstance(body.get("comercial"), dict) else {}
    comercial = {"ativo": com.get("ativo") is True, "sua_marca": com.get("sua_marca") is True,
                 "conteudo_de_marca": com.get("conteudo_de_marca") is True}
    if comercial["ativo"] and not (comercial["sua_marca"] or comercial["conteudo_de_marca"]):
        raise Recusa(400, "Diga se o conteúdo promove a sua marca, a de terceiros ou as duas.")
    if not comercial["ativo"]:
        comercial["sua_marca"] = comercial["conteudo_de_marca"] = False
    if comercial["conteudo_de_marca"] and privacidade == "SELF_ONLY":
        raise Recusa(400, "Conteúdo de marca não pode ficar visível só para você.")
    if duracao_s and duracao_s > info["max_video_post_duration_sec"]:
        raise Recusa(400, "O vídeo passa da duração permitida para esta conta.")
    prod = body.get("produto") if isinstance(body.get("produto"), dict) else None
    produto = {"id": str(prod.get("id"))[:64], "nome": str(prod.get("nome") or "")[:80]} if prod and prod.get("id") else None
    return {"titulo": titulo, "legenda": legenda, "hashtags": tags, "privacidade": privacidade, **inter,
            "comercial": comercial, "ia": True,                         # vídeo criado por IA: o rótulo é obrigatório
            "produto": produto}


def criar(cliente: str, conta_id: str, video_id: str, arquivo_url: str, duracao_s: float, body: dict,
          agora: Optional[float] = None) -> dict:
    """Aprovação explícita de UM vídeo (pelo hash do arquivo) com UNS metadados (pelo hash) para UMA conta e UM
    horário. A mesma `chave` devolve a mesma publicação; o mesmo vídeo não entra duas vezes na mesma conta."""
    if body.get("consentimento") is not True:
        raise Recusa(400, "Confirme que você revisou o vídeo e os dados da publicação.")
    chave = str(body.get("chave") or "")
    if not re.fullmatch(r"[\w-]{8,80}", chave):
        raise Recusa(400, "Pedido sem identificação. Recarregue a página.")
    path = library.file_path(arquivo_url)
    if not path or not path.is_file():
        raise Recusa(409, "O vídeo final não está disponível.")
    t = _agora(agora)
    info = criador(cliente, conta_id, t)
    if not info["pode_publicar"]:
        raise Recusa(429, "A conta atingiu o limite de publicações por agora. Tente mais tarde.")
    meta = metadados(body, info, duracao_s)
    quando = quando_utc(body.get("quando"), t)
    video_sha = _sha_arquivo(path)
    meta_sha = _sha(_canonico(meta))
    consentimento = _sha(f"{video_sha}|{meta_sha}|{conta_id}|{quando}")
    with _tx() as con:
        ja = con.execute("SELECT * FROM publicacoes WHERE chave = ?", (chave,)).fetchone()
        if ja:
            if ja["cliente"] != cliente:
                raise Recusa(409, "Pedido repetido.")
            return publica(dict(ja))
        _conta(con, cliente, conta_id)
        dup = con.execute("SELECT id, estado FROM publicacoes WHERE conta = ? AND video_sha = ? AND estado NOT IN "
                          "('cancelada', 'falhou')", (conta_id, video_sha)).fetchone()
        if dup:
            raise Recusa(409, "Este vídeo já está publicado ou na fila desta conta.")
        pid = "pb_" + uuid.uuid4().hex[:16]
        con.execute("INSERT INTO publicacoes (id, cliente, conta, video, arquivo, video_sha, metadados, metadados_sha, "
                    "consentimento, consentido_em, agendado, estado, tentativas, proxima, chave, criado, atualizado) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'agendada', 0, ?, ?, ?, ?)",
                    (pid, cliente, conta_id, video_id, arquivo_url, video_sha, _canonico(meta), meta_sha,
                     consentimento, t, quando, quando, chave, t, t))
        _evento(con, pid, "agendada", "aprovada pelo cliente", t)
        row = con.execute("SELECT * FROM publicacoes WHERE id = ?", (pid,)).fetchone()
    return publica(dict(row))


def publica(r: dict) -> dict:
    meta = json.loads(r["metadados"])
    return {"id": r["id"], "conta": r["conta"], "video": r["video"], "estado": r["estado"],
            "estado_nome": ESTADOS.get(r["estado"], r["estado"]) + (" (simulação)" if r["estado"] == "publicada" else ""),
            "agendado": _iso(r["agendado"]), "criado": _iso(r.get("criado")),
            "publicado_em": _iso(r.get("publicado_em")), "erro": r["erro"], "tentativas": r["tentativas"],
            "legenda": meta["legenda"], "hashtags": meta["hashtags"], "privacidade": meta["privacidade"],
            "privacidade_nome": PRIVACIDADES.get(meta["privacidade"], ""), "comercial": meta["comercial"],
            "ia": meta["ia"], "produto": meta.get("produto"), "cancelavel": r["estado"] in ("agendada", "reautorizar",
                                                                                             "consentimento"),
            "simulada": True}


def do_video(cliente: str, video_id: str) -> list[dict]:
    con = _abrir()
    try:
        rows = con.execute("SELECT * FROM publicacoes WHERE cliente = ? AND video = ? ORDER BY criado DESC",
                           (cliente, video_id)).fetchall()
    finally:
        con.close()
    return [publica(dict(r)) for r in rows]


def do_cliente(cliente: str, limite: int = 200) -> list[dict]:
    """Todas as publicações do cliente (a página Publicações), da mais recente para a mais antiga."""
    con = _abrir()
    try:
        rows = con.execute("SELECT * FROM publicacoes WHERE cliente = ? ORDER BY criado DESC LIMIT ?",
                           (cliente, int(limite))).fetchall()
    finally:
        con.close()
    return [publica(dict(r)) for r in rows]


def cancelar(cliente: str, pub_id: str, agora: Optional[float] = None) -> dict:
    with _tx() as con:
        r = con.execute("SELECT * FROM publicacoes WHERE id = ? AND cliente = ?", (pub_id, cliente)).fetchone()
        if not r:
            raise Recusa(404, "Publicação não encontrada.")
        if r["estado"] not in ("agendada", "reautorizar", "consentimento"):
            raise Recusa(409, "Esta publicação já foi enviada e não pode mais ser cancelada aqui.")
        con.execute("UPDATE publicacoes SET estado = 'cancelada', atualizado = ? WHERE id = ?", (_agora(agora), pub_id))
        _evento(con, pub_id, "cancelada", "pelo cliente", agora)
        r = con.execute("SELECT * FROM publicacoes WHERE id = ?", (pub_id,)).fetchone()
    return publica(dict(r))


# ── a fila ────────────────────────────────────────────────────────────────────────────────
def _mudar(con, pub: str, estado: str, agora: int, **campos) -> None:
    sets = ", ".join(f"{k} = ?" for k in campos)
    con.execute(f"UPDATE publicacoes SET estado = ?, atualizado = ?{', ' + sets if sets else ''} WHERE id = ?",
                (estado, agora, *campos.values(), pub))
    _evento(con, pub, estado, str(campos.get("erro") or ""), agora)


def retomar(agora: Optional[float] = None) -> int:
    """Ao iniciar o app: o que estava "enviando" sem id do provedor pode ou não ter chegado ao TikTok. Não é reenviado
    sozinho (publicaria duas vezes): fica "incerta" até o cliente conferir. Com id, segue para a conciliação."""
    t = _agora(agora)
    n = 0
    with _tx() as con:
        for r in con.execute("SELECT id, id_remoto FROM publicacoes WHERE estado = 'enviando'").fetchall():
            if r["id_remoto"]:
                _mudar(con, r["id"], "processando", t, proxima=t)
            else:
                _mudar(con, r["id"], "incerta", t, erro="O app reiniciou durante o envio. Confira no TikTok se o "
                                                      "vídeo foi publicado antes de tentar de novo.")
            n += 1
    return n


def processar(video_atual: Callable[[str], Optional[str]], agora: Optional[float] = None) -> list[str]:
    """Uma volta na fila: publica o que venceu o horário, confere o status do que está processando. `video_atual(id)`
    devolve a URL do vídeo final ATUAL do anúncio. Devolve o que mudou (para log e testes)."""
    t = _agora(agora)
    feitos = []
    con = _abrir()
    try:
        con.execute("DELETE FROM inicios WHERE em < ?", (t - 3600,))
        devidas = [dict(r) for r in con.execute(
            "SELECT * FROM publicacoes WHERE estado IN ('agendada', 'processando') AND proxima <= ? ORDER BY proxima "
            "LIMIT 50", (t,)).fetchall()]
    finally:
        con.close()
    for pub in devidas:
        try:
            feitos.append(f"{pub['id']}:{_um(pub, video_atual, t)}")
        except Exception:                               # noqa: BLE001 — uma publicação nunca derruba a fila
            log.exception("publicacao: erro inesperado em %s", pub["id"])
    return feitos


def _um(pub: dict, video_atual: Callable[[str], Optional[str]], t: int) -> str:
    with _tx() as con:
        c = con.execute("SELECT * FROM contas WHERE id = ?", (pub["conta"],)).fetchone()
        atual = con.execute("SELECT estado FROM publicacoes WHERE id = ?", (pub["id"],)).fetchone()["estado"]
        if atual != pub["estado"]:                     # cancelada ou tratada por outra volta
            return "ignorada"
        if not c or c["estado"] == "removida":
            _mudar(con, pub["id"], "cancelada", t, erro="conta desconectada")
            return "cancelada"
        c = dict(c)
        prov = provedor(c)
        if pub["estado"] == "processando":            # conciliação com o status do provedor
            try:
                st = prov.status(c, pub["id_remoto"], pub["atualizado"], t)
            except FalhaProvedor as exc:
                _mudar(con, pub["id"], "processando", t, proxima=t + 60, erro=exc.codigo)
                return "status indisponível"
            if st["status"] == "PUBLISH_COMPLETE":
                _mudar(con, pub["id"], "publicada", t, publicado_em=t, erro="")
                return "publicada"
            if st["status"] == "FAILED":
                _mudar(con, pub["id"], "falhou", t, erro=MOTIVOS.get(st["motivo"], "O TikTok recusou a publicação."))
                return "falhou"
            con.execute("UPDATE publicacoes SET proxima = ? WHERE id = ?", (t + 10, pub["id"]))
            return "processando"
        # agendada e vencida: confere consentimento, token e limites ANTES de enviar
        url = video_atual(pub["video"])
        path = library.file_path(url or "")
        if url != pub["arquivo"] or not path or _sha_arquivo(path) != pub["video_sha"]:
            _mudar(con, pub["id"], "consentimento", t, erro="O vídeo mudou depois da sua aprovação. Revise e aprove "
                                                           "de novo.")
            return "consentimento"
        if _sha(_canonico(json.loads(pub["metadados"]))) != pub["metadados_sha"]:
            _mudar(con, pub["id"], "consentimento", t, erro="Os dados da publicação mudaram. Aprove de novo.")
            return "consentimento"
        if c["token_expira"] <= t:
            try:
                token, refresh = prov.renovar(c, t)
                con.execute("UPDATE contas SET token_expira = ?, refresh_expira = ? WHERE id = ?", (token, refresh, c["id"]))
            except FalhaProvedor:
                con.execute("UPDATE contas SET estado = 'reconectar' WHERE id = ?", (c["id"],))
                _mudar(con, pub["id"], "reautorizar", t, erro=MOTIVOS["auth_removed"])
                return "reautorizar"
        if _publicadas_24h(con, c["id"], t) >= POSTS_POR_DIA:
            _mudar(con, pub["id"], "agendada", t, proxima=t + 3600, erro=MOTIVOS["spam_risk_too_many_posts"])
            return "limite diário"
        recentes = con.execute("SELECT COUNT(*) FROM inicios WHERE conta = ? AND em > ?", (c["id"], t - 60)).fetchone()[0]
        if recentes >= INICIOS_POR_MINUTO:
            con.execute("UPDATE publicacoes SET proxima = ? WHERE id = ?", (t + 15, pub["id"]))
            return "aguardando limite por minuto"
        con.execute("INSERT INTO inicios VALUES (?, ?)", (c["id"], t))
        _mudar(con, pub["id"], "enviando", t)        # gravado ANTES de chamar o provedor (retomar() sabe o que houve)
    try:
        id_remoto = prov.iniciar(c, pub)
    except FalhaProvedor as exc:
        with _tx() as con:
            tentativas = pub["tentativas"] + 1
            if exc.codigo in TEMPORARIAS and tentativas <= len(ESPERAS):
                _mudar(con, pub["id"], "agendada", t, tentativas=tentativas, proxima=t + ESPERAS[tentativas - 1],
                       erro=MOTIVOS.get(exc.codigo, exc.codigo))
                return "nova tentativa"
            _mudar(con, pub["id"], "falhou", t, tentativas=tentativas,
                   erro=MOTIVOS.get(exc.codigo, "Não foi possível publicar."))
            return "falhou"
    with _tx() as con:
        _mudar(con, pub["id"], "processando", t, id_remoto=id_remoto, proxima=t + 5, erro="")
    return "enviada"


async def ciclo(video_atual: Callable[[str], Optional[str]], intervalo: float = 10.0) -> None:
    """A fila rodando junto com o app (só o provedor simulado enquanto REAL = False)."""
    await asyncio.to_thread(retomar)
    while True:
        try:
            await asyncio.to_thread(processar, video_atual)
        except Exception:                               # noqa: BLE001
            log.exception("publicacao: volta da fila falhou")
        await asyncio.sleep(intervalo)


# ── rotas do cliente (tudo simulado) ──────────────────────────────────────────────────────
def _cliente(request: Request) -> dict:
    import comercial                                    # (comercial não importa este módulo)
    return comercial._exigir(request)


def _erro(exc: Exception):
    if isinstance(exc, Recusa):
        return error(exc.status, exc.mensagem)
    from providers import ProviderError
    if isinstance(exc, ProviderError):
        return error(exc.status, exc.message)
    raise exc


@router.get(API + "/tiktok")
async def estado_tiktok(request: Request):
    c = _cliente(request)
    return {"real": REAL, "contas": contas(c["id"]), "declaracao": DECLARACAO, "declaracao_marca": DECLARACAO_MARCA,
            "aviso": "Simulação: nada é publicado no TikTok. A integração oficial depende da aprovação do app.",
            "privacidades": PRIVACIDADES, "posts_por_dia": POSTS_POR_DIA,
            # post comum (Content Posting API) e post com produto (TikTok Shop, affiliate_creator) são integrações
            # diferentes: a âncora de produto aqui é só simulação
            "loja": {"disponivel": False, "simulada": True,
                     "motivo": "Vincular produto exige a API do TikTok Shop (outra autorização), ainda não conectada."}}


@router.get(API + "/publicacoes")
async def todas(request: Request):
    c = _cliente(request)
    return {"publicacoes": do_cliente(c["id"]), "contas": contas(c["id"]), "real": REAL}


@router.post(API + "/tiktok/contas")
async def conectar(request: Request):
    c = _cliente(request)
    body = await json_body(request)
    if REAL and not body.get("simulada"):
        return error(501, "A conexão oficial com o TikTok ainda não está disponível.")
    try:
        return conectar_simulada(c["id"], str(body.get("apelido") or ""), body.get("privada") is True,
                                 str(body.get("simular") or ""))
    except Recusa as exc:
        return _erro(exc)


@router.delete(API + "/tiktok/contas/{conta_id}")
async def remover_conta(request: Request, conta_id: str):
    c = _cliente(request)
    try:
        desconectar(c["id"], conta_id)
    except Recusa as exc:
        return _erro(exc)
    return {"ok": True}


@router.get(API + "/tiktok/contas/{conta_id}/criador")
async def info_criador(request: Request, conta_id: str):
    c = _cliente(request)
    try:
        return criador(c["id"], conta_id)
    except Recusa as exc:
        return _erro(exc)


@router.get(API + "/tiktok/produtos")
async def produtos(request: Request):
    """Produtos para a âncora do TikTok Shop (SIMULADOS: os anúncios prontos do próprio cliente). De verdade, viriam
    da vitrine do criador pela API do TikTok Shop (affiliate_creator), que é outra autorização."""
    import comercial
    import criador as cr
    c = _cliente(request)
    out = []
    for v in await asyncio.to_thread(cr._meus):
        if v.get("cliente") == c["id"]:
            nome = comercial.anuncio_para_cliente(v)["nome"]
            out.append({"id": "sim_" + _sha(v["id"])[:12], "nome": nome})
    return {"produtos": list({p["nome"]: p for p in out}.values())[:30], "simulado": True}


@router.get(API + "/anuncios/{vid}/publicacoes")
async def listar(request: Request, vid: str):
    import comercial
    c = _cliente(request)
    comercial._meu(request, vid)
    return {"publicacoes": do_video(c["id"], vid)}


@router.post(API + "/anuncios/{vid}/publicacoes")
async def publicar(request: Request, vid: str):
    import comercial
    c = _cliente(request)
    try:
        v = comercial._meu(request, vid)
    except Exception as exc:                            # noqa: BLE001
        return _erro(exc)
    a = comercial.anuncio_para_cliente(v)
    if a["estado"] != "pronto" or not a["video"]:
        return error(409, "O vídeo ainda não está pronto.")
    if (v.get("opcoes") or {}).get("pessoa"):         # foto de pessoa real: política comercial incerta (Missão 9)
        return error(403, "Vídeos com foto de pessoa real não são publicados pela Cenara. Baixe o vídeo e publique "
                          "você mesmo, conferindo as regras do TikTok.")
    body = await json_body(request)
    try:
        return criar(c["id"], str(body.get("conta") or ""), vid, a["video"], float(a["duracao_s"] or 0), body)
    except Recusa as exc:
        return _erro(exc)


@router.post(API + "/publicacoes/{pub_id}/cancelar")
async def cancelar_rota(request: Request, pub_id: str):
    c = _cliente(request)
    try:
        return cancelar(c["id"], pub_id)
    except Recusa as exc:
        return _erro(exc)
