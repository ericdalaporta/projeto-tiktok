"""As IAs do criador de vídeos e como o servidor escolhe entre elas (as chaves ficam só no servidor).

  - OpenRouter: lê o print do produto, escreve roteiro, gancho e as instruções de cada cena;
  - fal.ai, WaveSpeedAI e Runware (ou Magic Hour no modo gratuito): cenas curtas de vídeo a partir de uma imagem;
  - fal.ai: cena inicial (edição de imagem com o produto como referência) e narração (Gemini TTS ou ElevenLabs);
  - FFmpeg (no servidor): o resto do vídeo, com as fotos originais do produto em movimento, cortes, legendas e mixagem.

Estratégia híbrida: só poucas cenas são geradas por IA (o gancho e uma demonstração, com 3 a 4 segundos cada); as
outras usam a foto original do produto com zoom, panorâmica e cortes rápidos. Isso mantém a fidelidade ao produto e
deixa o custo por vídeo em centavos.

Cada modo (Gratuito, Econômico, Equilibrado, Premium) tem poucos modelos por finalidade, em ordem de preferência. O
primeiro que passa na verificação é usado: existe e está ativo (fal: API de modelos, com licença comercial; OpenRouter
e Runware: listas públicas), o fluxo consegue montar o pedido (fal: pelo esquema OpenAPI do modelo) e o preço é
conhecido. Preços de referência foram lidos na documentação de cada provedor na data CONFERIDO; quando o provedor
publica preço por API (fal com FAL_KEY, OpenRouter, Runware), o valor ao vivo prevalece, se vier na mesma unidade.

Orçamento: um modo com teto (Econômico: META_BRL por vídeo de 15 s) nunca troca o primeiro modelo de uma lista por um
substituto se a troca fizer o vídeo passar do teto; a finalidade fica indisponível em vez de encarecer.

Modo Gratuito: só usa uma opção com gratuidade comprovada pelo administrador. OpenRouter ":free" (não cobra);
Gemini TTS só com GEMINI_SEM_FATURAMENTO=1 (projeto do Google sem faturamento); Runware só com o bônus promocional
informado em RUNWARE_BONUS_USD e RUNWARE_SEM_RECARGA=1 (sem cartão nem recarga automática), até o bônus acabar;
Magic Hour gratuito só para teste pessoal no app local (MAGIC_HOUR_TESTE_PESSOAL=1): a licença gratuita não permite
uso comercial, e o vídeo sai marcado como "uso pessoal". Nada é trocado por um modelo pago."""

from __future__ import annotations

import asyncio
import json
import math
import os
import re
import threading
import time
from pathlib import Path
from typing import Optional

import httpx

import hosted
import hub
import keystore
import library
from common import key_source, seen_name
from providers import PROVIDERS, ProviderError

MODOS = {"gratuito": "Gratuito (teste)", "economico": "Econômico", "equilibrado": "Equilibrado", "premium": "Premium"}
FINALIDADES = {"texto": "Análise e roteiro", "quadro": "Cena inicial", "video": "Vídeo", "voz": "Narração"}
CENAS = {15: 3, 20: 4, 25: 5, 30: 5, 45: 7}   # cenas por duração do vídeo (20 e 25 s: planos Pro e Premium)
CONFERIDO = "13/12/2026"
COTACAO = float(os.environ.get("COTACAO_USD_BRL", "5.40"))     # R$ por US$ (ajuste no servidor)

# Plano híbrido por modo: quantas cenas usam vídeo de IA, segundos de cada clipe e quantas cenas iniciais editadas.
PLANO = {"gratuito": {"ia_max": 3, "clipe": 4.0, "quadros": 0},       # limitado também pelo bônus/créditos
         "economico": {"ia_max": 2, "clipe": 3.0, "quadros": 0},     # a foto original, sem imagem intermediária
         "equilibrado": {"ia_max": 3, "clipe": 4.0, "quadros": 2},
         "premium": {"ia_max": 7, "clipe": 6.0, "quadros": 7}}

# id → (provedor, rótulo, criador, finalidade, US$ por unidade na configuração do app, unidade, preço-base que o
#       provedor lista, configuração a que o preço se refere)
MODELOS = {
    # vídeo a partir de imagem
    "fal-ai/longcat-video/distilled/image-to-video/480p": ("fal", "LongCat Video 480p", "Meituan", "video", 0.005, "s", 0.005, "480p, 15 qps"),
    "fal-ai/longcat-video/distilled/image-to-video/720p": ("fal", "LongCat Video 720p", "Meituan", "video", 0.01, "s", 0.01, "720p, 30 qps"),
    "minimax/h3-lite/image-to-video": ("wavespeed", "MiniMax H3 Lite (WaveSpeed)", "MiniMax", "video", 0.025, "s", 0.025, "480p"),
    "minimax:h3@lite": ("runware", "MiniMax H3 Lite (Runware)", "MiniMax", "video", 0.025, "s", 0.025, "480p"),
    "minimax-h3": ("magichour", "MiniMax H3 (Magic Hour)", "MiniMax", "video", 0.0, "s", 0.0, "480p, 24 créditos Magic Hour/s"),
    "ltx-2.5": ("magichour", "LTX 2.5 (Magic Hour)", "Lightricks", "video", 0.0, "s", 0.0, "480p, 24 créditos Magic Hour/s"),
    "tbc/mischief-1/image-to-video": ("fal", "Mischief 1", "TBC", "video", 0.01, "s", 0.01, "720p"),
    "fal-ai/kling-video/v3/standard/image-to-video": ("fal", "Kling 3.0 Standard", "Kuaishou", "video", 0.084, "s", 0.14, "sem áudio"),
    "fal-ai/veo3.1/fast/image-to-video": ("fal", "Veo 3.1 Fast", "Google", "video", 0.10, "s", 0.15, "720p, sem áudio"),
    # cena inicial (edição de imagem com o produto como referência)
    "fal-ai/flux-2/flash/edit": ("fal", "FLUX.2 Flash Edit", "Black Forest Labs", "quadro", 0.01, "imagem", 0.005, "1 MP entrada + 1 MP saída"),
    "bytedance/seedream/v5/flash/edit": ("fal", "Seedream 5 Flash", "ByteDance", "quadro", 0.027, "imagem", 0.027, "por imagem"),
    "fal-ai/nano-banana-2/edit": ("fal", "Nano Banana 2", "Google", "quadro", 0.08, "imagem", 0.08, "1K, por imagem"),
    # narração
    "google/gemini-3.8-flash-lite-tts": ("fal", "Gemini 3.8 Flash Lite TTS", "Google", "voz", 0.03, "mil caracteres", 0.03, ""),
    "elevenlabs/tts/eleven-v4-turbo": ("fal", "ElevenLabs v4 Turbo", "ElevenLabs", "voz", 0.04, "mil caracteres", 0.04, ""),
    "elevenlabs/tts/eleven-v4": ("fal", "ElevenLabs v4", "ElevenLabs", "voz", 0.08, "mil caracteres", 0.08, ""),
    "fal-ai/elevenlabs/tts/turbo-v2.5": ("fal", "ElevenLabs Turbo v2.5", "ElevenLabs", "voz", 0.05, "mil caracteres", 0.05, ""),
    "fal-ai/elevenlabs/tts/multilingual-v2": ("fal", "ElevenLabs Multilingual v2", "ElevenLabs", "voz", 0.10,
                                              "mil caracteres", 0.10, ""),
    "fal-ai/elevenlabs/tts/eleven-v3": ("fal", "ElevenLabs v3", "ElevenLabs", "voz", 0.10, "mil caracteres", 0.10, ""),
    "gemini-tts": ("gemini", "Gemini 3.8 Flash-Lite TTS (API do Google)", "Google", "voz", 0.0, "mil caracteres", 0.0, "cota gratuita do Google AI Studio"),
    # leitura do produto e roteiro pela API direta do Google: outra cota gratuita, para quando a do OpenRouter acaba
    "gemini-texto": ("gemini", "Gemini 3.1 Flash Lite (API do Google)", "Google", "texto", 0.0, "chamada", 0.0, "cota gratuita do Google AI Studio"),
}
GEMINI_TEXTO = os.environ.get("GEMINI_TEXTO_MODEL") or "gemini-3.1-flash-lite"
# créditos da conta do provedor por segundo de vídeo (480p no plano Free): não viram US$, mas pedem confirmação
CREDITOS_EXTERNOS = {"magichour": (24, "créditos Magic Hour")}
# unidade em que cada preço de referência foi lido (o preço ao vivo só substitui o de referência na mesma unidade)
UNIDADE_REF = {"fal-ai/flux-2/flash/edit": "mp", "bytedance/seedream/v5/flash/edit": "imagem",
               "fal-ai/nano-banana-2/edit": "imagem"}
