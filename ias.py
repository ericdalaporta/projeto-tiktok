"""As inteligências artificiais do criador de vídeos, por finalidade: análise do produto, roteiro, geração de vídeo
(com a cena inicial) e narração.

Nada aqui é dado como funcionando sem prova: o estado de cada opção vem da chave (validada pelo provedor, não testada
ou recusada) e do resultado da última geração real feita com ela (`registrar`). Os modelos do Google são descobertos
com a chave da pessoa (lista de modelos da API); os preços do fal vêm da API de preços do fal quando há chave; os
demais valores são estimativas marcadas como tal.

Os três modos automáticos (econômico, equilibrado, máxima qualidade) escolhem, entre as opções com chave que não foi
recusada, a que melhor serve ao modo e cabe no orçamento por vídeo."""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from pathlib import Path
from typing import Optional

import hosted
import hub
import keystore
import library
from common import key_source, seen_name
from providers import PROVIDERS, ProviderError
from providers import _kit as kit

FINALIDADES = {
    "analise": "Análise do produto",
    "roteiro": "Roteiro",
    "video": "Geração de vídeo",
    "voz": "Narração",
}
MODOS = {
    "economico": "Econômico",
    "equilibrado": "Equilibrado",
    "maxima": "Máxima qualidade",
}
CENAS = {15: 3, 30: 5, 45: 7}            # cenas por duração do vídeo
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta"
FAL_PRICING = "https://api.fal.ai/v1/models/pricing"

# vozes escolhidas para português do Brasil (o modelo segue o idioma do texto)
VOZES = {
    "gemini": {"feminina": "Aoede", "masculina": "Puck"},
    "elevenlabs": {"feminina": "EXAVITQu4vr4xnSDxMaL", "masculina": "pNInz6obpgDQGcFmaJgB"},
    "openai": {"feminina": "coral", "masculina": "ash"},
}

# vídeos por imagem que o fal hospeda: (endpoint, nome, qualidade 1–5, velocidade, US$/s estimado, durações)
FAL_VIDEO = [
    ("fal-ai/bytedance/seedance/v1/lite/image-to-video", "Seedance 1 Lite", 3, "rápido", 0.036, [5, 10]),
    ("fal-ai/kling-video/v2.1/standard/image-to-video", "Kling 2.1 Standard", 3.5, "médio", 0.05, [5, 10]),
    ("fal-ai/minimax/hailuo-02/standard/image-to-video", "Hailuo 02 Standard", 3.5, "médio", 0.045, [6, 10]),
    ("fal-ai/kling-video/v2.5-turbo/pro/image-to-video", "Kling 2.5 Turbo Pro", 4.5, "médio", 0.07, [5, 10]),
    ("fal-ai/veo3.1/fast/image-to-video", "Veo 3.1 Fast", 4.5, "médio", 0.15, [4, 6, 8]),
    ("bytedance/seedance-2.0/fast/image-to-video", "Seedance 2.0 Fast", 4.5, "lento", 0.242, [5, 10]),
]
# imagem de cena com o produto como referência
FAL_QUADRO = ("fal-ai/nano-banana/edit", "Nano Banana (edição)", 4, 0.039)

_lock = threading.Lock()
_cache: dict[str, tuple[float, object]] = {}


# ── estado real de cada opção ────────────────────────────────────────────────────────────
def _status_file() -> Path:
    return library.data_dir() / "ias_status.json"


