"""Créditos de geração: cada conta (hoje, a sessão anônima do navegador; depois, o cliente) tem um saldo, e cada
chamada paga é descontada pelo custo real × margem comercial.

- Razão só de acréscimos (`creditos.jsonl`): saldo inicial, créditos adicionados, consumos (custo real da chamada em
  US$ e créditos cobrados), falhas (sem cobrança: os provedores não cobram geração que falha) e regenerações (cobradas,
  porque o provedor cobra).
- Antes de cada etapa paga, o teto da etapa é reservado; sem saldo para o teto, a etapa nem começa. O consumo real é
  cobrado ao fim de cada chamada e nunca deixa o saldo negativo; o que passar disso fica registrado como excedente.
- Créditos = custo US$ × COTACAO_USD_BRL × (1 + MARGEM) ÷ CREDITO_BRL, arredondado para cima POR CHAMADA; a reserva
  de uma etapa é a soma das mesmas unidades (créditos de cada chamada prevista), para nunca reservar menos do que o
  débito possível.
- Cada consumo registra o alvo (cena ou etapa), o custo estimado e o real, e o que passou da reserva ("alem_reserva").
- Razão ilegível (linha corrompida ou arquivo inacessível): nenhum gasto novo é reservado até a correção.
- O bloqueio por saldo vale no site (TSS_WEB=1). No app local o razão registra o consumo, sem bloquear."""

from __future__ import annotations

import json
import logging
import math
import os
import threading
import time
from pathlib import Path

import hospedagem
import ias
import library


def _num(nome: str, padrao: float) -> float:
    try:
        return max(0.0, float(os.environ.get(nome, padrao)))
    except ValueError:
        return padrao


CREDITO_BRL = _num("CREDITO_BRL", 0.01) or 0.01        # quanto vale 1 crédito para o cliente
MARGEM = _num("MARGEM", 1.5)                           # 1.5 = preço ao cliente é 2,5× o custo
INICIAIS = int(_num("CREDITOS_INICIAIS", 0))           # créditos de cada conta nova (demonstração)
# contas anônimas são de graça (outro navegador, outra conta): sem teto, os créditos de demonstração viram fonte de
# gasto sem limite. Passado o teto do dia, conta nova começa com zero (até existir cadastro com verificação)
INICIAIS_POR_DIA = int(_num("CREDITOS_INICIAIS_POR_DIA", 50))

_trava = threading.Lock()
_saldos: dict[str, int] = {}
_reservas: dict[str, list] = {}                        # reserva → [conta, créditos ainda reservados]
_carregado = False
_iniciais_dia: dict[str, int] = {}                     # dia (UTC) → contas que receberam créditos de demonstração
_ilegivel = ""                                         # motivo, se o razão não pôde ser lido por inteiro
log = logging.getLogger("open-higgsfield")


class SaldoInsuficiente(hospedagem.Recusado):
    def __init__(self, mensagem: str):
        super().__init__(402, mensagem)


def ativo() -> bool:
    return hospedagem.ATIVO


def _arquivo() -> Path:
    return library.data_dir() / "creditos.jsonl"


def de_usd(usd: float) -> int:
    return int(math.ceil(round(max(0.0, usd) * ias.COTACAO * (1 + MARGEM) / CREDITO_BRL, 6))) if usd > 0 else 0


def de_chamadas(custos_usd) -> int:
    """Créditos de várias chamadas, arredondadas uma a uma (como o débito)."""
    return sum(de_usd(u) for u in custos_usd)


def em_brl(creditos: int) -> float:
    return round(creditos * CREDITO_BRL, 2)


def _gravar(item: dict) -> None:
    item = {"t": int(time.time()), **item}
    _arquivo().parent.mkdir(parents=True, exist_ok=True)
    with _arquivo().open("a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")


