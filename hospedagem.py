"""Modo web hospedado (`TSS_WEB=1`): o TikTok Shop Studio num endereço público, sem instalação nem login.

- As chaves das IAs são do servidor (variáveis de ambiente, ou salvas pelo administrador na central de IAs) e nunca vão
  para o navegador. Visitantes não colam chaves.
- Cada navegador recebe uma sessão anônima (cookie aleatório de 128 bits, HttpOnly): só vê os próprios vídeos.
- Armazenamento temporário: vídeos e arquivos são apagados `TTL_HORAS` depois da última alteração.
- Controle de custos: cada sessão gasta só os próprios créditos (creditos.py); o site tem um teto diário em US$
  (LIMITE_DIA_USD), produções simultâneas limitadas (todas, inclusive as gratuitas e só de montagem) e chamadas às
  IAs limitadas por hora e por sessão.
- Arquivos: cada envio e cada arquivo gerado pertence à sessão que o criou; /files só entrega ao dono (outra sessão
  recebe 404 mesmo com a URL). Arquivos sem dono registrado são privados.
- Hosts: só os nomes em HOSTS_PERMITIDOS (além de localhost, para a verificação de saúde) são aceitos.
- Só o aplicativo novo fica exposto: as ferramentas antigas (/studio) e as rotas que gastam sem controle não respondem.
- Administração (trocar chaves, modo e orçamento): quem souber o `ADMIN_TOKEN`."""

from __future__ import annotations

import collections
import contextvars
import logging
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


LIMITE_DIA = _num("LIMITE_DIA_USD", 20.0)
TTL_HORAS = _num("TTL_HORAS", 24)
MAX_VIDEOS = int(_num("MAX_VIDEOS_SESSAO", 10))
MAX_PRODUCOES = max(1, int(_num("MAX_PRODUCOES", 3)))
IA_POR_HORA = int(_num("IA_POR_HORA_SESSAO", 30))
MAX_UPLOAD = int(_num("MAX_UPLOAD_MB", 50) * 1024 * 1024)
COTA_ENVIO = int(_num("COTA_ENVIO_MB_DIA", 300) * 1024 * 1024)    # soma dos envios de uma sessão em 24 h
ENVIOS_POR_HORA = int(_num("ENVIOS_POR_HORA", 30))
HOSTS = {h.strip().lower() for h in os.environ.get("HOSTS_PERMITIDOS", "").split(",") if h.strip()}
log = logging.getLogger("open-higgsfield")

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


_LOCAL = re.compile(r"(127\.0\.0\.1|localhost|\[::1\])(:\d+)?")


def host_permitido(host: str) -> bool:
    """Modo web: só os hosts de HOSTS_PERMITIDOS (sem a porta) e localhost (verificação de saúde do container)."""
    host = (host or "").strip().lower()
    if _LOCAL.fullmatch(host):
        return True
    nome = re.sub(r":\d+$", "", host)
    return nome in HOSTS


def nova_sessao() -> str:
    return secrets.token_hex(16)


