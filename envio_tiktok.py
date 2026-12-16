"""Enviar o vídeo pronto como RASCUNHO para a caixa de entrada do TikTok — arquitetura pronta, tráfego real DESLIGADO.

Por que rascunho (Missão 9, docs/TIKTOK_INTEGRACAO.md): na Content Posting API, o modo "upload" (escopo video.upload)
entrega o arquivo na caixa de entrada do app do TikTok e QUEM PUBLICA É O CLIENTE, lá dentro: ele confere o vídeo,
escreve/cola a descrição, adiciona o produto (âncora do TikTok Shop) e marca o rótulo de IA. Pela documentação, o
modo upload não recebe título/legenda — por isso a Cenara entrega o texto para copiar.

Regras desta camada:
  - um rascunho enviado NUNCA é chamado de "publicado". "Publicado (confirmado)" só existe com confirmação do próprio
    TikTok (status PUBLISH_COMPLETE com o id do post). Sem isso, o estado fica "aguardando você" ou "desconhecido";
  - cada provedor declara suas CAPACIDADES (rascunho, post direto, legenda transferida, âncora, verificação, rede);
    a tela e os testes leem isso em vez de supor;
  - o provedor real recusa tudo enquanto REAL = False (falta app aprovado, OAuth oficial e tokens cifrados);
  - vídeo com foto de pessoa real (Moda com referência autorizada) não sai pela Cenara: a política comercial para
    pessoa real ainda não está clara (docs/TIKTOK_INTEGRACAO.md);
  - nada de senha, cookie, sessão de navegador, endpoint privado ou automação de navegador.
Sem rede: os testes e a simulação correm inteiros no computador."""
from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import asdict, dataclass
from typing import Optional

from fastapi import APIRouter, Request

import library
import publicacao
from common import error, json_body
from publicacao import FalhaProvedor, Recusa

router = APIRouter()
API = "/api/c"
REAL = False                     # enviar de verdade: desligado até o app ser aprovado (docs/TIKTOK_INTEGRACAO.md)

ESTADOS = {
    "preparado": "Rascunho preparado na Cenara",
    "upload_iniciado": "Envio iniciado",
    "enviado": "Enviado ao TikTok",
    "aguardando_cliente": "Aguardando você finalizar no TikTok",
    "publicado_verificado": "Publicado (confirmado pelo TikTok)",
    "falhou": "Falhou",
    "desconhecido": "Situação desconhecida: confira no app do TikTok",
}
TRANSICOES = {
    "preparado": {"upload_iniciado", "falhou"},
    "upload_iniciado": {"enviado", "aguardando_cliente", "falhou", "desconhecido"},
    "enviado": {"aguardando_cliente", "falhou", "desconhecido"},
    "aguardando_cliente": {"publicado_verificado", "falhou", "desconhecido"},
    "desconhecido": {"aguardando_cliente", "publicado_verificado", "falhou"},
    "publicado_verificado": set(),
    "falhou": set(),
}
FINAIS = {"publicado_verificado", "falhou"}


@dataclass(frozen=True)
class Capacidades:
    rascunho: bool               # entrega na caixa de entrada; o cliente finaliza no app
    post_direto: bool            # publica sem o cliente abrir o app (Direct Post)
    legenda_transferida: bool    # a descrição vai junto (no modo upload, não vai)
    ancora_produto: bool         # prende o produto do TikTok Shop ao vídeo (exige outra API; nenhuma tem)
    verifica_publicacao: bool    # consegue confirmar que virou post
    rede: bool                   # fala com a internet


CAPACIDADES = {
    # o caminho que funciona hoje: baixar/compartilhar e terminar no app (nada sai do computador sozinho)
    "manual": Capacidades(rascunho=False, post_direto=False, legenda_transferida=False, ancora_produto=False,
                          verifica_publicacao=False, rede=False),
    "tiktok_rascunho_simulado": Capacidades(rascunho=True, post_direto=False, legenda_transferida=False,
                                            ancora_produto=False, verifica_publicacao=True, rede=False),
    "tiktok_rascunho": Capacidades(rascunho=True, post_direto=False, legenda_transferida=False, ancora_produto=False,
                                   verifica_publicacao=True, rede=True),
}


def estado_do_status(status: str, post_id: str = "") -> str:
    """Status do /v2/post/publish/status/fetch/ → estado da Cenara. PUBLISH_COMPLETE sem id de post não prova nada."""
    s = str(status or "").upper()
    if s in ("PROCESSING_UPLOAD", "PROCESSING_DOWNLOAD"):
        return "upload_iniciado"
    if s == "SEND_TO_USER_INBOX":
        return "aguardando_cliente"
    if s == "PUBLISH_COMPLETE":
        # no modo upload, PUBLISH_COMPLETE = o cliente postou; o id público só vem depois da moderação e se o post
        # for público. Sem o id, não dá para afirmar "publicado" (pode ser privado ou estar em moderação)
        return "publicado_verificado" if post_id else "desconhecido"
    if s == "FAILED":
        return "falhou"
    return "desconhecido"


