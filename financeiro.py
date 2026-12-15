"""Finanças internas do serviço (por enquanto, só simuladas): clientes, pagamentos, franquia de vídeos do mês,
orçamento de produção e o gasto real com provedores.

Seis coisas que nunca se misturam:
  1. receita do cliente (pagamentos, em centavos de real);
  2. franquia de vídeos do cliente (vídeos por período);
  3. orçamento interno de produção (teto por vídeo e teto mensal do serviço, em micro-dólares);
  4. gasto real com provedores (registrado por chamada, em micro-dólares, com a origem do valor);
  5. saldo da conta do provedor (só leitura, quando o provedor informa; nunca inventado);
  6. transações pendentes no provedor (pedido aceito, resultado ainda não conhecido).

Regras:
  - Dinheiro é sempre inteiro (centavos ou micro-dólares). Conversões usam Decimal com arredondamento explícito.
  - Tudo que decide se há vídeo ou orçamento roda dentro de uma transação BEGIN IMMEDIATE (SQLite em modo WAL):
    dois pedidos ao mesmo tempo nunca usam o mesmo vídeo da franquia nem o mesmo orçamento.
  - Cada pedido tem uma chave de idempotência: repetir o clique devolve o mesmo pedido, sem reservar de novo.
  - O vídeo da franquia só é consumido quando o anúncio é entregue. Falhou? O vídeo volta para a franquia; o gasto
    real com o provedor continua registrado (o provedor pode ter cobrado).
  - Teto mensal de gasto real começa em zero: sem um valor definido pelo dono no laboratório, nenhuma produção real
    é aceita (falha fechada). Produções simuladas não gastam e ficam separadas.
  - Pagamentos aqui são simulados. Não há cobrança, cartão, Pix nem webhook.
"""
from __future__ import annotations

import calendar
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Iterator, Optional

import library

MICRO = 1_000_000
PERIODO_S = 30 * 24 * 3600
ESTADOS_ATIVOS = ("reservado", "entregue")          # o que conta contra a franquia
_trava = threading.Lock()


class Recusa(Exception):
    """Pedido recusado por regra de negócio. `mensagem` é para o cliente; `motivo` fica no laboratório."""

    def __init__(self, status: int, mensagem: str, motivo: str = ""):
        super().__init__(mensagem)
        self.status, self.mensagem, self.motivo = status, mensagem, motivo or mensagem


# ── conversões (Decimal, nunca float) ─────────────────────────────────────────────────────
def _dec(valor) -> Decimal:
    try:
        d = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        raise ValueError(f"valor inválido: {valor!r}") from None
    if not d.is_finite():
        raise ValueError(f"valor inválido: {valor!r}")
    return d


def usd_micro(usd, para_cima: bool = False) -> int:
    """US$ → micro-dólares inteiros. `para_cima` (reservas): nunca reserva menos do que pode custar."""
    modo = ROUND_CEILING if para_cima else ROUND_HALF_UP
    return int((_dec(usd) * MICRO).quantize(Decimal(1), rounding=modo))