def sessao_valida(valor: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{32}", valor or ""))


ADMIN_VALIDADE = 7 * 24 * 3600


def _assinatura(validade: int) -> str:
    return hmac.new(ADMIN_TOKEN.encode(), f"tss-admin-v2:{validade}".encode(), hashlib.sha256).hexdigest()


def selo_admin(agora: float | None = None) -> str:
    """Cookie de administrador com validade assinada: vale 7 dias, conferido no servidor (não só no navegador). Um
    cookie copiado deixa de valer sozinho; trocar o ADMIN_TOKEN invalida todos na hora."""
    if not ADMIN_TOKEN:
        return ""
    validade = int(agora if agora is not None else time.time()) + ADMIN_VALIDADE
    return f"{validade}.{_assinatura(validade)}"


def e_admin(cookie: str, agora: float | None = None) -> bool:
    if not ADMIN_TOKEN:
        return False
    validade, _, assinatura = (cookie or "").partition(".")
    if not validade.isdigit() or not assinatura:
        return False
    agora = agora if agora is not None else time.time()
    if not agora < int(validade) <= agora + ADMIN_VALIDADE + 60:
        return False
    return hmac.compare_digest(assinatura, _assinatura(int(validade)))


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


def contar_chamada(sid: str, n: int = 1) -> None:
    """Conta `n` chamadas às IAs (texto, voz e vídeo) da sessão na última hora; recusa sem contar se passar do limite."""
    if not ATIVO or not sid or n <= 0:
        return
    with _trava:
        fila = _chamadas[sid]
        agora = time.time()
        while fila and agora - fila[0] > 3600:
            fila.popleft()
        if len(fila) + n > IA_POR_HORA:
            raise Recusado(429, "Você fez muitos pedidos nesta hora. Espere um pouco e tente de novo.")
        fila.extend([agora] * n)


_envios: dict[str, collections.deque] = collections.defaultdict(collections.deque)


def contar_envio(sid: str, tamanho: int) -> None:
    """Limita quantos arquivos (por hora) e quantos bytes (em 24 h) cada sessão envia."""
    if not ATIVO:
        return
    with _trava:
        fila = _envios[sid]
        agora = time.time()
        while fila and agora - fila[0][0] > 86400:
            fila.popleft()
        if sum(1 for t, _ in fila if agora - t < 3600) >= ENVIOS_POR_HORA:
            raise Recusado(429, "Muitos envios nesta hora. Espere um pouco.")
        if sum(b for _, b in fila) + tamanho > COTA_ENVIO:
            raise Recusado(413, f"Você já enviou {COTA_ENVIO // 2**20} MB hoje. Tente amanhã.")
        fila.append((agora, tamanho))


# ── dono de cada arquivo ─────────────────────────────────────────────────────────────────
def _donos() -> Path:
    return library.DATA / "donos"


def _marcar_dono(nome: str) -> None:
    sid = sessao.get()
    if ATIVO and sid:
        _donos().mkdir(parents=True, exist_ok=True)
        (_donos() / nome).write_text(sid, "utf-8")


def dono_de(nome: str) -> str:
    nome = nome.rsplit("/", 1)[-1]
    if not library.FILE_NAME.match(nome):
        return ""
    try:
        return (_donos() / nome).read_text("utf-8").strip()
    except OSError:
        return ""


def pode_usar(url_ou_nome: str) -> bool:
    """Se a sessão atual pode ler ou usar este arquivo. Fora do modo web, sempre; no site, só o dono."""
    if not ATIVO:
        return True
    sid = sessao.get()
    return bool(sid) and hmac.compare_digest(dono_de(url_ou_nome), sid)


if ATIVO:
    library.save_hooks.append(_marcar_dono)


# ── gastos ───────────────────────────────────────────────────────────────────────────────
_trava = threading.Lock()
_reservas: dict[str, float] = {}       # produção → US$ reservado (toda produção ocupa uma vaga, mesmo sem custo)


class GastosIlegiveis(Exception):
    pass


def _arquivo_gastos() -> Path:
    return library.DATA / "gastos.json"


def _dia() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _ler() -> dict:
    """Os gastos do dia. Arquivo ausente = dia sem gastos; arquivo ilegível NÃO zera o total (GastosIlegiveis)."""
    try:
        texto = _arquivo_gastos().read_text("utf-8")
    except FileNotFoundError:
        texto = ""
    except OSError as exc:
        raise GastosIlegiveis(str(exc)) from None
    try:
        data = json.loads(texto) if texto.strip() else {}
        if not isinstance(data, dict) or (data and not isinstance(data.get("sessoes"), dict)):
            raise ValueError("formato")
    except ValueError:
        raise GastosIlegiveis("gastos.json corrompido") from None
    if data.get("dia") != _dia():
        data = {"dia": _dia(), "total": 0.0, "sessoes": {}}
    return data


def gastos(sid: str) -> dict:
    with _trava:
        try:
            data = _ler()
        except GastosIlegiveis:
            return {"sessao": None, "site": None, "erro": "registro de gastos ilegível"}
    return {"sessao": round(data["sessoes"].get(sid, 0.0), 6), "site": round(data["total"], 6)}


def registrar(sid: str, usd: float) -> None:
    """Soma um gasto já feito (estimado pelo preço da IA) ao dia da sessão e do site."""
    if not ATIVO or usd <= 0:
        return
    with _trava:
        try:
            data = _ler()
        except GastosIlegiveis:
            # não perde o arquivo nem o gasto: guarda o ilegível ao lado e bloqueia o resto do dia
            copia = _arquivo_gastos().with_name(f"gastos.ilegivel-{int(time.time())}.json")
            try:
                _arquivo_gastos().replace(copia)
            except OSError:
                pass
            log.error("gastos.json ilegível (copiado para %s): o site fica no teto diário até amanhã", copia.name)
            data = {"dia": _dia(), "total": LIMITE_DIA, "sessoes": {}, "ilegivel": copia.name}
        data["total"] = round(data["total"] + usd, 6)
        data["sessoes"][sid] = round(data["sessoes"].get(sid, 0.0) + usd, 6)
        tmp = _arquivo_gastos().with_suffix(".tmp")
        tmp.write_text(json.dumps(data), "utf-8")
        tmp.replace(_arquivo_gastos())


def reservar(producao: str, usd: float) -> None:
    """Antes de qualquer produção (paga ou não, inclusive recorte e montagem): recusa se já há produções demais ao
    mesmo tempo, se o site passaria do teto diário ou se o registro de gastos está ilegível."""
    if not ATIVO:
        return
    with _trava:
        if producao not in _reservas and len(_reservas) >= MAX_PRODUCOES:
            raise Recusado(429, "Muitos vídeos sendo produzidos agora. Tente de novo em alguns minutos.")
        try:
            gasto = _ler()["total"]
        except GastosIlegiveis:
            log.error("gastos.json ilegível: produções pagas bloqueadas até a correção")
            raise Recusado(503, "O controle de gastos do site está indisponível. Tente mais tarde.") from None
        outras = sum(u for k, u in _reservas.items() if k != producao)
        if usd > 0 and gasto + outras + usd > LIMITE_DIA + 1e-9:
            raise Recusado(429, "O limite de produção do site por hoje foi atingido. Tente amanhã.")
        _reservas[producao] = max(0.0, usd)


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
    if _donos().is_dir():                       # registro de dono de arquivo que já foi apagado
        for f in _donos().iterdir():
            if not (library.FILES / f.name).exists():
                f.unlink(missing_ok=True)
    return apagados