def _ler() -> list[dict]:
    """As linhas do razão. Uma linha inválida não apaga o histórico: é pulada e o razão é marcado como ilegível."""
    global _ilegivel
    try:
        linhas = _arquivo().read_text("utf-8").splitlines()
    except FileNotFoundError:
        return []
    except OSError as exc:
        _ilegivel = f"não foi possível ler {_arquivo().name} ({exc})"
        log.error("créditos: %s", _ilegivel)
        return []
    out = []
    for n, x in enumerate(linhas, 1):
        if not x.strip():
            continue
        try:
            item = json.loads(x)
            if not isinstance(item, dict):
                raise ValueError
            out.append(item)
        except ValueError:
            _ilegivel = f"linha {n} de {_arquivo().name} está corrompida"
            log.error("créditos: %s; gastos bloqueados até a correção", _ilegivel)
    return out


def ilegivel() -> str:
    with _trava:
        _carregar()
    return _ilegivel


def _carregar() -> None:
    global _carregado
    if _carregado:
        return
    for it in _ler():
        if it.get("tipo") == "inicial" and int(it.get("creditos") or 0) > 0:
            dia = time.strftime("%Y-%m-%d", time.gmtime(it.get("t") or 0))
            _iniciais_dia[dia] = _iniciais_dia.get(dia, 0) + 1
        if it.get("tipo") in ("inicial", "adicionado", "consumo"):
            sinal = -1 if it["tipo"] == "consumo" else 1
            _saldos[it["conta"]] = _saldos.get(it["conta"], 0) + sinal * int(it.get("creditos") or 0)
    _carregado = True


def _conta(conta: str) -> None:
    if conta in _saldos:
        return
    if not INICIAIS:                    # nada a conceder: sem linha no razão para cada visitante
        _saldos[conta] = 0
        return
    dia = time.strftime("%Y-%m-%d", time.gmtime())
    if _iniciais_dia.get(dia, 0) >= INICIAIS_POR_DIA:
        _saldos[conta] = 0
        _gravar({"conta": conta, "tipo": "inicial", "creditos": 0, "obs": "teto diário de créditos de demonstração"})
        return
    _iniciais_dia[dia] = _iniciais_dia.get(dia, 0) + 1
    _saldos[conta] = INICIAIS
    _gravar({"conta": conta, "tipo": "inicial", "creditos": INICIAIS})


def saldo(conta: str) -> dict:
    with _trava:
        _carregar()
        _conta(conta)
        reservado = sum(r[1] for r in _reservas.values() if r[0] == conta)
        return {"saldo": _saldos[conta], "reservado": reservado, "disponivel": _saldos[conta] - reservado,
                "bloqueia": ativo(), "credito_brl": CREDITO_BRL}


def adicionar(conta: str, creditos: int, obs: str = "") -> dict:
    with _trava:
        _carregar()
        _conta(conta)
        _saldos[conta] += int(creditos)
        _gravar({"conta": conta, "tipo": "adicionado", "creditos": int(creditos), "obs": obs[:200]})
    return saldo(conta)


def reservar(conta: str, reserva: str, creditos: int) -> None:
    """Separa o teto de uma etapa paga. Sem saldo disponível, recusa antes de qualquer chamada."""
    with _trava:
        _carregar()
        _conta(conta)
        if _ilegivel and creditos > 0:
            raise hospedagem.Recusado(503, "O registro de créditos está ilegível; nenhum gasto novo até a correção.")
        livre = _saldos[conta] - sum(r[1] for k, r in _reservas.items() if r[0] == conta and k != reserva)
        if ativo() and creditos > livre:
            raise SaldoInsuficiente(f"Saldo insuficiente: esta etapa pode custar até {creditos} créditos e você tem "
                                    f"{max(0, livre)} disponíveis.")
        _reservas[reserva] = [conta, int(creditos)]