def centavos(brl) -> int:
    return int((_dec(brl) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def micro_em_usd(micro: int) -> str:
    return str((Decimal(micro) / MICRO).quantize(Decimal("0.000001")))


def centavos_em_brl(c: int) -> str:
    return f"{Decimal(c) / 100:.2f}"


# ── banco ─────────────────────────────────────────────────────────────────────────────────
ESQUEMA = """
CREATE TABLE IF NOT EXISTS clientes (
  id TEXT PRIMARY KEY, nome TEXT NOT NULL, simulado INTEGER NOT NULL DEFAULT 1, criado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pagamentos (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL REFERENCES clientes(id), plano TEXT NOT NULL,
  valor_centavos INTEGER NOT NULL CHECK (valor_centavos >= 0), moeda TEXT NOT NULL DEFAULT 'BRL',
  simulado INTEGER NOT NULL, estado TEXT NOT NULL, chave TEXT NOT NULL UNIQUE, criado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS periodos (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL REFERENCES clientes(id), plano TEXT NOT NULL,
  pagamento TEXT NOT NULL UNIQUE REFERENCES pagamentos(id), inicio INTEGER NOT NULL, fim INTEGER NOT NULL,
  videos INTEGER NOT NULL CHECK (videos >= 0), orcamento_video_micro INTEGER NOT NULL, criado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pedidos (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL REFERENCES clientes(id), periodo TEXT NOT NULL REFERENCES periodos(id),
  video TEXT NOT NULL, chave TEXT NOT NULL UNIQUE, estado TEXT NOT NULL, orcamento_micro INTEGER NOT NULL,
  simulado INTEGER NOT NULL, configuracao TEXT NOT NULL DEFAULT '', motivo TEXT NOT NULL DEFAULT '',
  criado INTEGER NOT NULL, atualizado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS gastos (
  id INTEGER PRIMARY KEY AUTOINCREMENT, pedido TEXT, cliente TEXT, etapa TEXT NOT NULL, provedor TEXT NOT NULL,
  modelo TEXT NOT NULL, usd_micro INTEGER NOT NULL CHECK (usd_micro >= 0), origem TEXT NOT NULL,
  simulado INTEGER NOT NULL, id_provedor TEXT NOT NULL DEFAULT '', obs TEXT NOT NULL DEFAULT '',
  acima_do_orcamento INTEGER NOT NULL DEFAULT 0, criado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pendencias (
  id INTEGER PRIMARY KEY AUTOINCREMENT, pedido TEXT, provedor TEXT NOT NULL, modelo TEXT NOT NULL,
  id_provedor TEXT NOT NULL, estimado_micro INTEGER NOT NULL, estado TEXT NOT NULL, criado INTEGER NOT NULL,
  resolvido INTEGER, UNIQUE (provedor, id_provedor));
CREATE TABLE IF NOT EXISTS config (chave TEXT PRIMARY KEY, valor TEXT NOT NULL, atualizado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS saldos_provedor (
  id INTEGER PRIMARY KEY AUTOINCREMENT, provedor TEXT NOT NULL, valor TEXT NOT NULL, unidade TEXT NOT NULL,
  fonte TEXT NOT NULL, lido INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS concessoes (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL REFERENCES clientes(id), periodo TEXT NOT NULL REFERENCES periodos(id),
  videos INTEGER NOT NULL CHECK (videos > 0), chave TEXT NOT NULL UNIQUE, motivo TEXT NOT NULL, criado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS cobrancas (
  id TEXT PRIMARY KEY, provedor TEXT NOT NULL, cliente TEXT NOT NULL REFERENCES clientes(id), plano TEXT NOT NULL,
  valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0), forma TEXT NOT NULL, referencia TEXT NOT NULL UNIQUE,
  estado TEXT NOT NULL, pagamento TEXT REFERENCES pagamentos(id), criado INTEGER NOT NULL, atualizado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS eventos_pagamento (
  id TEXT PRIMARY KEY, provedor TEXT NOT NULL, evento TEXT NOT NULL, cobranca TEXT NOT NULL, resultado TEXT NOT NULL,
  recebido INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rascunhos (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL REFERENCES clientes(id), dados TEXT NOT NULL,
  etapa INTEGER NOT NULL DEFAULT 0, criado INTEGER NOT NULL, atualizado INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS envios (url TEXT PRIMARY KEY, cliente TEXT NOT NULL, criado INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS rascunhos_cliente ON rascunhos (cliente, atualizado);
CREATE INDEX IF NOT EXISTS pedidos_periodo ON pedidos (periodo, estado);
CREATE INDEX IF NOT EXISTS gastos_pedido ON gastos (pedido);
"""


def caminho() -> Path:
    return library.data_dir() / "financeiro.db"


_iniciado: set[str] = set()


def _abrir() -> sqlite3.Connection:
    destino = caminho()
    destino.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(destino, timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    if str(destino) not in _iniciado:
        con.execute("PRAGMA journal_mode = WAL")
        con.executescript(ESQUEMA)
        _iniciado.add(str(destino))
    return con


@contextmanager
def transacao() -> Iterator[sqlite3.Connection]:
    """BEGIN IMMEDIATE: a trava de escrita é tomada antes da leitura que decide (sem corrida entre conferir e gravar).
    A trava de processo evita disputa entre threads; o SQLite cuida de outros processos."""
    with _trava:
        con = _abrir()
        try:
            con.execute("BEGIN IMMEDIATE")
            try:
                yield con
            except BaseException:
                con.execute("ROLLBACK")
                raise
            con.execute("COMMIT")
        finally:
            con.close()


def _ler(sql: str, args: tuple = ()) -> list[dict]:
    con = _abrir()
    try:
        return [dict(r) for r in con.execute(sql, args).fetchall()]
    finally:
        con.close()


def _agora(agora: Optional[float]) -> int:
    return int(agora if agora is not None else time.time())


# ── configuração do dono ──────────────────────────────────────────────────────────────────
def config(chave: str, padrao: str = "") -> str:
    linhas = _ler("SELECT valor FROM config WHERE chave = ?", (chave,))
    return linhas[0]["valor"] if linhas else padrao


def definir(chave: str, valor: str) -> None:
    with transacao() as con:
        con.execute("INSERT INTO config (chave, valor, atualizado) VALUES (?, ?, ?) "
                    "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor, atualizado = excluded.atualizado",
                    (chave, str(valor), int(time.time())))


def teto_mensal_micro() -> int:
    """Teto de gasto REAL com provedores no mês, definido pelo dono. Zero (padrão): nenhuma produção real."""
    try:
        return max(0, int(config("teto_mensal_micro", "0")))
    except ValueError:
        return 0


def _mes(agora: int) -> int:
    """Início do mês (UTC) de `agora`."""
    t = time.gmtime(agora)
    return calendar.timegm((t.tm_year, t.tm_mon, 1, 0, 0, 0))


# ── clientes, pagamentos e períodos ───────────────────────────────────────────────────────
def criar_cliente(nome: str, simulado: bool = True, agora: Optional[float] = None) -> dict:
    nome = " ".join(str(nome or "").split())[:80] or "Cliente simulado"
    cid = uuid.uuid4().hex
    with transacao() as con:
        con.execute("INSERT INTO clientes (id, nome, simulado, criado) VALUES (?, ?, ?, ?)",
                    (cid, nome, int(simulado), _agora(agora)))
    return cliente(cid)


def cliente(cid: str) -> Optional[dict]:
    linhas = _ler("SELECT * FROM clientes WHERE id = ?", (str(cid or ""),))
    return linhas[0] if linhas else None


def clientes() -> list[dict]:
    return _ler("SELECT * FROM clientes ORDER BY criado DESC")


def pagar_simulado(cid: str, plano: dict, chave: str, agora: Optional[float] = None) -> dict:
    """Pagamento SIMULADO de um período do plano: grava o pagamento e concede a franquia do período. Repetir com a
    mesma chave devolve o mesmo pagamento (nada é concedido duas vezes). Um período novo começa quando o atual
    termina (renovação), ou agora se não houver período ativo."""
    with transacao() as con:
        return registrar_pagamento(con, cid, plano, chave, simulado=True, estado="aprovado_simulado", agora=agora)


def registrar_pagamento(con: sqlite3.Connection, cid: str, plano: dict, chave: str, simulado: bool, estado: str,
                        agora: Optional[float] = None, valor_centavos: Optional[int] = None) -> dict:
    """Grava o pagamento e abre o período do plano, dentro da transação `con`, uma vez por `chave`. Usado pelo
    pagamento simulado e pelo webhook do provedor de pagamento (pagamentos.py) — nunca por algo que o navegador diga."""
    agora_i = _agora(agora)
    chave = str(chave or "").strip()[:80]
    if not chave:
        raise Recusa(400, "Pedido sem identificação. Recarregue a página e tente de novo.")
    if not con.execute("SELECT 1 FROM clientes WHERE id = ?", (cid,)).fetchone():
        raise Recusa(404, "Cliente não encontrado.")
    ja = con.execute("SELECT * FROM pagamentos WHERE chave = ?", (chave,)).fetchone()
    if ja:
        if ja["cliente"] != cid:
            raise Recusa(409, "Este pedido de pagamento pertence a outra conta.")
        return {**dict(ja), "repetido": True}
    pid = uuid.uuid4().hex
    valor = int(plano["preco_centavos"] if valor_centavos is None else valor_centavos)
    con.execute("INSERT INTO pagamentos (id, cliente, plano, valor_centavos, moeda, simulado, estado, chave, criado) "
                "VALUES (?, ?, ?, ?, 'BRL', ?, ?, ?, ?)",
                (pid, cid, plano["id"], valor, 1 if simulado else 0, estado, chave, agora_i))
    ultimo = con.execute("SELECT MAX(fim) AS fim FROM periodos WHERE cliente = ?", (cid,)).fetchone()["fim"]
    inicio = max(agora_i, int(ultimo or 0))
    con.execute("INSERT INTO periodos (id, cliente, plano, pagamento, inicio, fim, videos, orcamento_video_micro, "
                "criado) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (uuid.uuid4().hex, cid, plano["id"], pid, inicio, inicio + PERIODO_S, int(plano["videos_mes"]),
                 int(plano["orcamento_video_micro"]), agora_i))
    return {**dict(con.execute("SELECT * FROM pagamentos WHERE id = ?", (pid,)).fetchone()), "repetido": False}


def encerrar_periodo(con: sqlite3.Connection, pagamento: str, estado: str, agora: Optional[float] = None) -> bool:
    """Estorno ou contestação de um pagamento real: o período dele termina agora (o que já foi entregue fica; nada
    novo começa) e o pagamento muda de estado. Devolve se havia período a encerrar."""
    agora_i = _agora(agora)
    con.execute("UPDATE pagamentos SET estado = ? WHERE id = ?", (estado, pagamento))
    cur = con.execute("UPDATE periodos SET fim = ? WHERE pagamento = ? AND fim > ?", (agora_i, pagamento, agora_i))
    return cur.rowcount > 0


def conceder_videos(cid: str, plano: dict, videos: int, chave: str, motivo: str,
                    agora: Optional[float] = None) -> dict:
    """Concede `videos` a mais no período ativo do cliente (ou abre um período sem cobrança, se não houver), numa só
    transação e uma vez por `chave`. Só para o cliente interno do piloto do laboratório: cada rodada recebe exatamente
    os vídeos que vai pedir, então rodadas repetidas no mesmo mês não esgotam a franquia (antes: 4 vídeos por mês, e
    a terceira rodada era recusada). Nunca é usado para cliente pagante."""
    agora_i = _agora(agora)
    chave = str(chave or "").strip()[:80]
    if not chave or int(videos) <= 0:
        raise ValueError("concessão sem chave ou sem vídeos")
    with transacao() as con:
        c = con.execute("SELECT * FROM clientes WHERE id = ?", (cid,)).fetchone()
        if not c:
            raise Recusa(404, "Cliente não encontrado.")
        if c["simulado"]:
            raise Recusa(409, "Concessão só para o cliente interno do piloto.")
        ja = con.execute("SELECT * FROM concessoes WHERE chave = ?", (chave,)).fetchone()
        if ja:
            return {**dict(ja), "repetido": True}
        p = _periodo_ativo(con, cid, agora_i)
        if not p:
            pid = uuid.uuid4().hex
            con.execute("INSERT INTO pagamentos (id, cliente, plano, valor_centavos, moeda, simulado, estado, chave, "
                        "criado) VALUES (?, ?, ?, 0, 'BRL', 1, 'interno', ?, ?)",
                        (pid, cid, plano["id"], f"interno-{chave}", agora_i))
            per = uuid.uuid4().hex
            con.execute("INSERT INTO periodos (id, cliente, plano, pagamento, inicio, fim, videos, orcamento_video_micro, "
                        "criado) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)",
                        (per, cid, plano["id"], pid, agora_i, agora_i + PERIODO_S, int(plano["orcamento_video_micro"]),
                         agora_i))
            p = con.execute("SELECT * FROM periodos WHERE id = ?", (per,)).fetchone()
        elif int(plano["orcamento_video_micro"]) > p["orcamento_video_micro"]:
            con.execute("UPDATE periodos SET orcamento_video_micro = ? WHERE id = ?",
                        (int(plano["orcamento_video_micro"]), p["id"]))   # rodada 1080p: teto por vídeo maior
        con.execute("UPDATE periodos SET videos = videos + ? WHERE id = ?", (int(videos), p["id"]))
        cid_ = uuid.uuid4().hex
        con.execute("INSERT INTO concessoes (id, cliente, periodo, videos, chave, motivo, criado) VALUES "
                    "(?, ?, ?, ?, ?, ?, ?)", (cid_, cid, p["id"], int(videos), chave, str(motivo)[:200], agora_i))
        return {**dict(con.execute("SELECT * FROM concessoes WHERE id = ?", (cid_,)).fetchone()), "repetido": False}


def _periodo_ativo(con: sqlite3.Connection, cid: str, agora: int) -> Optional[sqlite3.Row]:
    return con.execute("SELECT * FROM periodos WHERE cliente = ? AND inicio <= ? AND fim > ? ORDER BY inicio DESC "
                       "LIMIT 1", (cid, agora, agora)).fetchone()


def _uso(con: sqlite3.Connection, periodo: str) -> dict:
    linhas = con.execute("SELECT estado, COUNT(*) AS n FROM pedidos WHERE periodo = ? GROUP BY estado",
                         (periodo,)).fetchall()
    por = {r["estado"]: r["n"] for r in linhas}
    return {"entregues": por.get("entregue", 0), "reservados": por.get("reservado", 0)}


def resumo_cliente(cid: str, agora: Optional[float] = None) -> dict:
    """O que o cliente vê: plano, vídeos do mês e validade. Nada de custo interno nem provedor."""
    agora_i = _agora(agora)
    c = cliente(cid)
    if not c:
        raise Recusa(404, "Cliente não encontrado.")
    con = _abrir()
    try:
        p = _periodo_ativo(con, cid, agora_i)
        uso = _uso(con, p["id"]) if p else {"entregues": 0, "reservados": 0}
        proximo = con.execute("SELECT * FROM periodos WHERE cliente = ? AND inicio > ? ORDER BY inicio LIMIT 1",
                              (cid, agora_i)).fetchone()
    finally:
        con.close()
    out = {"cliente": {"id": c["id"], "nome": c["nome"], "simulado": bool(c["simulado"])}, "plano": None,
           "videos_total": 0, "videos_usados": 0, "videos_em_producao": 0, "videos_restantes": 0, "periodo_fim": None,
           "renovacao_paga": bool(proximo)}
    if p:
        out.update(plano=p["plano"], videos_total=p["videos"], videos_usados=uso["entregues"],
                   videos_em_producao=uso["reservados"],
                   videos_restantes=max(0, p["videos"] - uso["entregues"] - uso["reservados"]), periodo_fim=p["fim"])
    return out


# ── pedidos (um anúncio) ──────────────────────────────────────────────────────────────────
def _comprometido_real(con: sqlite3.Connection, agora: int) -> int:
    """Gasto real do mês + o que ainda está reservado para pedidos reais em produção (sem contar duas vezes)."""
    inicio = _mes(agora)
    gasto = con.execute("SELECT COALESCE(SUM(usd_micro), 0) AS s FROM gastos WHERE simulado = 0 AND criado >= ?",
                        (inicio,)).fetchone()["s"]
    abertos = con.execute(
        "SELECT p.orcamento_micro AS o, COALESCE((SELECT SUM(g.usd_micro) FROM gastos g WHERE g.pedido = p.id), 0) AS g "
        "FROM pedidos p WHERE p.estado = 'reservado' AND p.simulado = 0").fetchall()
    return int(gasto) + sum(max(0, r["o"] - r["g"]) for r in abertos)


def reservar_pedido(cid: str, video: str, chave: str, orcamento_micro: int, simulado: bool,
                    configuracao: str = "", agora: Optional[float] = None) -> dict:
    """Reserva um vídeo da franquia e o orçamento de produção, numa só transação. Repetir a chave devolve o mesmo
    pedido (clique duplo, recarga da página). Recusa com mensagem simples quando não há plano, vídeos ou orçamento."""
    agora_i = _agora(agora)
    chave = str(chave or "").strip()[:80]
    if not chave:
        raise Recusa(400, "Pedido sem identificação. Recarregue a página e tente de novo.")
    if orcamento_micro < 0:
        raise ValueError("orçamento negativo")
    with transacao() as con:
        ja = con.execute("SELECT * FROM pedidos WHERE chave = ?", (chave,)).fetchone()
        if ja:
            if ja["cliente"] != cid or ja["video"] != video:
                raise Recusa(409, "Este pedido pertence a outro vídeo.")
            return {**dict(ja), "repetido": True}
        p = _periodo_ativo(con, cid, agora_i)
        if not p:
            raise Recusa(402, "Você ainda não tem um plano ativo. Escolha um plano em Configurações.", "sem período ativo")
        uso = _uso(con, p["id"])
        if uso["entregues"] + uso["reservados"] >= p["videos"]:
            raise Recusa(402, "Os vídeos do seu plano neste mês acabaram. Eles renovam no próximo período.",
                         "franquia esgotada")
        if con.execute("SELECT 1 FROM pedidos WHERE video = ? AND estado = 'reservado'", (video,)).fetchone():
            raise Recusa(409, "Este vídeo já está sendo criado. Aguarde terminar.", "pedido em andamento")
        if orcamento_micro > p["orcamento_video_micro"]:
            raise Recusa(503, "Não conseguimos criar este vídeo com a qualidade do seu plano agora. Tente mais tarde.",
                         f"custo previsto {micro_em_usd(orcamento_micro)} acima do teto por vídeo do plano "
                         f"{micro_em_usd(p['orcamento_video_micro'])}")
        if not simulado and _comprometido_real(con, agora_i) + orcamento_micro > teto_mensal_micro():
            raise Recusa(503, "Não conseguimos criar vídeos agora. Seu vídeo e seu plano estão guardados; tente mais "
                         "tarde.", "teto mensal de gasto real do serviço atingido (ou não definido)")
        pid = uuid.uuid4().hex
        con.execute("INSERT INTO pedidos (id, cliente, periodo, video, chave, estado, orcamento_micro, simulado, "
                    "configuracao, criado, atualizado) VALUES (?, ?, ?, ?, ?, 'reservado', ?, ?, ?, ?, ?)",
                    (pid, cid, p["id"], video, chave, int(orcamento_micro), int(simulado), configuracao[:2000],
                     agora_i, agora_i))
        return {**dict(con.execute("SELECT * FROM pedidos WHERE id = ?", (pid,)).fetchone()), "repetido": False}


def pedidos_em_andamento(cid: str) -> int:
    """Pedidos do cliente reservados agora (na fila ou produzindo): o limite por cliente vem do razão, não da memória."""
    return int(_ler("SELECT COUNT(*) AS n FROM pedidos WHERE cliente = ? AND estado = 'reservado'", (cid,))[0]["n"])


def pedido_por_chave(chave: str) -> Optional[dict]:
    linhas = _ler("SELECT * FROM pedidos WHERE chave = ?", (str(chave or ""),))
    return linhas[0] if linhas else None


def pedido(pid: str) -> Optional[dict]:
    linhas = _ler("SELECT * FROM pedidos WHERE id = ?", (str(pid or ""),))
    return linhas[0] if linhas else None


def gasto_do_pedido(pid: str) -> int:
    return int(_ler("SELECT COALESCE(SUM(usd_micro), 0) AS s FROM gastos WHERE pedido = ?", (pid,))[0]["s"])


AUTORIZACAO = "autorizacao"           # "provedor" das reservas de chamada (pendências internas, sem id remoto)


def autorizar_gasto(pid: str, usd_micro_previsto: int, agora: Optional[float] = None) -> str:
    """Antes de cada chamada paga: o pedido precisa estar em produção e o gasto previsto caber no orçamento reservado.
    A autorização RESERVA o valor na mesma transação (uma pendência interna): chamadas simultâneas do mesmo pedido
    (cenas em paralelo) não passam todas pela mesma folga. Devolve o identificador da reserva, que sai quando o gasto
    é registrado (`registrar_gasto`), quando o provedor aceita o pedido (`abrir_pendencia`, que passa a valer no
    lugar dela) ou quando a chamada termina sem envio (`liberar_autorizacao`). Se o processo cair no meio, a reserva
    fica aberta e continua contando: falha fechada até alguém conferir o consumo."""
    with transacao() as con:
        p = con.execute("SELECT * FROM pedidos WHERE id = ?", (pid,)).fetchone()
        if not p or p["estado"] != "reservado":
            raise Recusa(409, "Este vídeo não está mais em produção.", "pedido não está reservado")
        gasto = con.execute("SELECT COALESCE(SUM(usd_micro), 0) AS s FROM gastos WHERE pedido = ?",
                            (pid,)).fetchone()["s"]
        pendente = con.execute("SELECT COALESCE(SUM(estimado_micro), 0) AS s FROM pendencias WHERE pedido = ? AND "
                               "estado = 'aberta'", (pid,)).fetchone()["s"]
        if gasto + pendente + usd_micro_previsto > p["orcamento_micro"]:
            raise Recusa(503, "Não conseguimos terminar este vídeo dentro do orçamento agora. Nada além do previsto foi "
                         "gasto; tente mais tarde.", f"orçamento do pedido esgotado ({micro_em_usd(gasto + pendente)} "
                         f"de {micro_em_usd(p['orcamento_micro'])})")
        token = f"aut-{uuid.uuid4().hex}"
        con.execute("INSERT INTO pendencias (pedido, provedor, modelo, id_provedor, estimado_micro, estado, criado) "
                    "VALUES (?, ?, '', ?, ?, 'aberta', ?)", (pid, AUTORIZACAO, token, int(usd_micro_previsto),
                                                              _agora(agora)))
        return token


def _fechar_autorizacao(con: sqlite3.Connection, token: str, agora: Optional[float]) -> None:
    if token:
        con.execute("UPDATE pendencias SET estado = 'sem_custo', resolvido = ? WHERE provedor = ? AND id_provedor = ? "
                    "AND estado = 'aberta'", (_agora(agora), AUTORIZACAO, token))


def liberar_autorizacao(token: str, agora: Optional[float] = None) -> None:
    """A chamada terminou sem envio ao provedor (recusa, erro antes do envio) ou já foi contada: a reserva sai."""
    if token:
        with transacao() as con:
            _fechar_autorizacao(con, token, agora)


def registrar_gasto(pid: Optional[str], cid: Optional[str], etapa: str, provedor: str, modelo: str, usd_micro_: int,
                    origem: str, simulado: bool, id_provedor: str = "", obs: str = "",
                    agora: Optional[float] = None, autorizacao: str = "") -> None:
    """Gasto que já aconteceu (ou simulado): sempre registrado, mesmo acima do orçamento (marcado). `origem`:
    informado (o provedor disse quanto cobrou), tabela (preço publicado × unidades) ou simulado."""
    if origem not in ("informado", "tabela", "simulado"):
        raise ValueError("origem inválida")
    with transacao() as con:
        acima = 0
        if pid:
            p = con.execute("SELECT orcamento_micro FROM pedidos WHERE id = ?", (pid,)).fetchone()
            gasto = con.execute("SELECT COALESCE(SUM(usd_micro), 0) AS s FROM gastos WHERE pedido = ?",
                                (pid,)).fetchone()["s"]
            acima = int(bool(p) and gasto + usd_micro_ > p["orcamento_micro"])
        con.execute("INSERT INTO gastos (pedido, cliente, etapa, provedor, modelo, usd_micro, origem, simulado, "
                    "id_provedor, obs, acima_do_orcamento, criado) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (pid, cid, etapa, provedor, modelo, int(usd_micro_), origem, int(simulado), id_provedor[:120],
                     obs[:300], acima, _agora(agora)))
        if id_provedor:
            con.execute("UPDATE pendencias SET estado = 'resolvida', resolvido = ? WHERE provedor = ? AND "
                        "id_provedor = ? AND estado = 'aberta'", (_agora(agora), provedor, id_provedor))
        _fechar_autorizacao(con, autorizacao, agora)       # o gasto passa a contar no lugar da reserva


def abrir_pendencia(pid: Optional[str], provedor: str, modelo: str, id_provedor: str, estimado_micro: int,
                    agora: Optional[float] = None, autorizacao: str = "") -> None:
    """O provedor aceitou o pedido (pode cobrar), mas o resultado ainda não chegou. Substitui a reserva da
    autorização na mesma transação (nunca as duas contam ao mesmo tempo, nunca nenhuma)."""
    if not id_provedor:
        return
    with transacao() as con:
        con.execute("INSERT OR IGNORE INTO pendencias (pedido, provedor, modelo, id_provedor, estimado_micro, estado, "
                    "criado) VALUES (?, ?, ?, ?, ?, 'aberta', ?)",
                    (pid, provedor, modelo, id_provedor[:120], int(estimado_micro), _agora(agora)))
        _fechar_autorizacao(con, autorizacao, agora)


def encerrar_pendencia(provedor: str, id_provedor: str, estado: str = "sem_custo",
                       agora: Optional[float] = None) -> None:
    """O provedor encerrou com erro (sem resultado): a pendência sai das abertas."""
    if estado not in ("sem_custo", "resolvida"):
        raise ValueError("estado inválido")
    with transacao() as con:
        con.execute("UPDATE pendencias SET estado = ?, resolvido = ? WHERE provedor = ? AND id_provedor = ? AND "
                    "estado = 'aberta'", (estado, _agora(agora), provedor, id_provedor))


def concluir_pedido(pid: str, agora: Optional[float] = None) -> dict:
    """Anúncio entregue: o vídeo da franquia é consumido. Idempotente."""
    with transacao() as con:
        con.execute("UPDATE pedidos SET estado = 'entregue', atualizado = ? WHERE id = ? AND estado = 'reservado'",
                    (_agora(agora), pid))
        return dict(con.execute("SELECT * FROM pedidos WHERE id = ?", (pid,)).fetchone() or {})


def falhar_pedido(pid: str, motivo: str, agora: Optional[float] = None) -> dict:
    """Não deu para entregar o prometido: o vídeo volta para a franquia; o gasto real continua registrado."""
    with transacao() as con:
        con.execute("UPDATE pedidos SET estado = 'falhou', motivo = ?, atualizado = ? WHERE id = ? AND "
                    "estado = 'reservado'", (str(motivo or "")[:300], _agora(agora), pid))
        return dict(con.execute("SELECT * FROM pedidos WHERE id = ?", (pid,)).fetchone() or {})


def pedidos_do_cliente(cid: str) -> list[dict]:
    return _ler("SELECT * FROM pedidos WHERE cliente = ? ORDER BY criado DESC", (cid,))


def gastos_do_pedido(pid: str) -> list[dict]:
    return _ler("SELECT * FROM gastos WHERE pedido = ? ORDER BY id", (pid,))


# ── saldo do provedor (só leitura) ────────────────────────────────────────────────────────
def registrar_saldo(provedor: str, valor: str, unidade: str, fonte: str, agora: Optional[float] = None) -> None:
    with transacao() as con:
        con.execute("INSERT INTO saldos_provedor (provedor, valor, unidade, fonte, lido) VALUES (?, ?, ?, ?, ?)",
                    (provedor, str(valor), unidade, fonte, _agora(agora)))


def ultimo_saldo(provedor: str) -> Optional[dict]:
    linhas = _ler("SELECT * FROM saldos_provedor WHERE provedor = ? ORDER BY lido DESC, id DESC LIMIT 1", (provedor,))
    return linhas[0] if linhas else None


# ── painel do dono ────────────────────────────────────────────────────────────────────────
def painel(agora: Optional[float] = None) -> dict:
    """Tudo o que o laboratório mostra: receita simulada, franquias, pedidos, gasto simulado e real separados,
    pendências e o teto mensal."""
    agora_i = _agora(agora)
    con = _abrir()
    try:
        receita = con.execute("SELECT COALESCE(SUM(valor_centavos), 0) AS s, COUNT(*) AS n FROM pagamentos").fetchone()
        gastos = {bool(r["simulado"]): {"usd_micro": r["s"], "chamadas": r["n"]} for r in con.execute(
            "SELECT simulado, COALESCE(SUM(usd_micro), 0) AS s, COUNT(*) AS n FROM gastos GROUP BY simulado")}
        pend = [dict(r) for r in con.execute("SELECT * FROM pendencias WHERE estado = 'aberta' ORDER BY criado")]
        comprometido = _comprometido_real(con, agora_i)
        lista = []
        for c in con.execute("SELECT * FROM clientes ORDER BY criado DESC"):
            p = _periodo_ativo(con, c["id"], agora_i)
            uso = _uso(con, p["id"]) if p else {"entregues": 0, "reservados": 0}
            g = con.execute("SELECT simulado, COALESCE(SUM(usd_micro), 0) AS s FROM gastos WHERE cliente = ? "
                            "GROUP BY simulado", (c["id"],)).fetchall()
            gs = {bool(r["simulado"]): r["s"] for r in g}
            reservado = con.execute(
                "SELECT COALESCE(SUM(MAX(0, p.orcamento_micro - COALESCE((SELECT SUM(g.usd_micro) FROM gastos g "
                "WHERE g.pedido = p.id), 0))), 0) AS s FROM pedidos p WHERE p.cliente = ? AND p.estado = 'reservado'",
                (c["id"],)).fetchone()["s"]
            pagos = con.execute("SELECT COALESCE(SUM(valor_centavos), 0) AS s FROM pagamentos WHERE cliente = ?",
                                (c["id"],)).fetchone()["s"]
            lista.append({"id": c["id"], "nome": c["nome"], "simulado": bool(c["simulado"]),
                          "plano": p["plano"] if p else None, "videos_total": p["videos"] if p else 0,
                          "videos_usados": uso["entregues"], "videos_em_producao": uso["reservados"],
                          "videos_restantes": max(0, p["videos"] - uso["entregues"] - uso["reservados"]) if p else 0,
                          "periodo_fim": p["fim"] if p else None, "pago_centavos": pagos,
                          "reservado_micro": reservado, "gasto_simulado_micro": gs.get(True, 0),
                          "gasto_real_micro": gs.get(False, 0)})
        pedidos_ = []
        for r in con.execute("SELECT p.*, c.nome AS cliente_nome FROM pedidos p JOIN clientes c ON c.id = p.cliente "
                             "ORDER BY p.criado DESC LIMIT 100"):
            d = dict(r)
            d["gastos"] = [dict(x) for x in con.execute("SELECT etapa, provedor, modelo, usd_micro, origem, simulado, "
                                                       "id_provedor, obs, acima_do_orcamento, criado FROM gastos WHERE "
                                                       "pedido = ? ORDER BY id", (r["id"],))]
            d["gasto_micro"] = sum(x["usd_micro"] for x in d["gastos"])
            pedidos_.append(d)
    finally:
        con.close()
    return {"receita_simulada_centavos": receita["s"], "pagamentos": receita["n"],
            "gasto_simulado_micro": gastos.get(True, {}).get("usd_micro", 0),
            "gasto_real_micro": gastos.get(False, {}).get("usd_micro", 0),
            "teto_mensal_micro": teto_mensal_micro(), "comprometido_real_micro": comprometido,
            "pendencias": pend, "clientes": lista, "pedidos": pedidos_}