# OpenRouter (texto com visão): o preço vem da lista pública do OpenRouter, ao vivo; ":free" não cobra (com limites)
OPENROUTER = {
    "google/gemma-4-31b-it:free": ("Gemma 4 31B (grátis)", "Google"),
    "nvidia/nemotron-3.5-super-vl:free": ("Nemotron 3.5 Super VL (grátis)", "NVIDIA"),
    "google/gemini-3.1-flash-lite": ("Gemini 3.1 Flash Lite", "Google"),
    "google/gemini-3.8-flash": ("Gemini 3.8 Flash", "Google"),
    "anthropic/claude-sonnet-5.5": ("Claude Sonnet 5.5", "Anthropic"),
}
POR_MODO = {
    "gratuito": {"texto": ["google/gemma-4-31b-it:free", "nvidia/nemotron-3.5-super-vl:free", "gemini-texto"], "quadro": [],
                 "video": ["minimax:h3@lite", "minimax-h3", "ltx-2.5"], "voz": ["gemini-tts"]},
    "economico": {"texto": ["google/gemini-3.1-flash-lite", "google/gemini-3.8-flash"],
                  "quadro": [],                     # sem cena inicial criada: os clipes partem da foto original
                  "video": ["fal-ai/longcat-video/distilled/image-to-video/480p",
                            "fal-ai/longcat-video/distilled/image-to-video/720p", "minimax/h3-lite/image-to-video"],
                  "voz": ["google/gemini-3.8-flash-lite-tts", "elevenlabs/tts/eleven-v4-turbo", "gemini-tts"]},
    "equilibrado": {"texto": ["google/gemini-3.8-flash", "google/gemini-3.1-flash-lite"],
                    "quadro": ["bytedance/seedream/v5/flash/edit", "fal-ai/flux-2/flash/edit"],
                    "video": ["fal-ai/longcat-video/distilled/image-to-video/720p", "minimax/h3-lite/image-to-video",
                              "minimax:h3@lite"],
                    "voz": ["elevenlabs/tts/eleven-v4-turbo", "google/gemini-3.8-flash-lite-tts", "gemini-tts"]},
    "premium": {"texto": ["anthropic/claude-sonnet-5.5", "google/gemini-3.8-flash"],
                "quadro": ["fal-ai/nano-banana-2/edit", "bytedance/seedream/v5/flash/edit"],
                "video": ["fal-ai/kling-video/v3/standard/image-to-video", "fal-ai/veo3.1/fast/image-to-video"],
                "voz": ["elevenlabs/tts/eleven-v4", "elevenlabs/tts/eleven-v4-turbo", "gemini-tts"]},
}
# A narração não depende do provedor de vídeo: em todo modo, a última opção de voz é a API direta do Google (a mesma voz
# Gemini aprovada), que só fica ativa com a cota gratuita confirmada (GEMINI_SEM_FATURAMENTO=1). Assim a falta de uma
# chave opcional (ex.: FAL_KEY) não tira a narração do modo escolhido, e nunca cai num provedor pago sem aviso.
# esquemas dos provedores fora do fal (lidos na documentação de cada um em CONFERIDO)
DURACOES_FIXAS = {"wavespeed": list(range(4, 16)), "runware": list(range(4, 16)), "magichour": list(range(1, 61))}
CHAVES = {"fal": "FAL_KEY", "openrouter": "OPENROUTER_API_KEY", "runware": "RUNWARE_API_KEY", "gemini": "GEMINI_API_KEY",
          "wavespeed": "WAVESPEED_API_KEY", "magichour": "MAGIC_HOUR_API_KEY"}
VOZES = {"elevenlabs": {"feminina": "Jessica", "masculina": "Liam"},
         "gemini": {"feminina": "Aoede", "masculina": "Puck"}}

# Teto por vídeo de 15 s (US$) dos modos com orçamento: nenhum substituto pode passar dele.
META_BRL = float(os.environ.get("META_BRL", "0.33"))
ORCAMENTO_USD = {"economico": META_BRL / COTACAO}


def _sim(nome: str) -> bool:
    return os.environ.get(nome, "").strip().lower() in ("1", "true", "sim", "yes")


