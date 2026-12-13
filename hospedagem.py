"""Modo web hospedado (`TSS_WEB=1`): o TikTok Shop Studio num endereço público, sem instalação nem login.

- As chaves das IAs são do servidor (variáveis de ambiente, ou salvas pelo administrador na central de IAs) e nunca vão
  para o navegador. Visitantes não colam chaves.
- Cada navegador recebe uma sessão anônima (cookie aleatório de 128 bits, HttpOnly): só vê os próprios vídeos.
- Armazenamento temporário: vídeos e arquivos são apagados `TTL_HORAS` depois da última alteração.
- Controle de custos: teto por vídeo, por sessão por dia e do site por dia (em US$, estimado pelos preços das IAs),
  produções simultâneas limitadas e chamadas às IAs de texto e voz limitadas por hora.
- Só o aplicativo novo fica exposto: as ferramentas antigas (/studio) e as rotas que gastam sem controle não respondem.
- Administração (trocar chaves, modo e orçamento): quem souber o `ADMIN_TOKEN`."""

from __future__ import annotations

import collections
import contextvars
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

import library

ATIVO = os.environ.get("TSS_WEB") == "1"
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")


def _num(nome: str, padrao: float) -> float:
    try:
        return max(0.0, float(os.environ.get(nome, padrao)))
    except ValueError:
        return padrao


LIMITE_VIDEO = _num("LIMITE_VIDEO_USD", 2.0)
LIMITE_SESSAO = _num("LIMITE_SESSAO_DIA_USD", 4.0)
LIMITE_DIA = _num("LIMITE_DIA_USD", 20.0)
TTL_HORAS = _num("TTL_HORAS", 24)
MAX_VIDEOS = int(_num("MAX_VIDEOS_SESSAO", 10))
MAX_PRODUCOES = max(1, int(_num("MAX_PRODUCOES", 3)))
IA_POR_HORA = int(_num("IA_POR_HORA_SESSAO", 30))
MAX_UPLOAD = int(_num("MAX_UPLOAD_MB", 50) * 1024 * 1024)

COOKIE_SESSAO, COOKIE_ADMIN = "tss_sessao", "tss_admin"
sessao: contextvars.ContextVar[str] = contextvars.ContextVar("sessao", default="")
admin: contextvars.ContextVar[bool] = contextvars.ContextVar("admin", default=False)

if ATIVO and ADMIN_TOKEN and len(ADMIN_TOKEN) < 16:
    raise SystemExit("ADMIN_TOKEN precisa de pelo menos 16 caracteres.")


def brl(usd: float) -> str:
    return f"US$ {usd:.2f}".replace(".", ",")


class Recusado(Exception):
    def __init__(self, status: int, mensagem: str):
        super().__init__(mensagem)
        self.status, self.mensagem = status, mensagem


# ── o que fica exposto ───────────────────────────────────────────────────────────────────
_PUBLICO = re.compile(r"^(/|/criar|/videos|/video/[0-9a-f]{32}|/ias|/configuracoes|/saude|/app/[\w./-]+|"
                      r"/files/[0-9a-f]{32}\.\w{2,5}|/api/v/[\w./-]*)$")
_ADMIN = re.compile(r"^(GET /studio/api/hub|POST /studio/api/hub/(key|check)|DELETE /studio/api/hub/key/\w+)$")


def permitido(metodo: str, caminho: str) -> str:
    """"publico", "admin" ou "" (não existe no modo web)."""
    if _PUBLICO.match(caminho):
        return "publico"
    if _ADMIN.match(f"{metodo} {caminho}"):
        return "admin"
    return ""


def nova_sessao() -> str:
    return secrets.token_hex(16)


