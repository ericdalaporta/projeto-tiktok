"""Créditos de geração: cada conta (hoje, a sessão anônima do navegador; depois, o cliente) tem um saldo, e cada
chamada paga é descontada pelo custo real × margem comercial.

- Razão só de acréscimos (`creditos.jsonl`): saldo inicial, créditos adicionados, consumos (custo real da chamada em
  US$ e créditos cobrados), falhas (sem cobrança: os provedores não cobram geração que falha) e regenerações (cobradas,
  porque o provedor cobra).
- Antes de cada etapa paga, o teto da etapa é reservado; sem saldo para o teto, a etapa nem começa. O consumo real é
  cobrado ao fim de cada chamada e nunca deixa o saldo negativo; o que passar disso fica registrado como excedente.
- Créditos = custo US$ × COTACAO_USD_BRL × (1 + MARGEM) ÷ CREDITO_BRL, arredondado para cima.
- O bloqueio por saldo vale no site (TSS_WEB=1). No app local o razão registra o consumo, sem bloquear."""

from __future__ import annotations

import json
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

_trava = threading.Lock()
_saldos: dict[str, int] = {}
_reservas: dict[str, list] = {}                        # reserva → [conta, créditos ainda reservados]
_carregado = False


class SaldoInsuficiente(hospedagem.Recusado):
    def __init__(self, mensagem: str):
        super().__init__(402, mensagem)


def ativo() -> bool:
    return hospedagem.ATIVO


def _arquivo() -> Path:
    return library.data_dir() / "creditos.jsonl"


def de_usd(usd: float) -> int:
    return int(math.ceil(round(max(0.0, usd) * ias.COTACAO * (1 + MARGEM) / CREDITO_BRL, 6))) if usd > 0 else 0


def em_brl(creditos: int) -> float:
    return round(creditos * CREDITO_BRL, 2)


def _gravar(item: dict) -> None:
    item = {"t": int(time.time()), **item}
    _arquivo().parent.mkdir(parents=True, exist_ok=True)
    with _arquivo().open("a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")


def _ler() -> list[dict]:
    try:
        return [json.loads(x) for x in _arquivo().read_text("utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return []


def _carregar() -> None:
    global _carregado
    if _carregado:
        return
    for it in _ler():
        if it.get("tipo") in ("inicial", "adicionado", "consumo"):
            sinal = -1 if it["tipo"] == "consumo" else 1
            _saldos[it["conta"]] = _saldos.get(it["conta"], 0) + sinal * int(it.get("creditos") or 0)
    _carregado = True


def _conta(conta: str) -> None:
    if conta not in _saldos:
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
        livre = _saldos[conta] - sum(r[1] for k, r in _reservas.items() if r[0] == conta and k != reserva)
        if ativo() and creditos > livre:
            raise SaldoInsuficiente(f"Saldo insuficiente: esta etapa pode custar até {creditos} créditos e você tem "
                                    f"{max(0, livre)} disponíveis.")
        _reservas[reserva] = [conta, int(creditos)]


def cobrar(conta: str, reserva: str, usd: float, video: str, etapa: str, modelo: str, obs: str = "") -> int:
    """Desconta o custo real de uma chamada concluída. Devolve os créditos cobrados."""
    c = de_usd(usd)
    with _trava:
        _carregar()
        _conta(conta)
        cobrado, excedente = c, 0
        if ativo() and c > max(0, _saldos[conta]):
            cobrado, excedente = max(0, _saldos[conta]), c - max(0, _saldos[conta])
        _saldos[conta] -= cobrado
        if reserva in _reservas:
            _reservas[reserva][1] = max(0, _reservas[reserva][1] - cobrado)
        _gravar({"conta": conta, "tipo": "consumo", "creditos": cobrado, "usd": round(usd, 6), "video": video,
                 "etapa": etapa, "modelo": modelo, "obs": obs[:200], **({"excedente": excedente} if excedente else {})})
    return cobrado


def falha(conta: str, video: str, etapa: str, modelo: str, mensagem: str) -> None:
    """Registra uma chamada que falhou (sem cobrança: o provedor não cobra a geração que falha)."""
    with _trava:
        _gravar({"conta": conta, "tipo": "falha", "creditos": 0, "usd": 0.0, "video": video, "etapa": etapa,
                 "modelo": modelo, "obs": mensagem[:200]})


def liberar(reserva: str) -> None:
    with _trava:
        _reservas.pop(reserva, None)


def relatorio(limite: int = 50) -> list[dict]:
    """Custo real por vídeo (para validar o custo médio): US$, R$, créditos, regenerações e falhas."""
    por: dict[str, dict] = {}
    for it in _ler():
        if not it.get("video"):
            continue
        r = por.setdefault(it["video"], {"video": it["video"], "usd": 0.0, "creditos": 0, "chamadas": 0, "falhas": 0,
                                         "regeneracoes": 0, "etapas": {}, "modelos": set(), "t": it["t"]})
        r["t"] = max(r["t"], it["t"])
        if it["tipo"] == "falha":
            r["falhas"] += 1
            continue
        r["usd"] += float(it.get("usd") or 0)
        r["creditos"] += int(it.get("creditos") or 0)
        r["chamadas"] += 1
        r["modelos"].add(it.get("modelo") or "")
        r["etapas"][it.get("etapa")] = r["etapas"].get(it.get("etapa"), 0) + 1
    out = []
    for r in sorted(por.values(), key=lambda x: -x["t"])[:limite]:
        r["regeneracoes"] = sum(n - 1 for n in r.pop("etapas").values() if n > 1)
        r["modelos"] = sorted(m for m in r["modelos"] if m)
        r["usd"] = round(r["usd"], 5)
        r["brl"] = round(r["usd"] * ias.COTACAO, 3)
        out.append(r)
    return out