def somente_gratuito() -> bool:
    return _sim("TSS_SOMENTE_GRATUITO")


def bonus_runware() -> float:
    try:
        bonus = float(os.environ.get("RUNWARE_BONUS_USD", "0") or 0)
        return bonus if math.isfinite(bonus) and bonus > 0 else 0.0
    except ValueError:
        return 0.0


def texto_gratis(o: dict) -> bool:
    """Modelo de texto sem cobrança: ":free" do OpenRouter ou a API direta do Google (cota gratuita confirmada)."""
    return bool(o) and (o["id"].endswith(":free") or (o.get("provider_id") == "gemini" and not gratuidade(o)))


def gratuidade(o: dict) -> str:
    """"" se esta opção comprovadamente não gera cobrança (ou só usa bônus promocional declarado); senão, o motivo."""
    p = o["provider_id"]
    if p == "openrouter":
        return "" if o["id"].endswith(":free") else "modelo pago"
    if p == "gemini":
        from providers import gemini
        if o["id"] == "gemini-tts" and gemini.modelo_tts(os.environ.get("GEMINI_TTS_MODEL", "")) != gemini.TTS_MODEL:
            return "modelo de voz fora da lista gratuita"
        return "" if _sim("GEMINI_SEM_FATURAMENTO") else \
            "confirme que o projeto do Google não tem faturamento (GEMINI_SEM_FATURAMENTO=1)"
    if p == "runware":
        if not (bonus_runware() > 0 and _sim("RUNWARE_SEM_RECARGA")):
            return "informe o bônus promocional (RUNWARE_BONUS_USD) e confirme a conta sem cartão nem recarga " \
                   "automática (RUNWARE_SEM_RECARGA=1)"
        ultima = _lidos().get(f"runware:{o['id']}") or {}
        if not ultima.get("ok", True) and "paid invoice" in (ultima.get("mensagem") or "").lower():
            # recusa da própria Runware (vídeo só com fatura paga ou US$ 5 comprados): o bônus sozinho não basta
            return "a Runware só libera vídeo com fatura paga ou US$ 5 de saldo comprado; o bônus sozinho não basta"
        return ""
    if p == "magichour":
        if os.environ.get("TSS_WEB") == "1":
            return "a licença gratuita da Magic Hour é só para uso pessoal (indisponível no site)"
        return "" if _sim("MAGIC_HOUR_TESTE_PESSOAL") else \
            "a licença gratuita da Magic Hour é só para uso pessoal (ative com MAGIC_HOUR_TESTE_PESSOAL=1)"
    return "sem cota gratuita comprovada"


TEXTO_MAX_SAIDA = 2500
TEXTO_ENTRADA_EST = 6000
VALIDADE = 6 * 3600
VALIDADE_DISCO = 7 * 24 * 3600
FAL_MODELOS = "https://api.fal.ai/v1/models"
FAL_PRECOS = "https://api.fal.ai/v1/models/pricing"
OPENROUTER_MODELOS = "https://openrouter.ai/api/v1/models"
RUNWARE_ESQUEMA = "https://runware.ai/docs/models/{}/schema.json"
WAVESPEED_MODELOS = "https://api.wavespeed.ai/api/v3/models"

_lock = threading.Lock()
_verificacao: dict = {}
_verificando = asyncio.Lock()


class Incompativel(Exception):
    """O esquema do modelo não tem o que o fluxo precisa."""


# ── chaves e o resultado real de cada opção ───────────────────────────────────────────────
def chave_de(cookies: dict, pid: str) -> str:
    if pid == "simulacao":                 # produção simulada (simulacao.py): local, sem chave e sem custo
        return "local"
    if pid in PROVIDERS:
        return key_source(cookies or {}, pid)[0]
    return "" if hosted.HOSTED else os.environ.get(CHAVES.get(pid, ""), "")


def chave(cookies: dict, pid: str) -> dict:
    """{tem, estado: validada | nao_testada | recusada | sem_chave, mensagem}."""
    if pid not in PROVIDERS:
        return {"tem": bool(chave_de(cookies, pid)), "estado": "nao_testada" if chave_de(cookies, pid) else "sem_chave",
                "mensagem": ""}
    key, source = key_source(cookies, pid)
    if not key:
        return {"tem": False, "estado": "sem_chave", "mensagem": ""}
    info = keystore.info(pid) if source == "saved" and not hosted.HOSTED else hub.checks.get(seen_name(pid), {})
    ok = info.get("ok")
    estado = "validada" if ok is True else "recusada" if ok is False else "nao_testada"
    return {"tem": True, "estado": estado, "mensagem": info.get("message") or ""}


def _status_file() -> Path:
    return library.data_dir() / "ias_status.json"


