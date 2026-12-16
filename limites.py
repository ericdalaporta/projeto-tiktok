"""Limite de requisições da área do cliente (Missão 8): janela deslizante em memória, por cliente e por endereço.

Cada grupo tem duas regras, `n/segundos`: uma por cliente (o cookie de sessão) e outra por endereço (vários clientes
atrás do mesmo endereço contam juntos; quem troca de cookie para escapar do limite por cliente esbarra nele). Tudo é
configurável por variável de ambiente, sem reiniciar código:

    LIMITE_<GRUPO>_CLIENTE=n/segundos     ex.: LIMITE_ENVIO_CLIENTE=30/600
    LIMITE_<GRUPO>_IP=n/segundos          "0" desliga aquela regra
    LIMITES=0                             desliga todos (só para desenvolvimento local)

O endereço é `request.client.host`, nunca um cabeçalho que o navegador possa escrever (X-Forwarded-For, X-Real-IP):
atrás de um proxy, quem troca o endereço pelo do visitante é o uvicorn, e só para o proxy de confiança listado em
--forwarded-allow-ips (no Dockerfile, 127.0.0.1). Memória limitada: chaves velhas saem quando o mapa cresce.

Processo único (como o app roda hoje). Com vários processos, cada um contaria sozinho: aí o limite vai para o proxy."""
from __future__ import annotations

import collections
import hashlib
import math
import os
import threading
import time
from typing import Optional

from fastapi import Request

# grupo: (cliente, endereço) — padrões pensados para uma pessoa real com folga, e para frear robôs
PADRAO: dict[str, tuple[str, str]] = {
    "conta": ("0", "30/600"),               # contas novas (primeira visita sem cookie): só por endereço
    "envio": ("30/600", "120/600"),         # fotos enviadas
    "producao": ("10/600", "40/600"),       # pedidos de vídeo e "tentar de novo"
    "assinatura": ("10/600", "30/600"),     # assinar ou trocar de plano
    "rascunho": ("60/600", "240/600"),      # salvar ou atualizar rascunhos
    "plano": ("60/600", "240/600"),         # planejar, editar ou mudar publicações planejadas
    "importar": ("20/600", "60/600"),       # importar produto por link (cada um busca uma página de fora)
}
MENSAGEM = "Muitos pedidos em pouco tempo. Espere {s} segundos e tente de novo."
MAX_CHAVES = 50_000

_trava = threading.Lock()
_filas: dict[str, collections.deque] = {}


class Excedido(Exception):
    def __init__(self, espera: int):
        super().__init__(MENSAGEM.format(s=espera))
        self.espera = espera
        self.mensagem = MENSAGEM.format(s=espera)


def _regra(texto: str) -> Optional[tuple[int, int]]:
    try:
        n, s = (int(x) for x in str(texto).strip().split("/"))
    except (ValueError, TypeError):
        return None
    return (n, s) if n > 0 and s > 0 else None


def regras(grupo: str) -> tuple[Optional[tuple[int, int]], Optional[tuple[int, int]]]:
    """(por cliente, por endereço), lidas do ambiente a cada chamada (mudar a variável vale na hora em testes)."""
    cli, ip = PADRAO[grupo]
    nome = f"LIMITE_{grupo.upper()}"
    return _regra(os.environ.get(nome + "_CLIENTE", cli)), _regra(os.environ.get(nome + "_IP", ip))


def ativo() -> bool:
    return os.environ.get("LIMITES", "1") != "0"


def endereco(request: Request) -> str:
    return request.client.host if request.client else "desconhecido"


def _podar(agora: float) -> None:
    maior = max((r[1] for g in PADRAO for r in regras(g) if r), default=3600)
    for k in [k for k, f in _filas.items() if not f or agora - f[-1] > maior]:
        del _filas[k]


def _espera(fila: collections.deque, regra: tuple[int, int], agora: float) -> int:
    """0 se cabe mais um; senão, quantos segundos até liberar."""
    n, s = regra
    while fila and agora - fila[0] >= s:
        fila.popleft()
    return 0 if len(fila) < n else max(1, math.ceil(s - (agora - fila[0])))


def conferir(grupo: str, request: Request, cliente: str = "", agora: Optional[float] = None) -> None:
    """Conta uma tentativa do grupo; levanta Excedido (sem contar) se o cliente ou o endereço passou do limite."""
    if not ativo():
        return
    agora = time.time() if agora is None else agora
    por_cliente, por_ip = regras(grupo)
    chaves = []
    if por_cliente and cliente:   # o cookie nunca fica na memória em claro
        chaves.append((f"{grupo}:c:{hashlib.sha256(cliente.encode()).hexdigest()[:24]}", por_cliente))
    if por_ip:
        chaves.append((f"{grupo}:ip:{endereco(request)}", por_ip))
    with _trava:
        if len(_filas) > MAX_CHAVES:
            _podar(agora)
        filas = [(_filas.setdefault(k, collections.deque()), r) for k, r in chaves]
        espera = max((_espera(f, r, agora) for f, r in filas), default=0)
        if espera:
            raise Excedido(espera)
        for f, _ in filas:
            f.append(agora)


def zerar() -> None:
    """Esquece todas as contagens (testes)."""
    with _trava:
        _filas.clear()