def mudar(atual: str, novo: str) -> str:
    """Só transições válidas; estado final não volta. Repetir o mesmo estado é aceito (consulta sem novidade)."""
    if novo == atual:
        return atual
    if novo not in TRANSICOES.get(atual, set()):
        raise ValueError(f"transição inválida: {atual} → {novo}")
    return novo


# ── provedores ────────────────────────────────────────────────────────────────────────────
class RascunhoSimulado:
    """Imita o modo upload sem rede: aceita, processa ~2 s e entrega na caixa de entrada. Nunca "publica": quem publica
    é o cliente no app, e a simulação não tem como saber. A conta com simular="falha_definitiva" falha no envio."""
    nome = "tiktok_rascunho_simulado"
    capacidades = CAPACIDADES[nome]

    def iniciar(self, conta: dict, envio: dict) -> str:
        if conta.get("simular") == "falha_definitiva":
            raise FalhaProvedor("spam_risk")
        return "simr_" + hashlib.sha256(envio["id"].encode()).hexdigest()[:20]

    def status(self, conta: dict, id_remoto: str, desde: int, agora: int) -> dict:
        return {"status": "SEND_TO_USER_INBOX" if agora - desde >= 2 else "PROCESSING_UPLOAD", "post_id": ""}


class RascunhoReal:
    """Modo upload de verdade (POST /v2/post/publish/inbox/video/init/, escopo video.upload): DESLIGADO."""
    nome = "tiktok_rascunho"
    capacidades = CAPACIDADES[nome]

    def _recusa(self, *_a, **_k):
        raise FalhaProvedor("integracao_desligada")
    iniciar = status = _recusa


def provedor(conta: dict):
    return RascunhoSimulado() if conta["simulado"] else RascunhoReal()


# ── banco (tabela própria no publicacao.db) ───────────────────────────────────────────────────
ESQUEMA = """
CREATE TABLE IF NOT EXISTS envios_rascunho (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL, conta TEXT NOT NULL, video TEXT NOT NULL, video_sha TEXT NOT NULL,
  provedor TEXT NOT NULL, estado TEXT NOT NULL, id_remoto TEXT NOT NULL DEFAULT '', post_id TEXT NOT NULL DEFAULT '',
  erro TEXT NOT NULL DEFAULT '', chave TEXT NOT NULL UNIQUE, criado INTEGER NOT NULL, atualizado INTEGER NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS um_rascunho_ativo ON envios_rascunho (conta, video_sha)
  WHERE estado NOT IN ('falhou');
"""
_prontos: set[str] = set()


def _tx():
    caminho = str(publicacao.caminho())
    if caminho not in _prontos:
        con = publicacao._abrir()
        try:
            con.executescript(ESQUEMA)
        finally:
            con.close()
        _prontos.add(caminho)
    return publicacao._tx()


def publico(r: dict) -> dict:
    p = CAPACIDADES[r["provedor"]]
    return {"id": r["id"], "conta": r["conta"], "video": r["video"], "estado": r["estado"],
            "estado_nome": ESTADOS[r["estado"]], "simulado": r["provedor"].endswith("_simulado"),
            "erro": r["erro"], "criado": r["criado"], "atualizado": r["atualizado"],
            "legenda_transferida": p.legenda_transferida, "ancora_produto": p.ancora_produto}