def _lidos() -> dict:
    try:
        return json.loads(_status_file().read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def registrar(opcao_id: str, ok: bool, mensagem: str = "") -> None:
    """Guarda o resultado de uma chamada real com esta opção (é o que permite dizer que ela funciona)."""
    with _lock:
        data = _lidos()
        data[opcao_id] = {"ok": ok, "em": int(time.time()), "mensagem": mensagem[:300]}
        path = _status_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        tmp.replace(path)


# ── esquema de entrada (OpenAPI do fal) ────────────────────────────────────────────────────
def _resolver(no: dict, schemas: dict, fundo: int = 0) -> dict:
    """Junta $ref, allOf e anyOf num só dicionário com tipos, enum, default, limites e tipo dos itens."""
    if fundo > 8 or not isinstance(no, dict):
        return {}
    out: dict = {}
    if "$ref" in no:
        out.update(_resolver(schemas.get(no["$ref"].split("/")[-1], {}), schemas, fundo + 1))
    for parte in no.get("allOf") or []:
        out.update(_resolver(parte, schemas, fundo + 1))
    tipos = set(out.get("tipos") or [])
    for parte in no.get("anyOf") or no.get("oneOf") or []:
        p = _resolver(parte, schemas, fundo + 1)
        tipos |= set(p.get("tipos") or [])
        for k in ("enum", "min", "max", "itens"):
            if p.get(k) is not None and out.get(k) is None:
                out[k] = p[k]
    if no.get("type"):
        tipos.add(no["type"])
    out["tipos"] = sorted(t for t in tipos if t and t != "null")
    if no.get("enum"):
        out["enum"] = list(no["enum"])
    if "default" in no:
        out["default"] = no["default"]
    for de, para in (("minimum", "min"), ("maximum", "max")):
        if no.get(de) is not None:
            out[para] = no[de]
    if isinstance(no.get("items"), dict):
        out["itens"] = (_resolver(no["items"], schemas, fundo + 1).get("tipos") or ["string"])[0]
    return out


def esquema_de(openapi: dict) -> dict:
    """{post: caminho da fila, campos: {nome: spec}, obrigatorios: [...]} a partir do OpenAPI de um endpoint."""
    schemas = (openapi.get("components") or {}).get("schemas") or {}
    for caminho, ops in (openapi.get("paths") or {}).items():
        post = (ops or {}).get("post") or {}
        corpo = (((post.get("requestBody") or {}).get("content") or {}).get("application/json") or {}).get("schema")
        if "/requests/" in caminho or not corpo:
            continue
        entrada = _resolver(corpo, schemas) if "$ref" not in corpo else None
        bruto = schemas.get(corpo["$ref"].split("/")[-1], {}) if "$ref" in corpo else corpo
        campos = {k: _resolver(v, schemas) for k, v in (bruto.get("properties") or {}).items()}
        del entrada
        return {"post": caminho.lstrip("/"), "campos": campos, "obrigatorios": list(bruto.get("required") or [])}
    raise Incompativel("o fal não publicou o esquema de entrada")


# ── montagem do pedido pelo esquema ────────────────────────────────────────────────────────
CAMPOS_IMAGEM = ("image_url", "start_image_url", "first_frame_url", "first_frame_image_url", "input_image_url")
CAMPOS_AUDIO = ("generate_audio", "audio", "with_audio", "enable_audio")
CAMPOS_REESCRITA = ("enable_prompt_expansion", "prompt_optimizer", "prompt_expansion", "expand_prompt")


def _numero(valor) -> Optional[float]:
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*s?\s*", str(valor))
    return float(m.group(1)) if m else None


def duracoes(esq: dict) -> list[tuple[float, object]]:
    """[(segundos, valor como o modelo aceita)] em ordem crescente; vazio se o modelo não deixa escolher."""
    spec = esq["campos"].get("duration")
    if not spec:                    # modelos que medem em quadros (LongCat): segundos = quadros / fps
        nf = esq["campos"].get("num_frames")
        fps = _numero((esq["campos"].get("fps") or esq["campos"].get("frames_per_second") or {}).get("default"))
        if nf and fps and nf.get("min") is not None and nf.get("max") is not None:
            return [(round(n / fps, 3), n) for n in range(int(nf["min"]), int(nf["max"]) + 1)]
        return []
    if spec.get("enum"):
        pares = [(_numero(v), v) for v in spec["enum"]]
        return sorted((s, v) for s, v in pares if s)
    inteiro = "integer" in spec.get("tipos", [])
    texto = spec.get("tipos") == ["string"]
    lo, hi = spec.get("min"), spec.get("max")
    if lo is None or hi is None:
        d = _numero(spec.get("default"))
        return [(d, spec["default"])] if d else []
    valores = range(int(math.ceil(lo)), int(math.floor(hi)) + 1)
    return [(float(s), str(s) if texto else s if inteiro else float(s)) for s in valores]


def segundos_de_clipe(esq: dict, quer: float) -> tuple[float, object]:
    """A menor duração aceita que cobre a cena (ou a maior que existe). A folga de 0,25 s (a montagem desacelera um
    pouco) vale só para durações fixas (3, 5, 6 s...): em quadros (LongCat) dá para pedir a cena exata, e pedir menos
    deixaria o clipe mais curto que a cena que a estimativa de custo conta."""
    opcoes = duracoes(esq)
    if not opcoes:
        raise Incompativel("o modelo não informa a duração do vídeo")
    folga = 0.25 if "duration" in esq["campos"] else 0.0
    return next((o for o in opcoes if o[0] >= quer - folga - 1e-9), opcoes[-1])


def _escolher_enum(valores: list, preferidos: list[str]) -> Optional[object]:
    baixos = {str(v).lower(): v for v in valores}
    for p in preferidos:
        if p.lower() in baixos:
            return baixos[p.lower()]
    return None


def _resolucao(spec: dict, alvo: int) -> Optional[object]:
    """O valor de resolução mais próximo de `alvo` (p) sem ficar abaixo, se possível."""
    numeros = []
    for v in spec.get("enum") or []:
        s = str(v).lower()
        n = 1000 * float(s[:-1]) if s.endswith("k") and _numero(s[:-1]) else _numero(s.rstrip("p"))
        if n:
            numeros.append((n, v))
    if not numeros:
        return None
    acima = sorted(x for x in numeros if x[0] >= alvo)
    return (acima[0] if acima else max(numeros))[1]


def _completar(esq: dict, entrada: dict) -> dict:
    """Preenche obrigatórios que faltam com o padrão do modelo; recusa se não houver como."""
    for campo in esq["obrigatorios"]:
        if campo in entrada:
            continue
        spec = esq["campos"].get(campo) or {}
        if "default" in spec and spec["default"] is not None:
            entrada[campo] = spec["default"]
        elif spec.get("enum"):
            entrada[campo] = spec["enum"][0]
        else:
            raise Incompativel(f"o modelo exige o campo “{campo}”, que o app não sabe preencher")
    return entrada


def pedido_video(esq: dict, prompt: str, imagem: str, segundos: float, negativo: str = "") -> tuple[dict, float]:
    """(entrada do fal, segundos cobrados) para animar `imagem` por pelo menos `segundos`."""
    c = esq["campos"]
    entrada: dict = {}
    if "prompt" not in c:
        raise Incompativel("o modelo não recebe prompt")
    entrada["prompt"] = prompt
    campo_img = next((k for k in CAMPOS_IMAGEM if k in c), None)
    if campo_img:
        entrada[campo_img] = imagem
    elif "image_urls" in c:
        entrada["image_urls"] = [imagem]
    else:
        raise Incompativel("o modelo não recebe imagem inicial")
    cobrado, valor = segundos_de_clipe(esq, segundos)
    if "duration" in c:
        entrada["duration"] = valor
    else:
        entrada["num_frames"] = valor
        for k in ("fps", "frames_per_second"):
            if k in c and c[k].get("default") is not None:
                entrada[k] = c[k]["default"]       # o preço é calculado nesta taxa de quadros
    if c.get("aspect_ratio", {}).get("enum"):
        ar = _escolher_enum(c["aspect_ratio"]["enum"], ["9:16", "auto", "adaptive"])
        if ar is not None:
            entrada["aspect_ratio"] = ar
    if c.get("resolution", {}).get("enum"):
        res = _resolucao(c["resolution"], 720)
        if res is not None:
            entrada["resolution"] = res
    for k in CAMPOS_AUDIO:
        if "boolean" in (c.get(k) or {}).get("tipos", []):
            entrada[k] = False                  # a narração é nossa; áudio do modelo custa mais
    for k in CAMPOS_REESCRITA:
        if "boolean" in (c.get(k) or {}).get("tipos", []):
            entrada[k] = False                  # o pedido já é a direção final: o provedor não reescreve (nem inventa)
    if negativo and "negative_prompt" in c:
        entrada["negative_prompt"] = negativo
    return _completar(esq, entrada), cobrado


def pedido_quadro(esq: dict, prompt: str, imagem) -> dict:
    """`imagem`: uma imagem ou a lista de referências (a primeira é sempre a foto do produto). Modelo sem lista de
    imagens recebe só a primeira."""
    c = esq["campos"]
    if "prompt" not in c:
        raise Incompativel("o modelo não recebe prompt")
    imagens = list(imagem) if isinstance(imagem, (list, tuple)) else [imagem]
    imagem = imagens[0]
    entrada: dict = {"prompt": prompt}
    if "image_urls" in c:
        entrada["image_urls"] = imagens
    else:
        campo = next((k for k in CAMPOS_IMAGEM if k in c), None)
        if not campo:
            raise Incompativel("o modelo não recebe imagem de referência")
        entrada[campo] = imagem
    if c.get("aspect_ratio", {}).get("enum") and "9:16" in c["aspect_ratio"]["enum"]:
        entrada["aspect_ratio"] = "9:16"
    elif c.get("image_size", {}).get("enum") and "portrait_16_9" in c["image_size"]["enum"]:
        entrada["image_size"] = "portrait_16_9"
    if c.get("resolution", {}).get("enum") and "1K" in c["resolution"]["enum"]:
        entrada["resolution"] = "1K"            # o preço de referência é o de 1K
    for k in ("num_images", "max_images"):
        if k in c:
            entrada[k] = 1
    return _completar(esq, entrada)


IDIOMA_VOZ = {  # idioma do vídeo → (padrão do valor completo no enum, código curto)
    "pt-BR": (r"pt-BR|Brazil", r"pt|Portuguese"), "en": (r"en-US|English \(US\)|American", r"en|English"),
    "es": (r"es-419|es-MX|Latin|Mexic", r"es|Spanish"),
}


def pedido_voz(esq: dict, texto: str, voz: str, estilo: str = "", idioma: str = "pt-BR") -> dict:
    c = esq["campos"]
    campo = "text" if "text" in c else "prompt" if "prompt" in c else None
    if not campo:
        raise Incompativel("o modelo não recebe texto")
    entrada: dict = {campo: texto}
    if "voice" in c and voz:
        if c["voice"].get("enum") and voz not in c["voice"]["enum"]:
            raise Incompativel(f"a voz {voz} não existe neste modelo")
        entrada["voice"] = voz
    for k in ("language_code", "language", "language_boost"):
        spec = c.get(k)
        if not spec:
            continue
        if spec.get("enum"):
            longo, curto = IDIOMA_VOZ.get(idioma, IDIOMA_VOZ["pt-BR"])
            valor = next((v for v in spec["enum"] if re.search(longo, str(v), re.I)), None) or \
                next((v for v in spec["enum"] if re.fullmatch(curto, str(v), re.I)), None)
            if valor is not None:
                entrada[k] = valor
        elif "string" in spec.get("tipos", []):
            entrada[k] = {"en": "en", "es": "es"}.get(idioma, "pt")
    if estilo and "style_instructions" in c:
        entrada["style_instructions"] = estilo
    if c.get("output_format", {}).get("enum") and "url" in c["output_format"]["enum"]:
        entrada["output_format"] = "url"
    return _completar(esq, entrada)


def arquivo_do_resultado(resultado: dict) -> tuple[str, str]:
    """(url, tipo) do arquivo que o fal devolveu (vídeo, áudio ou imagem)."""
    for k in ("video", "audio", "image", "audio_file", "audio_url"):
        x = resultado.get(k)
        if isinstance(x, dict) and x.get("url"):
            return x["url"], x.get("content_type") or ""
        if isinstance(x, str) and x.startswith("http"):
            return x, ""
    for k in ("images", "videos"):
        lista = resultado.get(k)
        if isinstance(lista, list) and lista and isinstance(lista[0], dict) and lista[0].get("url"):
            return lista[0]["url"], lista[0].get("content_type") or ""
    raise ProviderError("O fal não devolveu arquivo.", 502)


def _usavel(fin: str, esq: dict) -> None:
    """Confere, sem gastar, que o fluxo consegue montar um pedido para este modelo."""
    if fin == "video":
        pedido_video(esq, "teste", "https://example.com/a.png", 5, "texto")
    elif fin == "quadro":
        pedido_quadro(esq, "teste", "https://example.com/a.png")
    else:
        pedido_voz(esq, "teste", "")


# ── verificação ao vivo ────────────────────────────────────────────────────────────────────
def _arquivo_verificacao() -> Path:
    return library.data_dir() / "ias_verificacao.json"


async def _get(url: str, **kwargs) -> object:
    async with httpx.AsyncClient(timeout=httpx.Timeout(40.0, connect=10.0), follow_redirects=True) as client:
        r = await client.get(url, follow_redirects=not kwargs.get("headers"), **kwargs)
    if r.status_code >= 400:
        raise ProviderError(f"{url.split('/')[2]} respondeu {r.status_code}", r.status_code)
    return r.json()


def _base(mid: str) -> dict:
    prov, rotulo, criador, fin, usd, unidade, base, config = MODELOS[mid]
    return {"prov": prov, "rotulo": rotulo, "criador": criador, "finalidade": fin, "unidade": unidade, "config": config,
            "usd_ref": usd, "base_ref": base, "usd": usd, "ativo": False, "erro": "", "preco_api": None}


def _unidade(u: str) -> str:
    u = (u or "").strip().lower()
    if u in ("s", "sec", "seg") or any(x in u for x in ("second", "segundo")):
        return "s"
    if "megapixel" in u or u == "mp":
        return "mp"
    if "caracter" in u or "character" in u or "char" in u:
        return "mil" if any(x in u for x in ("1000", "1k", "thousand", "mil")) else "caractere"
    if "image" in u or "imagem" in u:
        return "imagem"
    return u


def _ajustar(r: dict, preco: float, unidade: str, mid: str = "") -> None:
    r["preco_api"] = [preco, unidade]
    ref = UNIDADE_REF.get(mid) or _unidade(r["unidade"] if r["unidade"] != "mil caracteres" else "1000 characters")
    viva = _unidade(unidade)
    if viva == "caractere" and ref == "mil":
        preco, viva = preco * 1000, "mil"
    if unidade and viva != ref:          # outra unidade: não dá para comparar; mantém a referência e avisa
        r["preco_mudou"] = f"o provedor informa US$ {preco} por {unidade}, unidade diferente da referência; mantida"
        return
    if r["base_ref"] and abs(preco - r["base_ref"]) > 1e-9:
        r["usd"] = round(r["usd_ref"] * preco / r["base_ref"], 6)
        r["preco_mudou"] = f"o provedor lista agora US$ {preco} por {unidade or 'unidade'} (era US$ {r['base_ref']})"


async def _verificar_fal(key: str) -> dict:
    if somente_gratuito():
        return {}
    ids = [m for m, x in MODELOS.items() if x[0] == "fal"]
    data = await _get(FAL_MODELOS, params=[("endpoint_id", e) for e in ids] + [("expand", "openapi-3.0"),
                                                                              ("limit", str(len(ids)))])
    achados = {m.get("endpoint_id"): m for m in data.get("models") or []}
    precos: dict = {}
    aviso = ""
    if key:
        try:
            p = await _get(FAL_PRECOS, params=[("endpoint_id", e) for e in ids], headers={"Authorization": f"Key {key}"})
            precos = {i["endpoint_id"]: i for i in p.get("prices") or [] if i.get("endpoint_id")}
        except (ProviderError, httpx.HTTPError, ValueError) as exc:
            aviso = f"API de preços do fal: {exc}"
    out = {}
    for e in ids:
        r, m = _base(e), achados.get(e)
        if not m:
            r["erro"] = "não encontrado no fal"
        else:
            meta = m.get("metadata") or {}
            r["licenca"] = meta.get("license_type") or ""
            aposenta = m.get("retires_at") or meta.get("retires_at")
            try:
                esq = esquema_de(m.get("openapi") or {})
                _usavel(r["finalidade"], esq)
                r["esquema"] = esq
                r["ativo"] = meta.get("status") == "active" and r["licenca"] == "commercial"
                if meta.get("status") != "active":
                    r["erro"] = f"status no fal: {meta.get('status')}"
                elif r["licenca"] != "commercial":
                    r["erro"] = f"licença {r['licenca'] or 'não informada'} (precisa ser comercial)"
            except Incompativel as exc:
                r["erro"] = str(exc)
            if aposenta and str(aposenta)[:10] <= time.strftime("%Y-%m-%d", time.gmtime(time.time() + 7 * 86400)):
                r["ativo"], r["erro"] = False, f"será aposentado em {str(aposenta)[:10]}"
        if e in precos and precos[e].get("unit_price") is not None:
            _ajustar(r, float(precos[e]["unit_price"]), str(precos[e].get("unit") or ""), e)
        out[e] = r
    if aviso:
        out["_aviso"] = aviso
    return out


async def _verificar_openrouter() -> dict:
    data = await _get(OPENROUTER_MODELOS)
    vivos = {m["id"]: m for m in data.get("data") or [] if m.get("id")}
    out = {}
    for mid, (rotulo, criador) in OPENROUTER.items():
        m = vivos.get(mid)
        r: dict = {"prov": "openrouter", "rotulo": rotulo, "criador": criador, "finalidade": "texto", "ativo": False,
                   "erro": "", "gratis": mid.endswith(":free")}
        if not m:
            r["erro"] = "não está mais no OpenRouter"
        else:
            p = m.get("pricing") or {}
            try:
                r["in"], r["out"], r["imagem"] = (float(p.get(k) or 0) for k in ("prompt", "completion", "image"))
            except (ValueError, TypeError):
                r["in"] = r["out"] = r["imagem"] = -1.0
            visao = "image" in ((m.get("architecture") or {}).get("input_modalities") or [])
            if r["gratis"]:
                try:
                    precificado = (p.get("prompt") is not None and p.get("completion") is not None
                                   and all(float(p.get(k) or 0) == 0 for k in
                                           ("prompt", "completion", "request", "image", "internal_reasoning")))
                except (ValueError, TypeError):
                    precificado = False
            else:
                precificado = r["in"] > 0 and r["out"] > 0
            r["ativo"] = visao and precificado
            r["erro"] = "" if r["ativo"] else "não lê imagens" if not visao else "preço incompatível ou ausente"
        out[mid] = r
    return out


async def _verificar_outros(cookies: dict) -> dict:
    """Runware: preço público por modelo (JSON da documentação); WaveSpeed: só confirma, com chave, que o modelo existe
    (o preço é o da documentação); Magic Hour e Gemini: referência da documentação (créditos promocionais / cota
    gratuita). `verificado` diz se a confirmação ao vivo deu certo agora; o modo Gratuito exige isso."""
    out = {}
    for mid, x in MODELOS.items():
        if x[0] in ("fal",):
            continue
        r = _base(mid)
        r["ativo"], r["verificado"] = True, x[0] == "magichour"
        r["licenca"] = "personal" if x[0] == "magichour" else "commercial"
        try:
            if x[0] == "gemini":
                from providers import gemini
                key = chave_de(cookies, "gemini")
                nome = GEMINI_TEXTO if mid == "gemini-texto" else gemini.TTS_MODEL
                if key and not gratuidade({"provider_id": "gemini", "id": mid}):
                    modelo = await _get(f"{gemini.API}/models/{nome}", headers={"x-goog-api-key": key})
                    r["verificado"] = (modelo.get("name") == f"models/{nome}"
                                       and "generateContent" in modelo.get("supportedGenerationMethods", []))
                if not r["verificado"]:
                    r["ativo"], r["erro"] = False, "confira a chave, a cota gratuita e o acesso ao modelo de voz"
            elif x[0] == "runware":
                esq = await _get(RUNWARE_ESQUEMA.format("minimax-h3-lite"))
                rates = ((esq.get("info") or {}).get("x-pricing") or {}).get("rates") or []
                taxa = next((t for t in rates if t.get("label") == "480p" and t.get("unit") == "durationSecond"), None)
                # preço de promoção vigente (saleAmount), se houver; senão, o de tabela
                valor = float((taxa or {}).get("saleAmount") or (taxa or {}).get("amount") or 0)
                if taxa and math.isfinite(valor) and valor > 0:
                    _ajustar(r, valor, "segundo", mid)
                    r["verificado"] = True
                else:
                    r["ativo"], r["erro"] = False, "preço de 480p não encontrado na Runware"
            elif x[0] == "wavespeed" and not somente_gratuito() and chave_de(cookies, "wavespeed"):
                lista = await _get(WAVESPEED_MODELOS, headers={"Authorization": f"Bearer {chave_de(cookies, 'wavespeed')}"})
                m = next((m for m in lista.get("data") or [] if m.get("model_id") == mid), None)
                if not m:
                    r["ativo"], r["erro"] = False, "não está mais na WaveSpeed"
                else:
                    r["verificado"] = True
        except (ProviderError, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            r["verificado"] = False
            if x[0] == "gemini":
                r["ativo"] = False
            r["erro"] = "não foi possível confirmar o acesso ao modelo agora"
        out[mid] = r
    return out


async def verificar(cookies: Optional[dict] = None, forcar: bool = False) -> dict:
    """Disponibilidade, esquema e preço de cada modelo do catálogo (cache de 6 horas; última boa no disco)."""
    async with _verificando:
        if _verificacao and not forcar and time.time() - _verificacao.get("em", 0) < VALIDADE:
            return _verificacao
        novo: dict = {"em": int(time.time()), "avisos": []}
        try:
            anterior = json.loads(_arquivo_verificacao().read_text("utf-8"))
        except (OSError, ValueError):
            anterior = {}
        for nome, tarefa in (("fal", _verificar_fal(chave_de(cookies or {}, "fal"))),
                             ("openrouter", _verificar_openrouter()), ("outros", _verificar_outros(cookies or {}))):
            try:
                novo[nome] = await tarefa
                novo[nome + "_em"] = novo["em"]
            except (ProviderError, httpx.HTTPError, ValueError) as exc:
                quando = anterior.get(nome + "_em", 0)
                if anterior.get(nome) and time.time() - quando < VALIDADE_DISCO:
                    novo[nome], novo[nome + "_em"] = anterior[nome], quando
                    for modelo in novo[nome].values():
                        if isinstance(modelo, dict):
                            modelo["verificado"] = False
                    novo["avisos"].append(f"{nome}: sem resposta agora ({exc}); usando a verificação de "
                                          f"{time.strftime('%d/%m %H:%M', time.localtime(quando))}.")
                else:
                    novo[nome] = {}
                    novo["avisos"].append(f"Não foi possível verificar os modelos de {nome} ({exc}).")
        if (aviso := (novo.get("fal") or {}).pop("_aviso", None)):
            novo["avisos"].append(aviso)
        if novo.get("fal") or novo.get("openrouter"):
            try:
                _arquivo_verificacao().parent.mkdir(parents=True, exist_ok=True)
                _arquivo_verificacao().write_text(json.dumps(novo, ensure_ascii=False), "utf-8")
            except OSError:
                pass
        _verificacao.clear()
        _verificacao.update(novo)
        return _verificacao


# ── opções e modos ─────────────────────────────────────────────────────────────────────────
def _fonte(r: dict) -> str:
    if r["prov"] == "openrouter":
        return "lista pública do OpenRouter (ao vivo); cobrança pelo custo informado em cada resposta"
    if r["prov"] == "magichour":
        return (f"créditos gratuitos da Magic Hour, só para uso pessoal (sem direito comercial); documentação conferida "
                f"em {CONFERIDO}")
    if r["prov"] == "gemini":
        return f"cota gratuita da API do Google; cobra se o projeto tiver faturamento ativo (conferido em {CONFERIDO})"
    f = f"documentação do provedor ({r['config']}), conferida em {CONFERIDO}"
    if r.get("preco_api"):
        f += f"; confirmado ao vivo: US$ {r['preco_api'][0]} por {r['preco_api'][1]}"
    if r.get("preco_mudou"):
        f += f"; ajustado: {r['preco_mudou']}"
    return f


def _opcao(ver: dict, mid: str) -> Optional[dict]:
    r = (ver.get("openrouter") or {}).get(mid) or (ver.get("fal") or {}).get(mid) or (ver.get("outros") or {}).get(mid)
    if not r:
        return None
    o = {"id": mid, "finalidade": r["finalidade"], "provider_id": r["prov"], "provedor": PROVEDORES[r["prov"]],
         "rotulo": r["rotulo"], "criador": r["criador"], "ativo": r["ativo"], "erro": r["erro"], "fonte": _fonte(r),
         "ultima": _lidos().get(f"{r['prov']}:{mid}"), "verificado": r.get("verificado", True),
         "licenca": r.get("licenca", "")}
    if r["prov"] == "openrouter":
        o.update({"in": r.get("in", 0), "out": r.get("out", 0), "imagem": r.get("imagem", 0), "unidade": "chamada",
                  "gratis": r.get("gratis", False)})
        o["usd"] = custo_texto(o)
        return o
    o.update({"usd": r["usd"], "unidade": r["unidade"], "esquema": r.get("esquema")})
    if r["finalidade"] == "video":
        o["duracoes"] = ([s for s, _ in duracoes(r["esquema"])] if r.get("esquema")
                         else [float(s) for s in DURACOES_FIXAS.get(r["prov"], [])])
    return o


PROVEDORES = {"fal": "fal.ai", "openrouter": "OpenRouter", "runware": "Runware", "wavespeed": "WaveSpeedAI",
              "magichour": "Magic Hour", "gemini": "Google Gemini"}


def custo_texto(o: dict, chamadas: int = 1) -> float:
    """Teto de uma chamada de texto (entrada estimada com folga + resposta no limite máximo)."""
    return round(chamadas * (TEXTO_ENTRADA_EST * o.get("in", 0) + TEXTO_MAX_SAIDA * o.get("out", 0) + o.get("imagem", 0)), 6)


def custo_voz(o: dict, caracteres: int) -> float:
    return round(float(o["usd"]) * max(caracteres, 1) / 1000, 6)


def segundos_cobrados(o: dict, segundos: float) -> float:
    if o.get("esquema"):
        return segundos_de_clipe(o["esquema"], segundos)[0]
    ds = o.get("duracoes") or [5.0]
    return next((d for d in ds if d >= segundos - 0.25), ds[-1])


def custo_cena(o: dict, segundos: float) -> tuple[float, float]:
    """(segundos cobrados, US$) de um clipe de IA com este modelo."""
    cobrado = segundos_cobrados(o, segundos)
    return cobrado, round(cobrado * float(o["usd"]), 6)


CARACTERES_POR_SEGUNDO = 16          # fala em português no ritmo do TikTok, com folga


def estimar(escolha: dict, duracao: int) -> dict:
    """Custo estimado de um vídeo inteiro (US$ e R$), por parte, para comparar os modos."""
    plano = escolha.get("plano") or PLANO[escolha["modo"]]
    n = CENAS.get(duracao, 3)
    ia = min(plano["ia_max"], n)
    partes = {"texto": custo_texto(escolha["texto"], 2) if escolha.get("texto") else 0.0,
              "voz": custo_voz(escolha["voz"], duracao * CARACTERES_POR_SEGUNDO) if escolha.get("voz") else 0.0,
              "quadro": min(plano["quadros"], ia) * float(escolha["quadro"]["usd"]) if escolha.get("quadro") else 0.0,
              "video": ia * custo_cena(escolha["video"], min(plano["clipe"], duracao / n))[1] if escolha.get("video") else 0.0}
    usd = round(sum(partes.values()), 5)
    # créditos da conta do provedor (ex.: Magic Hour): não são reais nem créditos do app; o mesmo arredondamento do plano
    ext = CREDITOS_EXTERNOS.get((escolha.get("video") or {}).get("provider_id", ""))
    externo = ia * int(round(custo_cena(escolha["video"], min(plano["clipe"], duracao / n))[0] * ext[0])) if ext else 0
    return {"partes": {k: round(v, 5) for k, v in partes.items()}, "usd": usd, "brl": round(usd * COTACAO, 3),
            "cotacao": COTACAO, "cenas_ia": ia if escolha.get("video") else 0, "cenas": n,
            "externo": externo, "externo_unidade": ext[1] if externo else ""}


def escolher(ver: dict, modo: str, cookies: Optional[dict] = None) -> dict:
    """{modo, plano, texto, quadro, video, voz, falta, avisos}: o primeiro modelo de cada lista do modo que passou na
    verificação e tem chave no servidor. Sem modelo de vídeo, o vídeo sai só com as fotos do produto em movimento."""
    modo = modo if modo in MODOS else "economico"
    escolha: dict = {"modo": modo, "plano": PLANO[modo], "avisos": [], "falta": []}
    substitutos: list[str] = []
    for fin, lista in POR_MODO[modo].items():
        escolhido, motivos = None, []
        for mid in lista:
            o = _opcao(ver, mid)
            if not o or not o["ativo"]:
                motivos.append(f"{(o or {}).get('rotulo', mid)}: {(o or {}).get('erro') or 'sem verificação'}")
                continue
            if not chave_de(cookies or {}, o["provider_id"]) or chave(cookies or {}, o["provider_id"])["estado"] == "recusada":
                motivos.append(f"{o['rotulo']}: falta {CHAVES[o['provider_id']]} no servidor")
                continue
            if o["provider_id"] == "gemini" and modo != "gratuito" and (motivo := gratuidade(o)):
                # a voz Gemini direta tem preço zero no app: só serve enquanto a cota gratuita estiver confirmada
                motivos.append(f"{o['rotulo']}: {motivo}")
                continue
            if modo == "gratuito":
                if (motivo := gratuidade(o)) or not o.get("verificado", True):
                    motivos.append(f"{o['rotulo']}: {motivo or 'não foi possível confirmar agora'}")
                    continue
                if o["provider_id"] == "runware":
                    custo = custo_cena(o, PLANO[modo]["clipe"])[1]
                    vagas = min(PLANO[modo]["ia_max"], int((max(0, _bonus_restante()) + 1e-9) / custo)) if custo > 0 else 0
                    if not vagas:
                        escolha["recuperacao"] = o
                        motivos.append(f"{o['rotulo']}: bônus insuficiente para um novo clipe")
                        continue
                    escolha["plano"] = {**PLANO[modo], "ia_max": vagas}
            escolhido = o
            if mid != lista[0]:
                substitutos.append(fin)
            break
        escolha[fin] = escolhido
        if lista and not escolhido:
            escolha["falta"].append(FINALIDADES[fin])
        if motivos and lista:
            escolha["avisos"].append(f"{FINALIDADES[fin]}: " + "; ".join(motivos))
    teto = ORCAMENTO_USD.get(modo)
    if teto is not None:
        # um substituto só entra se o vídeo continuar dentro do orçamento; o mais caro sai primeiro
        while estimar(escolha, 15)["usd"] > teto + 1e-9 and substitutos:
            fin = max(substitutos, key=lambda f: _parte(escolha, f))
            substitutos.remove(fin)
            escolha["avisos"].append(f"{FINALIDADES[fin]}: o substituto {escolha[fin]['rotulo']} passaria do orçamento "
                                     f"de R$ {META_BRL:.2f} por vídeo; indisponível em vez de encarecer")
            escolha[fin] = None
            escolha["falta"].append(FINALIDADES[fin])
        if estimar(escolha, 15)["usd"] > teto + 1e-9:
            escolha["acima_orcamento"] = True
            escolha["avisos"].append(f"O custo estimado passou do orçamento de R$ {META_BRL:.2f} por vídeo de 15 s "
                                     "(o preço do provedor mudou?).")
    escolha["uso_pessoal"] = (escolha.get("video") or {}).get("licenca") == "personal"
    return escolha


def _parte(escolha: dict, fin: str) -> float:
    return estimar(escolha, 15)["partes"].get(fin, 0.0)


def _bonus_restante() -> float:
    import creditos                      # (creditos importa este módulo)
    return bonus_runware() - creditos.gasto_modelo("runware:")


def catalogo(ver: dict, cookies: Optional[dict] = None) -> dict:
    """Todas as opções do catálogo com estado, para o administrador."""
    out: dict = {f: [] for f in FINALIDADES}
    vistos = set()
    for fins in POR_MODO.values():
        for fin, lista in fins.items():
            for mid in lista:
                if mid in vistos or not (o := _opcao(ver, mid)):
                    continue
                vistos.add(mid)
                o = {k: v for k, v in o.items() if k != "esquema"}
                o["modos"] = [MODOS[m] for m, f in POR_MODO.items() if mid in f[fin]]
                o["chave"] = CHAVES[o["provider_id"]]
                o["tem_chave"] = bool(chave_de(cookies or {}, o["provider_id"]))
                out[fin].append(o)
    return out