def sessao_valida(valor: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{32}", valor or ""))


def selo_admin() -> str:
    return hmac.new(ADMIN_TOKEN.encode(), b"tss-admin-v1", hashlib.sha256).hexdigest() if ADMIN_TOKEN else ""


def e_admin(cookie: str) -> bool:
    return bool(ADMIN_TOKEN) and hmac.compare_digest(cookie or "", selo_admin())


_tentativas: dict[str, collections.deque] = collections.defaultdict(collections.deque)


def conferir_token(token: str, origem: str) -> bool:
    """Compara o token do administrador, com no máximo 5 tentativas por minuto por endereço."""
    fila = _tentativas[origem]
    agora = time.time()
    while fila and agora - fila[0] > 60:
        fila.popleft()
    if len(fila) >= 5:
        raise Recusado(429, "Muitas tentativas. Espere um minuto.")
    fila.append(agora)
    return bool(ADMIN_TOKEN) and hmac.compare_digest(str(token or ""), ADMIN_TOKEN)


# ── chamadas às IAs de texto e voz ───────────────────────────────────────────────────────
_chamadas: dict[str, collections.deque] = collections.defaultdict(collections.deque)


def contar_chamada(sid: str) -> None:
    if not ATIVO or not sid:
        return
    fila = _chamadas[sid]
    agora = time.time()
    while fila and agora - fila[0] > 3600:
        fila.popleft()
    if len(fila) >= IA_POR_HORA:
        raise Recusado(429, "Você fez muitos pedidos nesta hora. Espere um pouco e tente de novo.")
    fila.append(agora)


# ── gastos ───────────────────────────────────────────────────────────────────────────────
_trava = threading.Lock()
_reservas: dict[str, tuple[str, float]] = {}       # produção → (sessão, US$ reservado)


def _arquivo_gastos() -> Path:
    return library.DATA / "gastos.json"


def _dia() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _ler() -> dict:
    try:
        data = json.loads(_arquivo_gastos().read_text("utf-8"))
    except (OSError, ValueError):
        data = {}
    if data.get("dia") != _dia():
        data = {"dia": _dia(), "total": 0.0, "sessoes": {}}
    return data


def gastos(sid: str) -> dict:
    with _trava:
        data = _ler()
    return {"sessao": round(data["sessoes"].get(sid, 0.0), 4), "site": round(data["total"], 4)}


def registrar(sid: str, usd: float) -> None:
    """Soma um gasto já feito (estimado pelo preço da IA) ao dia da sessão e do site."""
    if not ATIVO or usd <= 0:
        return
    with _trava:
        data = _ler()
        data["total"] = round(data["total"] + usd, 4)
        data["sessoes"][sid] = round(data["sessoes"].get(sid, 0.0) + usd, 4)
        tmp = _arquivo_gastos().with_suffix(".tmp")
        tmp.write_text(json.dumps(data), "utf-8")
        tmp.replace(_arquivo_gastos())


def reservar(producao: str, sid: str, gasto_do_video: float, usd: float) -> None:
    """Antes de uma produção paga: recusa se ela passaria de algum teto; senão reserva o valor até ela terminar."""
    if not ATIVO:
        return
    with _trava:
        if gasto_do_video + usd > LIMITE_VIDEO + 1e-6:
            raise Recusado(429, f"Este vídeo passaria do limite de {brl(LIMITE_VIDEO)} por vídeo "
                                f"(estimado: {brl(gasto_do_video + usd)}).")
        if sum(1 for p in _reservas.values() if p[1] > 0) >= MAX_PRODUCOES and usd > 0:
            raise Recusado(429, "Muitos vídeos sendo produzidos agora. Tente de novo em alguns minutos.")
        data = _ler()
        da_sessao = data["sessoes"].get(sid, 0.0) + sum(u for s, u in _reservas.values() if s == sid)
        if da_sessao + usd > LIMITE_SESSAO + 1e-6:
            raise Recusado(429, f"Você atingiu o limite de produção de hoje ({brl(LIMITE_SESSAO)}). Volte amanhã.")
        if data["total"] + sum(u for _, u in _reservas.values()) + usd > LIMITE_DIA + 1e-6:
            raise Recusado(429, "O limite de produção do site por hoje foi atingido. Tente amanhã.")
        _reservas[producao] = (sid, usd)


def liberar(producao: str) -> None:
    with _trava:
        _reservas.pop(producao, None)


# ── limpeza ──────────────────────────────────────────────────────────────────────────────
_ARQ = re.compile(r"/files/([0-9a-f]{32}\.\w{2,5})")


def arquivos_de(texto: str) -> set[str]:
    return set(_ARQ.findall(texto))


def limpar(pasta_videos: Path, rodando: set[str]) -> int:
    """Apaga vídeos parados há mais de TTL_HORAS e os arquivos que nenhum vídeo usa mais."""
    if not ATIVO:
        return 0
    limite = time.time() - TTL_HORAS * 3600
    usados: set[str] = set()
    apagados = 0
    for f in pasta_videos.glob("*.json"):
        try:
            texto = f.read_text("utf-8")
            atualizado = json.loads(texto).get("atualizado") or f.stat().st_mtime
        except (OSError, ValueError):
            continue
        if f.stem not in rodando and atualizado < limite:
            f.unlink(missing_ok=True)
            apagados += 1
        else:
            usados |= arquivos_de(texto)
    for f in library.FILES.iterdir():          # arquivo que nenhum vídeo usa (de um vídeo apagado, intermediário ou
        try:                                    # envio abandonado), parado há mais de uma hora
            if f.name not in usados and f.stat().st_mtime < time.time() - 3600:
                f.unlink(missing_ok=True)
        except OSError:
            continue
    return apagados