def preparar(cliente: str, conta_id: str, video_id: str, arquivo_url: str, chave: str, pessoa_real: bool,
             agora: Optional[float] = None) -> dict:
    """Prepara e inicia UM envio de rascunho. Mesma chave → mesmo envio; o mesmo arquivo não vai duas vezes à conta."""
    if pessoa_real:
        raise Recusa(403, "Vídeos com foto de pessoa real não são enviados pela Cenara. Baixe o vídeo e publique "
                          "você mesmo, conferindo as regras do TikTok.")
    if not re.fullmatch(r"[\w-]{8,80}", chave or ""):
        raise Recusa(400, "Pedido sem identificação. Recarregue a página.")
    path = library.file_path(arquivo_url)
    if not path or not path.is_file():
        raise Recusa(409, "O vídeo final não está disponível.")
    t = publicacao._agora(agora)
    video_sha = publicacao._sha_arquivo(path)
    with _tx() as con:
        ja = con.execute("SELECT * FROM envios_rascunho WHERE chave = ?", (chave,)).fetchone()
        if ja:
            if ja["cliente"] != cliente:
                raise Recusa(409, "Pedido repetido.")
            return publico(dict(ja))
        conta = publicacao._conta(con, cliente, conta_id)
        if conta["estado"] != "conectada":
            raise Recusa(409, "Conecte a conta de novo antes de enviar.")
        if con.execute("SELECT 1 FROM envios_rascunho WHERE conta = ? AND video_sha = ? AND estado != 'falhou'",
                       (conta_id, video_sha)).fetchone():
            raise Recusa(409, "Este vídeo já foi enviado como rascunho para esta conta.")
        prov = provedor(conta)
        eid = "rs_" + uuid.uuid4().hex[:16]
        con.execute("INSERT INTO envios_rascunho (id, cliente, conta, video, video_sha, provedor, estado, chave, criado, "
                    "atualizado) VALUES (?, ?, ?, ?, ?, ?, 'preparado', ?, ?, ?)",
                    (eid, cliente, conta_id, video_id, video_sha, prov.nome, chave, t, t))
    # o envio em si fica fora da transação (no real, é rede); o resultado é gravado depois
    try:
        remoto = prov.iniciar(conta, {"id": eid})
        novo, campos = mudar("preparado", "upload_iniciado"), {"id_remoto": remoto, "erro": ""}
    except FalhaProvedor as exc:
        novo, campos = mudar("preparado", "falhou"), {"id_remoto": "", "erro": _motivo(exc.codigo)}
    with _tx() as con:
        con.execute("UPDATE envios_rascunho SET estado = ?, id_remoto = ?, erro = ?, atualizado = ? WHERE id = ?",
                    (novo, campos["id_remoto"], campos["erro"], t, eid))
        return publico(dict(con.execute("SELECT * FROM envios_rascunho WHERE id = ?", (eid,)).fetchone()))


def _motivo(codigo: str) -> str:
    if codigo == "integracao_desligada":
        return "O envio oficial ao TikTok ainda não está disponível."
    if codigo == "spam_risk_too_many_pending_share":    # documentado: no máximo 5 rascunhos não publicados em 24 h
        return "Há 5 rascunhos esperando no seu TikTok. Publique ou descarte algum e tente de novo."
    return publicacao.MOTIVOS.get(codigo, "O TikTok recusou o envio.")


def conciliar(cliente: str, video_id: str, agora: Optional[float] = None) -> list[dict]:
    """Consulta o status dos envios em aberto deste vídeo e devolve a lista atualizada (mais novo primeiro)."""
    t = publicacao._agora(agora)
    with _tx() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM envios_rascunho WHERE cliente = ? AND video = ? "
                                             "ORDER BY criado DESC", (cliente, video_id)).fetchall()]
        contas = {r["conta"]: dict(c) for r in rows
                  if (c := con.execute("SELECT * FROM contas WHERE id = ?", (r["conta"],)).fetchone())}
    for r in rows:
        if r["estado"] in FINAIS or not r["id_remoto"] or r["conta"] not in contas:
            continue
        try:
            st = provedor(contas[r["conta"]]).status(contas[r["conta"]], r["id_remoto"], r["criado"], t)
            alvo = estado_do_status(st.get("status", ""), st.get("post_id", ""))
        except FalhaProvedor:
            alvo = "desconhecido"
        try:
            novo = mudar(r["estado"], alvo)
        except ValueError:
            novo = "desconhecido" if "desconhecido" in TRANSICOES[r["estado"]] else r["estado"]
        if novo != r["estado"]:
            with _tx() as con:
                con.execute("UPDATE envios_rascunho SET estado = ?, atualizado = ? WHERE id = ?", (novo, t, r["id"]))
            r["estado"], r["atualizado"] = novo, t
    return [publico(r) for r in rows]


# ── rotas ─────────────────────────────────────────────────────────────────────────────────
def _pessoa_real(v: dict) -> bool:
    return bool((v.get("opcoes") or {}).get("pessoa"))


@router.get(API + "/envio/capacidades")
async def capacidades(request: Request):
    publicacao._cliente(request)
    return {"real": REAL, "provedores": {k: asdict(c) for k, c in CAPACIDADES.items()}}


@router.get(API + "/anuncios/{vid}/rascunho-tiktok")
async def listar(request: Request, vid: str):
    import comercial
    c = publicacao._cliente(request)
    v = comercial._meu(request, vid)
    return {"envios": conciliar(c["id"], vid), "real": REAL, "pessoa_real": _pessoa_real(v)}


@router.post(API + "/anuncios/{vid}/rascunho-tiktok")
async def enviar(request: Request, vid: str):
    import comercial
    c = publicacao._cliente(request)
    v = comercial._meu(request, vid)
    a = comercial.anuncio_para_cliente(v)
    if a["estado"] != "pronto" or not a["video"]:
        return error(409, "O vídeo ainda não está pronto.")
    body = await json_body(request)
    try:
        return preparar(c["id"], str(body.get("conta") or ""), vid, a["video"], str(body.get("chave") or ""),
                        _pessoa_real(v))
    except Recusa as exc:
        return error(exc.status, exc.mensagem)