def _lidos() -> dict:
    try:
        return json.loads(_status_file().read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def registrar(opcao_id: str, ok: bool, mensagem: str = "") -> None:
    """Guarda o resultado de uma geração real com esta opção (é o que permite dizer que ela funciona)."""
    with _lock:
        data = _lidos()
        data[opcao_id] = {"ok": ok, "em": int(time.time()), "mensagem": mensagem[:300]}
        path = _status_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        tmp.replace(path)


def chave(cookies: dict, pid: str) -> dict:
    """{tem, estado: validada | nao_testada | recusada | sem_chave, mensagem}."""
    key, source = key_source(cookies, pid)
    if not key:
        return {"tem": False, "estado": "sem_chave", "mensagem": ""}
    info = keystore.info(pid) if source == "saved" and not hosted.HOSTED else hub.checks.get(seen_name(pid), {})
    ok = info.get("ok")
    estado = "validada" if ok is True else "recusada" if ok is False else "nao_testada"
    return {"tem": True, "estado": estado, "mensagem": info.get("message") or ""}


# ── descoberta ───────────────────────────────────────────────────────────────────────────
def _memo(nome: str, segundos: float):
    with _lock:
        hit = _cache.get(nome)
        return hit[1] if hit and time.time() - hit[0] < segundos else None


def _guardar(nome: str, valor) -> None:
    with _lock:
        _cache[nome] = (time.time(), valor)


def _versao(nome: str) -> float:
    m = re.search(r"-(\d+(?:\.\d+)?)", nome)
    return float(m.group(1)) if m else 0.0


async def modelos_gemini(key: str) -> list[dict]:
    """A lista de modelos que esta chave do Google pode usar (cache de 1 hora)."""
    marca = "gemini:" + key[-6:]
    if (hit := _memo(marca, 3600)) is not None:
        return hit
    data = await kit.ok_json("Google Gemini", "GET", f"{GEMINI_API}/models?pageSize=1000",
                             headers={"x-goog-api-key": key})
    found = [{"id": m["name"].split("/", 1)[-1], "metodos": m.get("supportedGenerationMethods") or [],
              "nome": m.get("displayName") or ""} for m in data.get("models") or [] if m.get("name")]
    _guardar(marca, found)
    return found


def _melhor(nomes: list[str], filtro, prefere_estavel: bool = True) -> Optional[str]:
    ok = [n for n in nomes if filtro(n)]
    if not ok:
        return None
    return max(ok, key=lambda n: (_versao(n), prefere_estavel and "preview" not in n and "exp" not in n, -len(n)))


def escolhas_gemini(modelos: list[dict]) -> dict:
    """Os melhores modelos do Google para cada parte do fluxo, entre os que a chave enxerga."""
    gen = [m["id"] for m in modelos if "generateContent" in m["metodos"]]
    longos = [m["id"] for m in modelos if "predictLongRunning" in m["metodos"]]
    texto = _melhor(gen, lambda n: re.fullmatch(r"gemini-\d+(\.\d+)?-flash(-preview)?(-\d{2}-\d{4})?", n) is not None)
    voz = _melhor(gen, lambda n: "tts" in n and "flash" in n) or _melhor(gen, lambda n: "tts" in n)
    voz_pro = _melhor(gen, lambda n: "tts" in n and "pro" in n)
    quadro = _melhor(gen, lambda n: "image" in n and "flash" in n and "gemini" in n)
    quadro_pro = _melhor(gen, lambda n: "image" in n and "pro" in n and "gemini" in n)
    veo = [n for n in longos if n.startswith("veo-")]
    return {"texto": texto, "voz": voz, "voz_pro": voz_pro, "quadro": quadro, "quadro_pro": quadro_pro,
            "veo_lite": _melhor(veo, lambda n: "lite" in n),
            "veo_fast": _melhor(veo, lambda n: "fast" in n),
            "veo": _melhor(veo, lambda n: "fast" not in n and "lite" not in n)}


async def precos_fal(key: str, endpoints: list[str]) -> dict:
    """{endpoint: (preço, unidade)} pela API de preços do fal; os endpoints que não existem não voltam."""
    marca = "fal:" + key[-6:]
    if (hit := _memo(marca, 3600)) is not None:
        return hit
    data = await kit.ok_json("fal.ai", "GET", FAL_PRICING, headers={"Authorization": f"Key {key}"},
                             params=[("endpoint_id", e) for e in endpoints])
    found = {}
    for item in data.get("prices") or data.get("data") or []:
        if isinstance(item, dict) and item.get("endpoint_id") and item.get("unit_price") is not None:
            found[item["endpoint_id"]] = (float(item["unit_price"]), str(item.get("unit") or ""))
    _guardar(marca, found)
    return found


def _qualidade_video(nome: str) -> float:
    n = nome.lower()
    if "veo" in n:
        return 3.5 if "lite" in n else 4.5 if "fast" in n else 5
    if "sora" in n:
        return 5 if "pro" in n else 4
    if "kling" in n:
        return 4.5 if any(v in n for v in ("2.5", "2.6", "3.", "master", "pro")) else 3.5
    if "seedance" in n:
        return 4.5 if "2." in n else 4 if "pro" in n else 3
    if "hailuo" in n or "minimax" in n:
        return 3.5
    return 3


def _veo_preco(nome: str) -> float:
    """US$/s (720p) da tabela pública do Google; estimativa: a conta da pessoa mostra o valor real."""
    n = nome.lower()
    if "lite" in n:
        return 0.05
    if "fast" in n:
        return 0.10 if "3.1" in n or _versao(n) >= 3.1 else 0.15
    return 0.40


def _duracoes_veo(nome: str) -> list[int]:
    return [8] if nome.startswith("veo-3.0") else [5, 6, 7, 8] if nome.startswith("veo-2") else [4, 6, 8]


def _base(pid: str, cookies: dict) -> dict:
    p = PROVIDERS[pid]
    return {"provider_id": pid, "provedor": p.name, "obter_chave": p.key_url, "chave": chave(cookies, pid)}


async def opcoes(cookies: dict) -> dict:
    """{finalidade: [opção]}: tudo o que pode servir ao fluxo, com chave e estado, mesmo sem chave (para mostrar)."""
    lidos = _lidos()
    out: dict[str, list] = {f: [] for f in FINALIDADES}
    avisos: list[str] = []

    def add(fin: str, pid: str, model: str, rotulo: str, **extra) -> None:
        oid = f"{pid}:{model}"
        out[fin].append({"id": oid, "finalidade": fin, "modelo": model, "rotulo": rotulo, **_base(pid, cookies),
                         "ultima": lidos.get(oid), **extra})

    # Google Gemini: análise, roteiro, quadros, Veo e voz numa chave só
    g_key = key_source(cookies, "gemini")[0]
    g = {"texto": "gemini-2.5-flash", "voz": "gemini-2.5-flash-preview-tts", "voz_pro": None,
         "quadro": "gemini-2.5-flash-image", "quadro_pro": None, "veo_lite": None,
         "veo_fast": "veo-3.0-fast-generate-001", "veo": "veo-3.0-generate-001"}
    g_descoberto = False
    if g_key:
        try:
            g = {**g, **{k: v for k, v in escolhas_gemini(await modelos_gemini(g_key)).items()}}
            g_descoberto = True
        except ProviderError as exc:
            avisos.append(f"Google Gemini: não foi possível listar os modelos ({exc.message}).")
    origem = "lista de modelos da sua chave" if g_descoberto else "padrão (confirmado quando houver chave)"
    if g.get("texto"):
        for fin in ("analise", "roteiro"):
            add(fin, "gemini", g["texto"], f"Gemini {g['texto'].split('-')[1]} Flash", tipo="cota", qualidade=4,
                velocidade="rápido", usd=0.002, unidade="vídeo", preco_origem="cota gratuita; centavos com faturamento",
                visao=True, origem=origem)
    if g.get("voz"):
        add("voz", "gemini", g["voz"], "Voz do Gemini (TTS)", tipo="cota", qualidade=4, velocidade="rápido",
            usd=0.0, unidade="vídeo", preco_origem="cota gratuita do Google AI Studio", origem=origem)
    if g.get("voz_pro"):
        add("voz", "gemini", g["voz_pro"], "Voz do Gemini Pro (TTS)", tipo="pago", qualidade=4.5, velocidade="médio",
            usd=0.02, unidade="vídeo", preco_origem="estimativa", origem=origem)
    for slot in ("veo_lite", "veo_fast", "veo"):
        nome = g.get(slot)
        if nome:
            add("video", "gemini", nome, nome.replace("-generate", "").replace("-preview", "").replace("-001", "")
                .replace("veo-", "Veo ").replace("-", " ").title(), tipo="pago", qualidade=_qualidade_video(nome),
                velocidade="médio" if "fast" in nome or "lite" in nome else "lento", usd=_veo_preco(nome), unidade="s",
                preco_origem="estimativa pela tabela do Google (720p)", duracoes=_duracoes_veo(nome), audio=True,
                quadro=g.get("quadro"), quadro_usd=0.039 if g.get("quadro") else None,
                origem=origem)

    # fal.ai: vídeos por imagem com preço real quando há chave
    f_key = key_source(cookies, "fal")[0]
    precos: dict = {}
    if f_key:
        try:
            precos = await precos_fal(f_key, [e for e, *_ in FAL_VIDEO] + [FAL_QUADRO[0]])
        except ProviderError as exc:
            avisos.append(f"fal.ai: não foi possível consultar os preços ({exc.message}).")
    for endpoint, rotulo, q, vel, usd, dur in FAL_VIDEO:
        real = precos.get(endpoint)
        if f_key and precos and not real:
            continue                       # o fal não conhece mais este endpoint
        por_s, origem_p = usd, "estimativa"
        if real:
            valor, unidade = real
            por_s = valor if "sec" in unidade else valor / min(dur)
            origem_p = f"API de preços do fal (US$ {valor} por {unidade or 'unidade'})"
        add("video", "fal", endpoint, rotulo, tipo="pago", qualidade=q, velocidade=vel, usd=round(por_s, 4), unidade="s",
            preco_origem=origem_p, duracoes=dur, audio="veo" in endpoint,
            quadro=FAL_QUADRO[0], quadro_usd=(precos.get(FAL_QUADRO[0]) or (FAL_QUADRO[3],))[0])

    # OpenAI: análise, roteiro, Sora 2 e voz com instrução de tom
    for fin in ("analise", "roteiro"):
        add(fin, "openai", "gpt-4.1-mini", "GPT-4.1 mini", tipo="pago", qualidade=4, velocidade="rápido", usd=0.003,
            unidade="vídeo", preco_origem="estimativa (poucos milhares de tokens)", visao=True)
    add("video", "openai", "sora-2", "Sora 2", tipo="pago", qualidade=4, velocidade="lento", usd=0.10, unidade="s",
        preco_origem="tabela da OpenAI", duracoes=[4, 8, 12], audio=True, quadro="gpt-image-1", quadro_usd=0.063)
    add("voz", "openai", "gpt-4o-mini-tts", "Voz da OpenAI", tipo="pago", qualidade=4, velocidade="rápido", usd=0.015,
        unidade="min", preco_origem="tabela da OpenAI")

    # ElevenLabs: voz mais natural; cota gratuita mensal
    add("voz", "elevenlabs", "eleven_multilingual_v2", "ElevenLabs Multilingual v2", tipo="cota", qualidade=5,
        velocidade="rápido", usd=0.0, unidade="vídeo", preco_origem="cota mensal gratuita, depois créditos do plano")

    # Replicate: Kling 2.1 por imagem
    add("video", "replicate", "kwaivgi/kling-v2.1", "Kling 2.1 (Replicate)", tipo="pago", qualidade=3.5, velocidade="médio",
        usd=0.05, unidade="s", preco_origem="estimativa", duracoes=[5, 10], audio=False,
        quadro="black-forest-labs/flux-kontext-pro", quadro_usd=0.04)

    # OpenRouter: catálogo de vídeo ao vivo (preço por segundo do próprio OpenRouter); texto pago barato
    o_key = key_source(cookies, "openrouter")[0]
    if o_key:
        try:
            linhas = await asyncio.to_thread(PROVIDERS["openrouter"].catalog, "video")
            for row in linhas:
                for host in row["providers"]:
                    if "image_to_video" in host["modes"] and host.get("price_value"):
                        add("video", "openrouter", host["slug"], f"{row['label']} (OpenRouter)", tipo="pago",
                            qualidade=_qualidade_video(row["label"] + host["slug"]), velocidade="médio",
                            usd=float(host["price_value"]), unidade="s", preco_origem="catálogo do OpenRouter",
                            duracoes=[int(d) for d in host.get("durations") or [5]], audio=False)
        except ProviderError as exc:
            avisos.append(f"OpenRouter: {exc.message}")
    for fin in ("analise", "roteiro"):
        add(fin, "openrouter", "google/gemini-2.5-flash", "Gemini Flash (OpenRouter)", tipo="pago", qualidade=4,
            velocidade="rápido", usd=0.003, unidade="vídeo", preco_origem="estimativa", visao=True)
    add("roteiro", "groq", "llama-3.3-70b-versatile", "Llama 3.3 70B (Groq)", tipo="cota", qualidade=3,
        velocidade="muito rápido", usd=0.0, unidade="vídeo", preco_origem="plano gratuito com limites")

    for lista in out.values():
        for o in lista:
            o["compativel"] = True
            o["utilizavel"] = o["chave"]["tem"] and o["chave"]["estado"] != "recusada"
            o["disponibilidade"] = _disponibilidade(o)
    return {"finalidades": out, "avisos": avisos}


def _disponibilidade(o: dict) -> str:
    c, ultima = o["chave"], o.get("ultima")
    if not c["tem"]:
        return "Sem chave"
    if c["estado"] == "recusada":
        return "Chave recusada pelo provedor"
    if ultima and ultima.get("ok"):
        return "Funcionou na última geração"
    if ultima and not ultima.get("ok"):
        return "Falhou na última geração: " + (ultima.get("mensagem") or "")
    return "Chave validada (ainda não usada aqui)" if c["estado"] == "validada" else "Chave salva, não testada"


# ── modos ────────────────────────────────────────────────────────────────────────────────
def segundos_de_clipe(duracoes: Optional[list], quer: float) -> float:
    ds = sorted(float(d) for d in duracoes or [5])
    return next((d for d in ds if d >= quer - 0.25), ds[-1])


def custo_video(o: dict, duracao: int, com_quadros: bool) -> float:
    n = CENAS.get(duracao, 3)
    clipe = segundos_de_clipe(o.get("duracoes"), duracao / n + 0.3)
    total = n * clipe * float(o.get("usd") or 0)
    if com_quadros and o.get("quadro") and o.get("quadro_usd"):
        total += n * float(o["quadro_usd"])
    return round(total, 3)


def custo(o: Optional[dict], duracao: int, com_quadros: bool = False) -> float:
    if not o:
        return 0.0
    if o["finalidade"] == "video":
        return custo_video(o, duracao, com_quadros)
    if o.get("unidade") == "min":
        return round(float(o["usd"]) * duracao / 60, 4)
    return float(o.get("usd") or 0)


def _ordem(modo: str, fin: str):
    if fin == "video":
        if modo == "economico":
            return lambda o: (o["chave"]["estado"] != "validada", o["usd"] if o["qualidade"] >= 3 else 99, -o["qualidade"])
        if modo == "maxima":
            return lambda o: (-o["qualidade"], o["usd"])
        return lambda o: (-(o["qualidade"] >= 4), o["usd"], -o["qualidade"])
    if fin == "voz":
        pref = {"economico": ["gemini", "elevenlabs", "openai"], "equilibrado": ["elevenlabs", "gemini", "openai"],
                "maxima": ["elevenlabs", "openai", "gemini"]}[modo]
        return lambda o: (pref.index(o["provider_id"]) if o["provider_id"] in pref else 9, o["usd"])
    pref = ["gemini", "openai", "openrouter", "groq"]
    return lambda o: (pref.index(o["provider_id"]) if o["provider_id"] in pref else 9, -o["qualidade"])


def escolher(cat: dict, modo: str, duracao: int, orcamento: Optional[float], fixos: Optional[dict] = None) -> dict:
    """{finalidade: opção | None, quadros: bool, custo: total, avisos}: o que o modo usa, dentro do orçamento."""
    modo = modo if modo in MODOS else "equilibrado"
    fixos = fixos or {}
    fins = cat["finalidades"]
    escolha: dict = {"modo": modo, "avisos": []}
    for fin in ("analise", "roteiro", "voz"):
        lista = [o for o in fins[fin] if o["utilizavel"]]
        fixo = next((o for o in lista if o["id"] == fixos.get(fin)), None)
        escolha[fin] = fixo or (sorted(lista, key=_ordem(modo, fin))[0] if lista else None)
    quadros = modo != "economico"
    videos = [o for o in fins["video"] if o["utilizavel"]]
    fixo = next((o for o in videos if o["id"] == fixos.get("video")), None)
    candidatos = [fixo] if fixo else sorted(videos, key=_ordem(modo, "video"))
    resto = sum(custo(escolha[f], duracao) for f in ("analise", "roteiro", "voz"))
    escolhido = None
    for o in candidatos:
        for q in ([quadros, False] if quadros else [False]):
            if orcamento is None or custo(o, duracao, q) + resto <= orcamento + 1e-9 or fixo:
                escolhido, quadros = o, q
                break
        if escolhido:
            break
    if candidatos and not escolhido:
        barato = min(candidatos, key=lambda o: custo(o, duracao))
        escolha["avisos"].append(f"Nenhum modelo de vídeo cabe no orçamento de US$ {orcamento:.2f}. O mais barato "
                                 f"conectado ({barato['rotulo']}) custa cerca de US$ {custo(barato, duracao) + resto:.2f}.")
        escolhido, quadros = barato, False
        escolha["acima_do_orcamento"] = True
    escolha["video"] = escolhido
    escolha["quadros"] = bool(escolhido and quadros and escolhido.get("quadro"))
    escolha["custo"] = round(resto + custo(escolhido, duracao, escolha["quadros"]), 3)
    falta = [FINALIDADES[f] for f in ("analise", "roteiro", "video", "voz") if not escolha.get(f)]
    escolha["falta"] = falta
    return escolha