def cobrar(conta: str, reserva: str, usd: float, video: str, etapa: str, modelo: str, obs: str = "", *,
           alvo: str = "", estimado: float | None = None, id_provedor: str = "",
           informado: bool = False, promocional: bool = False) -> int:
    """Desconta o consumo de uma chamada concluída. Devolve os créditos internos cobrados.
    `alvo`: o que foi gerado (id da cena, "roteiro"...): a mesma etapa com o mesmo alvo de novo é uma regeneração."""
    c = de_usd(usd)
    with _trava:
        _carregar()
        _conta(conta)
        cobrado, excedente = c, 0
        if ativo() and c > max(0, _saldos[conta]):
            cobrado, excedente = max(0, _saldos[conta]), c - max(0, _saldos[conta])
        _saldos[conta] -= cobrado
        alem = 0
        if reserva in _reservas:
            alem = max(0, cobrado - _reservas[reserva][1])
            _reservas[reserva][1] = max(0, _reservas[reserva][1] - cobrado)
        extra = {"excedente": excedente} if excedente else {}
        if alem:
            extra["alem_reserva"] = alem
        if alvo:
            extra["alvo"] = alvo[:40]
        if estimado is not None:
            extra["estimado"] = round(float(estimado), 6)
        if id_provedor:
            extra["id_provedor"] = id_provedor[:120]
        _gravar({"conta": conta, "tipo": "consumo", "creditos": cobrado, "usd": round(usd, 6), "video": video,
                 "etapa": etapa, "modelo": modelo, "obs": obs[:200], "informado": informado,
                 "promocional": promocional, **extra})
    return cobrado


def falha(conta: str, video: str, etapa: str, modelo: str, mensagem: str, alvo: str = "") -> None:
    """Registra uma chamada que falhou (sem cobrança: o provedor não cobra a geração que falha)."""
    with _trava:
        _gravar({"conta": conta, "tipo": "falha", "creditos": 0, "usd": 0.0, "video": video, "etapa": etapa,
                 "modelo": modelo, "obs": mensagem[:200], **({"alvo": alvo[:40]} if alvo else {})})


def gasto_modelo(prefixo: str) -> float:
    """US$ já consumidos com os modelos cujo id começa por `prefixo` (ex.: "runware:"), em todas as contas."""
    with _trava:
        return round(sum(float(it.get("usd") or 0) for it in _ler()
                         if it.get("tipo") == "consumo" and str(it.get("modelo") or "").startswith(prefixo)), 6)


def liberar(reserva: str) -> None:
    with _trava:
        _reservas.pop(reserva, None)


def relatorio(limite: int = 50) -> list[dict]:
    """Consumo por projeto. O bônus declarado é um subconjunto, não uma despesa adicional."""
    por: dict[str, dict] = {}
    for it in _ler():
        if not it.get("video"):
            continue
        r = por.setdefault(it["video"], {"video": it["video"], "usd": 0.0, "creditos": 0, "chamadas": 0, "falhas": 0,
                                         "usd_estimado": 0.0, "usd_informado": 0.0, "usd_bonus": 0.0,
                                         "regeneracoes": 0, "alvos": {}, "modelos": set(), "t": it["t"]})
        r["t"] = max(r["t"], it["t"])
        if it["tipo"] == "falha":
            r["falhas"] += 1
            continue
        usd = float(it.get("usd") or 0)
        r["usd"] += usd
        r["usd_informado" if it.get("informado") else "usd_estimado"] += usd
        if it.get("promocional"):
            r["usd_bonus"] += usd
        r["creditos"] += int(it.get("creditos") or 0)
        r["chamadas"] += 1
        r["modelos"].add(it.get("modelo") or "")
        if it.get("alvo"):                      # sem alvo não dá para saber se é a mesma cena: não conta como regeneração
            chave = (it.get("etapa"), it["alvo"])
            r["alvos"][chave] = r["alvos"].get(chave, 0) + 1
    out = []
    for r in sorted(por.values(), key=lambda x: -x["t"])[:limite]:
        r["regeneracoes"] = sum(n - 1 for n in r.pop("alvos").values() if n > 1)
        r["modelos"] = sorted(m for m in r["modelos"] if m)
        r["usd"] = round(r["usd"], 5)
        r["brl"] = round(r["usd"] * ias.COTACAO, 3)
        out.append(r)
    return out
