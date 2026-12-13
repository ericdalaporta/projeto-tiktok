"""Criador de vídeos para o TikTok Shop: do print do produto ao MP4 vertical pronto para publicar.

Fluxo de um vídeo:
  1. print enviado → a IA multimodal lê o produto (nome, preço, características, benefícios) e onde está a foto dele;
  2. recorte da foto do produto (sem a interface do TikTok) e um quadro 9:16 com ele;
  3. roteiro com gancho, no estilo escolhido (ou escolhido pela IA), só com fatos do print;
  4. narração única em português do Brasil, dividida nas cenas pelas pausas da fala;
  5. cenas: quadro inicial (o produto, ou uma cena com o produto como referência) animado por um modelo de vídeo
     a partir da imagem;
  6. montagem 1080×1920 com a narração, o som ambiente baixo das cenas e legendas palavra a palavra.

Cada etapa guarda uma assinatura do que a gerou: mudar a fala refaz só a narração; mudar uma cena refaz só aquela
cena; a montagem é refeita quando algo mudou. Nada que custe dinheiro roda sem confirmação: /gerar recalcula o plano
e recusa (402) etapas pagas sem `confirmado` e um `max_usd` que cubra o total."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

import ias
import library
from common import error, json_body, key_of
from providers import PROVIDERS, ProviderError
from providers import _kit as kit
from saving import keep, publish_local

router = APIRouter()
log = logging.getLogger("open-higgsfield")
API = "/api/v"
W, H, FPS = 1080, 1920, 30
QW, QH = 720, 1280                     # quadros enviados aos modelos de vídeo
GEMINI_API = ias.GEMINI_API
FONTES = Path(__file__).resolve().parent / "web" / "app" / "fontes"

ESTILOS = {
    "auto": ("Automático", ""),
    "pov_casa": ("POV em casa", "First-person POV smartphone footage inside a typical Brazilian home (simple kitchen with "
                 "tiled backsplash, living room, bathroom or bedroom, natural daylight); the viewer's own hands use the product."),
    "ugc": ("UGC com apresentador", "A friendly Brazilian content creator in their 20s or 30s filming selfie-style at home, "
            "holding and showing the product to the camera; natural and casual, not a studio ad. The person does not talk "
            "(the voice is added later): they smile, point and react."),
    "maos": ("Demonstração com as mãos", "Close-up, hands-only demonstration on a table or kitchen counter: hands pick up, "
             "open, use and show the details of the product."),
    "unboxing": ("Unboxing", "Unboxing on a table at home: hands open a shipping package, reveal the product, take it out "
                 "and show it from a few angles."),
    "cinematico": ("Cinematográfico", "Cinematic product presentation: slow dolly or orbit moves, soft lifestyle lighting, "
                   "shallow depth of field, hero shots of the product."),
}
ETAPAS = {"analise": "Entendendo seu produto...", "roteiro": "Criando um gancho...",
          "narracao": "Gravando a narração...", "cenas": "Produzindo as cenas...", "montagem": "Finalizando seu vídeo..."}
CONFIG_PADRAO = {"modo": "equilibrado", "orcamento": 3.0, "voz": "feminina", "som_ambiente": True, "fixos": {}}

_lock = threading.Lock()
_running: dict[str, asyncio.Task] = {}
_parar: set[str] = set()


# ── armazenamento ────────────────────────────────────────────────────────────────────────
def _pasta() -> Path:
    p = library.data_dir() / "videos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _arquivo(vid: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", vid or ""):
        raise ProviderError("Vídeo não encontrado.", 404)
    return _pasta() / f"{vid}.json"


def carregar(vid: str) -> dict:
    try:
        v = json.loads(_arquivo(vid).read_text("utf-8"))
    except (OSError, ValueError):
        raise ProviderError("Vídeo não encontrado.", 404) from None
    if v.get("job", {}).get("rodando") and vid not in _running:
        v["job"].update(rodando=False, erro=v["job"].get("erro") or "A produção foi interrompida (o app foi fechado).")
    return v


def salvar(v: dict) -> None:
    v["atualizado"] = int(time.time())
    with _lock:
        tmp = _arquivo(v["id"]).with_suffix(".tmp")
        tmp.write_text(json.dumps(v, ensure_ascii=False), "utf-8")
        tmp.replace(_arquivo(v["id"]))


def config() -> dict:
    try:
        data = json.loads((library.data_dir() / "criador.json").read_text("utf-8"))
    except (OSError, ValueError):
        data = {}
    return {**CONFIG_PADRAO, **{k: v for k, v in data.items() if k in CONFIG_PADRAO}}


def salvar_config(data: dict) -> dict:
    atual = config()
    if data.get("modo") in ias.MODOS:
        atual["modo"] = data["modo"]
    if "orcamento" in data:
        try:
            atual["orcamento"] = max(0.0, min(100.0, float(data["orcamento"])))
        except (TypeError, ValueError):
            pass
    if data.get("voz") in ("feminina", "masculina"):
        atual["voz"] = data["voz"]
    if "som_ambiente" in data:
        atual["som_ambiente"] = bool(data["som_ambiente"])
    if isinstance(data.get("fixos"), dict):
        atual["fixos"] = {k: str(v) for k, v in data["fixos"].items() if k in ias.FINALIDADES and v}
    (library.data_dir() / "criador.json").write_text(json.dumps(atual, ensure_ascii=False), "utf-8")
    return atual


def _assina(*partes) -> str:
    return hashlib.sha1(json.dumps(partes, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def novo(print_url: str) -> dict:
    return {"id": uuid.uuid4().hex, "criado": int(time.time()), "print": print_url, "caixa": None, "produto_img": None,
            "quadro_base": None,
            "produto": {"nome": "", "preco": "", "preco_original": "", "caracteristicas": [], "beneficios": [],
                        "categoria": "", "avaliacao": "", "vendidos": "", "observacoes": ""},
            "analise": None, "estilo": "auto", "duracao": 15, "roteiro": None, "narracao": None, "render": None,
            "job": {}, "gasto": 0.0}


# ── ffmpeg ───────────────────────────────────────────────────────────────────────────────
def _exe(nome: str) -> str:
    """ffmpeg/ffprobe: o que vem junto do app (pasta ffmpeg ao lado do executável) ou o do sistema."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for pasta in (base / "ffmpeg", Path(sys.executable).resolve().parent / "ffmpeg"):
        achado = pasta / (nome + (".exe" if os.name == "nt" else ""))
        if achado.is_file():
            return str(achado)
    return shutil.which(nome) or nome


_SEM_JANELA = {"creationflags": 0x08000000} if os.name == "nt" else {}       # CREATE_NO_WINDOW


async def _rodar(*args: str, cwd: Optional[str] = None, timeout: float = 900) -> str:
    proc = await asyncio.create_subprocess_exec(*args, cwd=cwd, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.PIPE, **_SEM_JANELA)
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise ProviderError("A montagem demorou demais.", 504) from None
    if proc.returncode:
        raise ProviderError("ffmpeg: " + err.decode("utf-8", "replace").strip()[-300:], 500)
    return out.decode("utf-8", "replace") + err.decode("utf-8", "replace")


async def ff(*args: str, cwd: Optional[str] = None) -> str:
    return await _rodar(_exe("ffmpeg"), "-hide_banner", "-nostdin", "-y", *args, cwd=cwd)


async def sonda(path: Path) -> dict:
    out = await _rodar(_exe("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                       "-of", "json", str(path))
    data = json.loads(out[out.index("{"):])
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    return {"w": video.get("width"), "h": video.get("height"), "audio": any(s.get("codec_type") == "audio" for s in streams),
            "dur": float((data.get("format") or {}).get("duration") or 0)}


def ffmpeg_ok() -> bool:
    return Path(_exe("ffmpeg")).is_file() or bool(shutil.which(_exe("ffmpeg")))


# ── chamadas às IAs ──────────────────────────────────────────────────────────────────────
def _json_de(texto: str) -> dict:
    texto = re.sub(r"^```(?:json)?|```$", "", texto.strip(), flags=re.M).strip()
    i, j = texto.find("{"), texto.rfind("}")
    if i < 0 or j < i:
        raise ProviderError("A IA não devolveu dados no formato esperado. Tente de novo.", 502)
    try:
        return json.loads(texto[i:j + 1])
    except ValueError:
        raise ProviderError("A IA devolveu dados incompletos. Tente de novo.", 502) from None


async def perguntar(cookies: dict, opcao: dict, prompt: str, imagem: Optional[Path] = None,
                    temperatura: float = 0.4) -> dict:
    """Pergunta a um modelo de texto (com imagem, se houver) e devolve o JSON da resposta."""
    pid, modelo = opcao["provider_id"], opcao["modelo"]
    key = key_of(cookies, pid)
    if not key:
        raise ProviderError(f"Conecte {PROVIDERS[pid].name} em Inteligências artificiais.", 401)
    try:
        if pid == "gemini":
            partes: list = [{"text": prompt}]
            if imagem:
                partes.insert(0, {"inlineData": {"mimeType": library.content_type_of(imagem),
                                                 "data": base64.b64encode(imagem.read_bytes()).decode()}})
            data = await kit.ok_json("Google Gemini", "POST", f"{GEMINI_API}/models/{modelo}:generateContent",
                                     headers={"x-goog-api-key": key}, json={
                                         "contents": [{"role": "user", "parts": partes}],
                                         "generationConfig": {"responseMimeType": "application/json",
                                                              "temperature": temperatura}})
            textos = [p.get("text", "") for c in data.get("candidates") or []
                      for p in (c.get("content") or {}).get("parts") or [] if not p.get("thought")]
            if not "".join(textos).strip():
                motivo = ((data.get("promptFeedback") or {}).get("blockReason") or
                          ((data.get("candidates") or [{}])[0].get("finishReason")) or "")
                raise ProviderError(f"O Google não respondeu ({motivo or 'sem texto'}).", 502)
            resposta = _json_de("".join(textos))
        else:
            conteudo: list = [{"type": "text", "text": prompt}]
            if imagem:
                conteudo.append({"type": "image_url", "image_url": {
                    "url": kit.data_url(imagem, library.content_type_of(imagem))}})
            status, data = await PROVIDERS[pid].chat(key, {
                "model": modelo, "temperature": temperatura, "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": conteudo if imagem else prompt}]})
            if status >= 400:
                raise ProviderError(kit.message(PROVIDERS[pid].name, data, status), status)
            resposta = _json_de(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
    except ProviderError as exc:
        ias.registrar(opcao["id"], False, exc.message)
        raise
    ias.registrar(opcao["id"], True)
    return resposta


# ── 1. análise do print ──────────────────────────────────────────────────────────────────
PROMPT_ANALISE = """Você recebe um print (captura de tela) de um produto do TikTok Shop ou de outra loja.
Extraia APENAS o que está escrito ou claramente visível no print. Não invente nada: se algo não aparece, deixe vazio.

Responda só com JSON neste formato:
{
  "e_produto": true,
  "nome": "nome curto e claro do produto, como aparece (sem emojis)",
  "preco": "preço atual exatamente como aparece, com moeda, ou vazio",
  "preco_original": "preço riscado/anterior, se aparecer, ou vazio",
  "caracteristicas": ["características objetivas escritas no print: material, tamanho, capacidade, cor, itens inclusos..."],
  "beneficios": ["benefícios que o print afirma (ex.: 'não vaza', 'mantém gelado por 24 h'), com as palavras do print"],
  "categoria": "categoria do produto em poucas palavras (ex.: garrafa térmica, fone sem fio)",
  "avaliacao": "nota e número de avaliações se aparecerem, ou vazio",
  "vendidos": "quantidade vendida se aparecer, ou vazio",
  "aparencia": "descrição visual curta do produto (formato, cores, material aparente), para manter fidelidade",
  "caixa_produto": [ymin, xmin, ymax, xmax],
  "observacoes": "algo importante que a pessoa deve conferir, ou vazio"
}
"caixa_produto": retângulo da FOTO principal do produto no print, em coordenadas de 0 a 1000 (y de cima para baixo,
x da esquerda para a direita). Inclua o produto inteiro e exclua barras, botões, textos, preços e ícones da interface.
Se o print não mostrar um produto, responda {"e_produto": false, "observacoes": "o que aparece"}."""


async def analisar(v: dict, cookies: dict, escolha: dict) -> None:
    opcao = escolha.get("analise")
    if not opcao:
        raise ProviderError("Conecte uma IA para analisar o produto (o Google Gemini tem cota gratuita).", 401)
    path = library.file_path(v["print"])
    if not path:
        raise ProviderError("O print não está mais na pasta do app. Envie de novo.", 400)
    dados = await perguntar(cookies, opcao, PROMPT_ANALISE, path, temperatura=0.1)
    if dados.get("e_produto") is False:
        raise ProviderError("Não encontrei um produto nesse print. " + str(dados.get("observacoes") or ""), 422)
    p = v["produto"]
    for campo in ("nome", "preco", "preco_original", "categoria", "avaliacao", "vendidos", "observacoes", "aparencia"):
        p[campo] = str(dados.get(campo) or "").strip()[:300]
    for campo in ("caracteristicas", "beneficios"):
        p[campo] = [str(x).strip()[:200] for x in dados.get(campo) or [] if str(x).strip()][:10]
    caixa = dados.get("caixa_produto")
    v["caixa"] = _caixa_normal(caixa) if isinstance(caixa, list) and len(caixa) == 4 else None
    v["analise"] = {"modelo": opcao["id"], "em": int(time.time())}
    await recortar(v)


def _caixa_normal(c: list) -> Optional[dict]:
    try:
        y0, x0, y1, x1 = (max(0.0, min(1000.0, float(n))) / 1000 for n in c)
    except (TypeError, ValueError):
        return None
    if x1 - x0 < 0.05 or y1 - y0 < 0.05:
        return None
    return {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}


async def recortar(v: dict) -> None:
    """A foto do produto recortada do print, e o quadro 9:16 com ela sobre um fundo desfocado da própria foto."""
    path = library.file_path(v["print"])
    info = await sonda(path)
    iw, ih = info["w"] or 1, info["h"] or 1
    c = v.get("caixa") or {"x": 0, "y": 0, "w": 1, "h": 1}
    m = 0.004
    x0, y0 = max(0.0, c["x"] - m), max(0.0, c["y"] - m)
    x1, y1 = min(1.0, c["x"] + c["w"] + m), min(1.0, c["y"] + c["h"] + m)
    cw, ch = max(16, int((x1 - x0) * iw)) // 2 * 2, max(16, int((y1 - y0) * ih)) // 2 * 2
    work = tempfile.mkdtemp(prefix="criador-")
    try:
        await ff("-i", str(path), "-vf", f"crop={cw}:{ch}:{int(x0 * iw)}:{int(y0 * ih)}", "-frames:v", "1",
                 "produto.png", cwd=work)
        await ff("-i", "produto.png", "-filter_complex",
                 f"[0:v]split[a][b];[a]scale={QW}:{QH}:force_original_aspect_ratio=increase,crop={QW}:{QH},"
                 f"boxblur=28:2,eq=brightness=-0.04[fundo];[b]scale={int(QW * 0.9)}:{int(QH * 0.7)}:"
                 f"force_original_aspect_ratio=decrease[frente];[fundo][frente]overlay=(W-w)/2:(H-h)/2,setsar=1",
                 "-frames:v", "1", "quadro.png", cwd=work)
        v["produto_img"] = library.save_file(Path(work, "produto.png").read_bytes(), "image/png", "png")
        v["quadro_base"] = library.save_file(Path(work, "quadro.png").read_bytes(), "image/png", "png")
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ── 2. roteiro ───────────────────────────────────────────────────────────────────────────
def _fatos(v: dict) -> str:
    p = v["produto"]
    linhas = [f"Produto: {p['nome']}"]
    if p.get("categoria"):
        linhas.append(f"Categoria: {p['categoria']}")
    if p.get("preco"):
        linhas.append(f"Preço no print: {p['preco']}" + (f" (antes {p['preco_original']})" if p.get("preco_original") else ""))
    if p.get("caracteristicas"):
        linhas.append("Características: " + "; ".join(p["caracteristicas"]))
    if p.get("beneficios"):
        linhas.append("Benefícios afirmados no anúncio: " + "; ".join(p["beneficios"]))
    if p.get("avaliacao"):
        linhas.append(f"Avaliação mostrada: {p['avaliacao']}")
    if p.get("vendidos"):
        linhas.append(f"Vendidos (mostrado): {p['vendidos']}")
    if p.get("aparencia"):
        linhas.append(f"Aparência: {p['aparencia']}")
    return "\n".join(linhas)


def prompt_roteiro(v: dict) -> str:
    n = ias.CENAS.get(v["duracao"], 3)
    palavras = int(v["duracao"] * 2.4)
    estilo = v.get("estilo") or "auto"
    estilos = "\n".join(f'- "{k}": {d}' for k, (_, d) in ESTILOS.items() if k != "auto")
    pedido = (f'Use o estilo "{estilo}".' if estilo != "auto" else
              "Escolha o estilo visual que mais combina com este produto e com quem compraria ele.")
    return f"""Você é roteirista de vídeos curtos que vendem no TikTok Shop Brasil.
Escreva o roteiro de um vídeo vertical de cerca de {v['duracao']} segundos, com {n} cenas e cerca de {palavras} palavras
de narração no total, sobre este produto:

{_fatos(v)}

REGRAS (obrigatórias):
- Use só os fatos acima. Não invente características, medidas, preços, descontos, prazos, brindes, avaliações,
  depoimentos, resultados ou números. Se o preço não estiver acima, não fale de preço.
- Ninguém afirma ter usado o produto por um tempo nem conta resultados pessoais. Mostre o produto em uso.
- Português do Brasil falado, natural, frases curtas, segunda pessoa, como uma pessoa real gravando com o celular.
- Nada de clichês de propaganda: "você não vai acreditar", "imperdível", "revolucionário", "o melhor do mercado",
  "corre que é por tempo limitado", "compre já", "simplesmente incrível", "chegou o produto que".
- Cena 1 é o GANCHO: até 9 palavras, nos primeiros 2 segundos, que prendam a atenção (uma situação do dia a dia,
  uma pergunta direta ou algo visual surpreendente do próprio produto).
- Última cena: chamada leve para a compra, como "o link tá no carrinho" ou "toca no carrinho pra ver".
- A narração de cada cena deve caber no tempo dela (cerca de {v['duracao'] / n:.1f} s cada).

ESTILO VISUAL. {pedido} Estilos possíveis:
{estilos}

Responda só com JSON:
{{
  "estilo": "chave do estilo usado",
  "estrategia": "estratégia de venda em poucas palavras (ex.: problema e solução, demonstração, unboxing)",
  "titulo": "título curto do vídeo",
  "gancho": "texto curto para a tela na cena 1 (até 6 palavras)",
  "cenas": [
    {{
      "narracao": "o que a voz fala nesta cena",
      "texto_tela": "texto curto opcional na tela (até 5 palavras) ou vazio",
      "quadro": "produto" ou "cena",
      "cena": "em inglês: o primeiro quadro da cena (ambiente, pessoas/mãos, onde o produto está), se quadro = cena",
      "movimento": "em inglês: o que acontece e como a câmera se move nesta cena (ação física real com o produto)"
    }}
  ],
  "legenda_post": "texto para a descrição do post, sem inventar nada",
  "hashtags": ["#tiktokshop", "..."]
}}
"quadro": "produto" usa a foto do próprio produto como primeiro quadro (bom para mostrar detalhes);
"cena" cria um primeiro quadro com o produto num ambiente (bom para uso real, mãos, pessoas)."""


async def escrever_roteiro(v: dict, cookies: dict, escolha: dict) -> None:
    opcao = escolha.get("roteiro")
    if not opcao:
        raise ProviderError("Conecte uma IA para escrever o roteiro (o Google Gemini tem cota gratuita).", 401)
    if not v["produto"].get("nome"):
        raise ProviderError("Informe o nome do produto.", 400)
    dados = await perguntar(cookies, opcao, prompt_roteiro(v), temperatura=0.8)
    n = ias.CENAS.get(v["duracao"], 3)
    cenas = []
    for c in (dados.get("cenas") or [])[: n + 1]:
        if not isinstance(c, dict) or not str(c.get("narracao") or "").strip():
            continue
        cenas.append({"id": uuid.uuid4().hex[:10], "narracao": str(c["narracao"]).strip()[:400],
                      "texto_tela": str(c.get("texto_tela") or "").strip()[:60],
                      "quadro": "cena" if c.get("quadro") == "cena" else "produto",
                      "cena": str(c.get("cena") or "").strip()[:600], "movimento": str(c.get("movimento") or "").strip()[:600],
                      "imagem": None, "clipe": None, "erro": ""})
    if len(cenas) < 2:
        raise ProviderError("A IA não devolveu um roteiro completo. Tente de novo.", 502)
    estilo = dados.get("estilo") if dados.get("estilo") in ESTILOS else (v.get("estilo") or "auto")
    v["roteiro"] = {"estilo": estilo if estilo != "auto" else "maos", "estrategia": str(dados.get("estrategia") or "")[:80],
                    "titulo": str(dados.get("titulo") or v["produto"]["nome"])[:80],
                    "gancho": str(dados.get("gancho") or "").strip()[:60], "cenas": cenas,
                    "legenda_post": str(dados.get("legenda_post") or "")[:1500],
                    "hashtags": [str(h)[:40] for h in dados.get("hashtags") or [] if str(h).startswith("#")][:8],
                    "modelo": opcao["id"]}
    v["narracao"] = None
    v["render"] = None


# ── 3. narração ──────────────────────────────────────────────────────────────────────────
TOM = ("Fale em português do Brasil, com naturalidade, como uma pessoa real gravando um vídeo para o TikTok: ritmo ágil, "
       "tom de conversa, entusiasmo na medida, sem soar como locutor de comercial")


def texto_narrado(v: dict) -> str:
    return "\n".join(c["narracao"].strip() for c in v["roteiro"]["cenas"])


def assinatura_narracao(v: dict, voz: Optional[dict], genero: str) -> str:
    return _assina(texto_narrado(v), voz and voz["id"], genero)


async def narrar(v: dict, cookies: dict, escolha: dict, genero: str) -> None:
    opcao = escolha.get("voz")
    if not opcao:
        raise ProviderError("Conecte uma IA de voz (o Google Gemini tem cota gratuita).", 401)
    pid, modelo = opcao["provider_id"], opcao["modelo"]
    key = key_of(cookies, pid)
    voz = ias.VOZES.get(pid, {}).get(genero) or ias.VOZES.get(pid, {}).get("feminina", "")
    texto = texto_narrado(v)
    try:
        if pid == "openai":
            conteudo, tipo = await kit.ok_bytes("OpenAI", "POST", "https://api.openai.com/v1/audio/speech",
                                                headers={"Authorization": f"Bearer {key}"},
                                                json={"model": modelo, "voice": voz, "input": texto, "instructions": TOM + ".",
                                                      "response_format": "mp3"})
            url = library.save_file(conteudo, tipo or "audio/mpeg", "mp3")
        else:
            falar = f"{TOM}:\n{texto}" if pid == "gemini" else texto
            url = await keep(await PROVIDERS[pid].speech(key, modelo, voz, falar), "mp3")
    except ProviderError as exc:
        ias.registrar(opcao["id"], False, exc.message)
        raise
    ias.registrar(opcao["id"], True)
    path = library.file_path(url)
    dur = (await sonda(path))["dur"]
    alvo = v["duracao"] + 2.5
    if dur > alvo:                       # fala longa demais: acelera um pouco, sem mudar o tom
        fator = min(1.18, dur / alvo)
        work = tempfile.mkdtemp(prefix="criador-")
        try:
            await ff("-i", str(path), "-af", f"atempo={fator:.3f}", "-c:a", "libmp3lame", "-b:a", "192k", "rapida.mp3", cwd=work)
            url = library.save_file(Path(work, "rapida.mp3").read_bytes(), "audio/mpeg", "mp3")
            path = library.file_path(url)
            dur = (await sonda(path))["dur"]
        finally:
            shutil.rmtree(work, ignore_errors=True)
    pausas = await silencios(path)
    v["narracao"] = {"url": url, "dur": dur, "pausas": pausas, "sig": assinatura_narracao(v, opcao, genero),
                     "modelo": opcao["id"], "voz": voz}
    v["narracao"]["limites"] = dividir(v, dur, pausas)


async def silencios(path: Path) -> list[list[float]]:
    out = await ff("-i", str(path), "-af", "silencedetect=noise=-33dB:d=0.16", "-f", "null", "-")
    inicios = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    fins = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    return [[a, b] for a, b in zip(inicios, fins)]


def dividir(v: dict, dur: float, pausas: list) -> list[dict]:
    """Início, fim da fala e fim de cada cena na narração: cada fronteira vai para a pausa mais próxima do ponto em que
    o texto daquela cena termina (proporção de letras)."""
    cenas = v["roteiro"]["cenas"]
    pesos = [len(c["narracao"]) + 8 for c in cenas]
    total = sum(pesos)
    fala_ini = pausas[0][1] if pausas and pausas[0][0] < 0.05 else 0.0
    fala_fim = pausas[-1][0] if pausas and pausas[-1][1] >= dur - 0.05 else dur
    span = max(0.5, fala_fim - fala_ini)
    meio = [p for p in pausas if p[0] > fala_ini + 0.3 and p[1] < fala_fim - 0.3]
    limites, acumulado, inicio, usadas = [], 0.0, 0.0, set()
    for i, c in enumerate(cenas):
        acumulado += pesos[i]
        if i == len(cenas) - 1:
            fim_fala, fim = fala_fim, dur + 0.45
        else:
            esperado = fala_ini + span * acumulado / total
            perto = [(abs((p[0] + p[1]) / 2 - esperado), k) for k, p in enumerate(meio)
                     if k not in usadas and (p[0] + p[1]) / 2 > inicio + 0.6]
            perto.sort()
            if perto and perto[0][0] < 1.3:
                k = perto[0][1]
                usadas.add(k)
                fim_fala, fim = meio[k][0], (meio[k][0] + meio[k][1]) / 2
            else:
                fim_fala = fim = esperado
        limites.append({"ini": round(inicio, 3), "fala_fim": round(fim_fala, 3), "fim": round(fim, 3)})
        inicio = fim
    return limites


# ── 4. cenas ─────────────────────────────────────────────────────────────────────────────
REGRAS_IMAGEM = ("Use the product from the reference image exactly as it is: same shape, proportions, colors, materials, "
                 "logo and printed text. Do not add other products, brands, text, captions or watermarks. Photorealistic "
                 "vertical 9:16 smartphone photo, natural light, real everyday setting in Brazil.")
REGRAS_VIDEO = ("Realistic smartphone footage, natural light, physically plausible motion and hand interaction. Keep the "
                "product identical to the first frame (shape, colors, logo, text) for the whole clip. No on-screen text, no "
                "subtitles, no watermark, no logos added. Ambient sound only, nobody speaks.")


def assinatura_cena(v: dict, cena: dict, escolha: dict) -> str:
    video = escolha.get("video")
    quadro = escolha.get("quadros") and cena["quadro"] == "cena"
    del video                    # trocar de modelo não torna as cenas prontas "velhas": só o conteúdo conta
    return _assina(cena["movimento"], cena["cena"] if quadro else "", v.get("produto_img"), v["roteiro"]["estilo"])


async def quadro_da_cena(v: dict, cena: dict, cookies: dict, escolha: dict) -> str:
    """O primeiro quadro da cena: a foto do produto em 9:16, ou uma cena criada com o produto como referência."""
    video = escolha.get("video")
    if not (escolha.get("quadros") and cena["quadro"] == "cena" and video and video.get("quadro") and cena["cena"]):
        return v["quadro_base"]
    if cena.get("imagem") and cena["imagem"].get("sig") == _assina(cena["cena"], video["quadro"], v["produto_img"]):
        return cena["imagem"]["url"]
    pid = video["provider_id"]
    provider, key = PROVIDERS[pid], key_of(cookies, pid)
    estilo = ESTILOS.get(v["roteiro"]["estilo"], ("", ""))[1]
    corpo = {"model": video["quadro"], "prompt": f"{cena['cena']}. {estilo} {REGRAS_IMAGEM}"[:2000], "aspect_ratio": "9:16",
             "n": 1, "input_references": [{"type": "image_url", "image_url": {"url": v["produto_img"]}}]}
    oid = f"{pid}:{video['quadro']}"
    try:
        saidas = await provider.generate_image(key, await publish_local(provider, key, corpo, {}))
        if not saidas:
            raise ProviderError("O modelo não devolveu imagem.", 502)
        bruto = await keep(saidas[0], "png")
    except ProviderError as exc:
        ias.registrar(oid, False, exc.message)
        raise
    ias.registrar(oid, True)
    v["gasto"] = round(v.get("gasto", 0) + float(video.get("quadro_usd") or 0), 4)
    work = tempfile.mkdtemp(prefix="criador-")
    try:
        await ff("-i", str(library.file_path(bruto)), "-vf",
                 f"scale={QW}:{QH}:force_original_aspect_ratio=increase,crop={QW}:{QH},setsar=1", "-frames:v", "1",
                 "q.png", cwd=work)
        url = library.save_file(Path(work, "q.png").read_bytes(), "image/png", "png")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    cena["imagem"] = {"url": url, "sig": _assina(cena["cena"], video["quadro"], v["produto_img"])}
    return url


def _segundos_cena(v: dict, i: int) -> float:
    limites = (v.get("narracao") or {}).get("limites") or []
    if i < len(limites):
        return limites[i]["fim"] - limites[i]["ini"]
    return v["duracao"] / max(1, len(v["roteiro"]["cenas"]))


async def fazer_cena(v: dict, i: int, cookies: dict, escolha: dict) -> None:
    cena = v["roteiro"]["cenas"][i]
    video = escolha.get("video")
    if not video:
        raise ProviderError("Conecte um provedor de vídeo em Inteligências artificiais.", 401)
    quadro = await quadro_da_cena(v, cena, cookies, escolha)
    estilo = ESTILOS.get(v["roteiro"]["estilo"], ("", ""))[1]
    aparencia = v["produto"].get("aparencia") or v["produto"].get("nome")
    prompt = f"{cena['movimento']}. {estilo} The product: {aparencia}. {REGRAS_VIDEO}"[:2400]
    segundos = ias.segundos_de_clipe(video.get("duracoes"), _segundos_cena(v, i))
    pid = video["provider_id"]
    provider, key = PROVIDERS[pid], key_of(cookies, pid)
    if not key:
        raise ProviderError(f"Conecte {provider.name} em Inteligências artificiais.", 401)
    corpo = {"model": video["modelo"], "prompt": prompt, "aspect_ratio": "9:16", "duration_secs": segundos,
             "resolution": "720p", "start_image_url": quadro, "negative_prompt": "text, subtitles, watermark, logo change, "
             "distorted product, extra products, deformed hands, blurry"}
    try:
        job = await provider.start_video(key, await publish_local(provider, key, corpo, {}))
        saida = None
        for _ in range(240):                     # até 20 minutos
            await asyncio.sleep(5)
            if v["id"] in _parar:
                raise ProviderError("Produção interrompida.", 499)
            estado = await provider.video_status(key, job)
            if estado.state == "done" and estado.outputs:
                saida = estado.outputs[0]
                break
            if estado.state == "failed":
                raise ProviderError(estado.error or "O vídeo da cena falhou.", 502)
        if saida is None:
            raise ProviderError("O vídeo da cena demorou demais.", 504)
        url = await keep(saida, "mp4")
    except ProviderError as exc:
        if exc.status != 499:
            ias.registrar(video["id"], False, exc.message)
        raise
    ias.registrar(video["id"], True)
    v["gasto"] = round(v.get("gasto", 0) + segundos * float(video.get("usd") or 0), 4)
    info = await sonda(library.file_path(url))
    cena["clipe"] = {"url": url, "dur": info["dur"], "audio": info["audio"], "sig": assinatura_cena(v, cena, escolha),
                     "modelo": video["id"], "arquivo": False}
    cena["erro"] = ""


# ── 5. montagem ──────────────────────────────────────────────────────────────────────────
def _tempo_ass(t: float) -> str:
    cs = int(round(max(0.0, t) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _limpo(t: str) -> str:
    return t.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def blocos(texto: str, ini: float, fim: float) -> list[dict]:
    """A fala em blocos de até 3 palavras, com o tempo de cada palavra (proporcional às letras)."""
    palavras = texto.split()
    grupos, atual = [], []
    for p in palavras:
        if atual and (len(atual) >= 3 or len(" ".join(atual + [p])) > 20):
            grupos.append(atual)
            atual = []
        atual.append(p)
        if re.search(r"[.!?…:;,]$", p):
            grupos.append(atual)
            atual = []
    if atual:
        grupos.append(atual)
    total = sum(len(p) + 1.5 for g in grupos for p in g) or 1
    span = max(0.4, fim - ini)
    out, t = [], ini
    for g in grupos:
        tempos = []
        for p in g:
            d = span * (len(p) + 1.5) / total
            tempos.append((t, t + d))
            t += d
        out.append({"palavras": g, "tempos": tempos, "ini": tempos[0][0], "fim": tempos[-1][1]})
    return out


def legendas_ass(grupos: list[dict], telas: list[dict], fonte: str) -> str:
    linhas = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0",
              "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
              "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
              "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
              "MarginR, MarginV, Encoding",
              f"Style: Fala,{fonte},92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,3,2,70,70,560,1",
              f"Style: Tela,{fonte},74,&H00111111,&H00111111,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,0,0,3,20,0,8,90,90,250,1",
              "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for g in grupos:
        for j, (a, b) in enumerate(g["tempos"]):
            fim = g["fim"] if j == len(g["tempos"]) - 1 else b
            texto = " ".join(("{\\c&H00F0FF&}" + _limpo(p.upper()) + "{\\c&HFFFFFF&}") if k == j else _limpo(p.upper())
                             for k, p in enumerate(g["palavras"]))
            linhas.append(f"Dialogue: 0,{_tempo_ass(a)},{_tempo_ass(fim)},Fala,,0,0,0,,{texto}")
    for t in telas:
        linhas.append(f"Dialogue: 1,{_tempo_ass(t['ini'])},{_tempo_ass(t['fim'])},Tela,,0,0,0,,{_limpo(t['texto'])}")
    return "\n".join(linhas) + "\n"


def srt(grupos: list[dict]) -> str:
    def t(x: float) -> str:
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{i}\n{t(g['ini'])} --> {t(g['fim'])}\n{' '.join(g['palavras'])}\n" for i, g in enumerate(grupos, 1))


def assinatura_render(v: dict) -> str:
    cenas = v["roteiro"]["cenas"] if v.get("roteiro") else []
    return _assina([(c.get("clipe") or {}).get("url") for c in cenas], [c["texto_tela"] for c in cenas],
                   (v.get("narracao") or {}).get("url"), (v.get("roteiro") or {}).get("gancho"), config()["som_ambiente"])


async def montar(v: dict) -> None:
    if not ffmpeg_ok():
        raise ProviderError("O ffmpeg não foi encontrado. Reinstale o aplicativo.", 500)
    cenas, narr = v["roteiro"]["cenas"], v.get("narracao")
    if not narr:
        raise ProviderError("Falta a narração.", 400)
    faltando = [str(i + 1) for i, c in enumerate(cenas) if not (c.get("clipe") and library.file_path(c["clipe"]["url"]))]
    if faltando:
        raise ProviderError("Faltam as cenas " + ", ".join(faltando) + ".", 400)
    limites = narr["limites"]
    ambiente = config()["som_ambiente"]
    work = tempfile.mkdtemp(prefix="criador-")
    try:
        segs, grupos, telas = [], [], []
        for i, c in enumerate(cenas):
            lim = limites[i] if i < len(limites) else {"ini": i * 3.0, "fala_fim": i * 3.0 + 2.8, "fim": i * 3.0 + 3}
            alvo = max(0.6, lim["fim"] - lim["ini"])
            clipe = library.file_path(c["clipe"]["url"])
            dur = c["clipe"].get("dur") or (await sonda(clipe))["dur"] or alvo
            lento = min(1.3, max(1.0, alvo / dur))
            sobra = max(0.0, alvo - dur * lento)
            vf = (f"setpts={lento:.4f}*PTS,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
                  f"tpad=stop_mode=clone:stop_duration={sobra + 0.1:.3f},setsar=1,format=yuv420p")
            if ambiente and c["clipe"].get("audio"):
                ain, af = [], f"atempo={1 / lento:.4f},volume=0.14,aresample=44100,aformat=channel_layouts=stereo,apad"
                amap = "0:a:0"
            else:
                ain, af, amap = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"], "anull", "1:a:0"
            seg = f"s{i:02d}.mp4"
            await ff("-i", str(clipe), *ain, "-map", "0:v:0", "-map", amap, "-vf", vf, "-af", af, "-t", f"{alvo:.3f}",
                     "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k",
                     "-ar", "44100", "-ac", "2", seg, cwd=work)
            segs.append(seg)
            grupos += blocos(c["narracao"], lim["ini"] + 0.03, lim["fala_fim"])
            texto = (v["roteiro"].get("gancho") if i == 0 else "") or c.get("texto_tela") or ""
            if texto.strip():
                telas.append({"ini": lim["ini"], "fim": lim["ini"] + min(alvo, 2.8 if i else alvo), "texto": texto.strip()})
        Path(work, "lista.txt").write_text("".join(f"file '{s}'\n" for s in segs), "utf-8")
        await ff("-f", "concat", "-safe", "0", "-i", "lista.txt", "-c", "copy", "juntas.mp4", cwd=work)
        fonte = "Poppins ExtraBold" if (FONTES / "Poppins-ExtraBold.ttf").is_file() else "Arial"
        Path(work, "legendas.ass").write_text(legendas_ass(grupos, telas, fonte), "utf-8")
        if FONTES.is_dir():
            shutil.copytree(FONTES, Path(work, "fontes"))
        filtro = "subtitles=legendas.ass:fontsdir=fontes" if FONTES.is_dir() else "subtitles=legendas.ass"
        await ff("-i", "juntas.mp4", "-i", str(library.file_path(narr["url"])), "-filter_complex",
                 f"[0:v]{filtro}[v];[1:a]aresample=44100,aformat=channel_layouts=stereo,apad[voz];"
                 f"[0:a][voz]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
                 "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high",
                 "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "final.mp4", cwd=work)
        info = await sonda(Path(work, "final.mp4"))
        url = library.save_file(Path(work, "final.mp4").read_bytes(), "video/mp4", "mp4")
        await ff("-ss", "0.8", "-i", "final.mp4", "-frames:v", "1", "-vf", "scale=360:-2", "capa.jpg", cwd=work)
        capa = library.save_file(Path(work, "capa.jpg").read_bytes(), "image/jpeg", "jpg")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    v["render"] = {"url": url, "capa": capa, "dur": round(info["dur"], 2), "w": info["w"], "h": info["h"],
                   "srt": srt(grupos), "sig": assinatura_render(v), "em": int(time.time())}


# ── plano e custo ────────────────────────────────────────────────────────────────────────
async def escolher(v: dict, cookies: dict) -> dict:
    cfg = config()
    cat = await ias.opcoes(cookies)
    fixos = {**cfg.get("fixos", {}), **(v.get("fixos") or {})}
    return ias.escolher(cat, v.get("modo") or cfg["modo"], v["duracao"], cfg["orcamento"], fixos)


def plano(v: dict, escolha: dict, pedido: list) -> list[dict]:
    """Itens que /gerar vai executar, com custo estimado. `pedido`: [] = o que falta; ou [{etapa, cena?}]."""
    cfg = config()
    itens: list[dict] = []
    forcar = {(p.get("etapa"), p.get("cena")) for p in pedido}

    def item(etapa: str, rotulo: str, opcao: Optional[dict], usd: float, cena: Optional[str] = None) -> None:
        itens.append({"etapa": etapa, "cena": cena, "rotulo": rotulo, "usd": round(usd, 4),
                      "tipo": (opcao or {}).get("tipo", "local"), "ia": (opcao or {}).get("rotulo", "Neste computador"),
                      "provedor": (opcao or {}).get("provedor", "")})
    if not v.get("analise") or ("analise", None) in forcar:
        item("analise", "Entender o produto", escolha.get("analise"), ias.custo(escolha.get("analise"), v["duracao"]))
    novo_roteiro = not v.get("roteiro") or ("roteiro", None) in forcar
    if novo_roteiro:
        item("roteiro", "Roteiro e gancho", escolha.get("roteiro"), ias.custo(escolha.get("roteiro"), v["duracao"]))
    voz = escolha.get("voz")
    if novo_roteiro or ("narracao", None) in forcar or not v.get("narracao") or \
            v["narracao"].get("sig") != assinatura_narracao(v, voz, cfg["voz"]):
        item("narracao", "Narração", voz, ias.custo(voz, v["duracao"]))
    video = escolha.get("video")
    n = ias.CENAS.get(v["duracao"], 3)
    cenas = v["roteiro"]["cenas"] if v.get("roteiro") and not novo_roteiro else [None] * n
    for i, c in enumerate(cenas):
        sid = c["id"] if c else None
        refazer = novo_roteiro or ("cena", sid) in forcar or not (c and c.get("clipe")) or \
            (not c["clipe"].get("arquivo") and c["clipe"].get("sig") != assinatura_cena(v, c, escolha))
        if not refazer:
            continue
        segundos = ias.segundos_de_clipe((video or {}).get("duracoes"), _segundos_cena(v, i) if c else v["duracao"] / n)
        usd = segundos * float((video or {}).get("usd") or 0)
        quadro = escolha.get("quadros") and video and video.get("quadro") and (c is None or c["quadro"] == "cena")
        if quadro:
            usd += float(video.get("quadro_usd") or 0) * (0.6 if c is None else 1)    # sem roteiro: ~60% das cenas
        item("cena", f"Cena {i + 1} · vídeo de {segundos:g} s", video, usd, sid)
    item("montagem", "Montagem do vídeo (neste computador)", None, 0.0)
    return itens


def total(itens: list[dict]) -> dict:
    usd = round(sum(i["usd"] for i in itens), 3)
    return {"usd": usd, "pago": any(i["tipo"] == "pago" and i["usd"] > 0 for i in itens),
            "precisa_confirmar": usd > 0}


# ── execução ─────────────────────────────────────────────────────────────────────────────
def _job(v: dict, **campos) -> None:
    v["job"] = {**(v.get("job") or {}), **campos}
    salvar(v)


async def executar(vid: str, pedido: list, cookies: dict, escolha: dict) -> None:
    v = carregar(vid)
    cfg = config()
    itens = plano(v, escolha, pedido)
    etapas = {i["etapa"] for i in itens}
    cenas_pedidas = {i["cena"] for i in itens if i["etapa"] == "cena"}
    _job(v, rodando=True, erro="", etapa="", mensagem="", feito=0, total=len(itens), inicio=int(time.time()))
    try:
        if "analise" in etapas:
            _job(v, etapa="analise", mensagem=ETAPAS["analise"])
            await analisar(v, cookies, escolha)
            salvar(v)
        if "roteiro" in etapas:
            _job(v, etapa="roteiro", mensagem=ETAPAS["roteiro"])
            await escrever_roteiro(v, cookies, escolha)
            cenas_pedidas = {c["id"] for c in v["roteiro"]["cenas"]}
            salvar(v)
        if "narracao" in etapas or "roteiro" in etapas:
            _job(v, etapa="narracao", mensagem=ETAPAS["narracao"])
            await narrar(v, cookies, escolha, cfg["voz"])
            salvar(v)
        if v["id"] in _parar:
            raise ProviderError("Produção interrompida.", 499)
        if cenas_pedidas or None in cenas_pedidas:
            _job(v, etapa="cenas", mensagem=ETAPAS["cenas"])
            vagas = asyncio.Semaphore(3)
            erros: list[str] = []

            async def uma(i: int, c: dict) -> None:
                async with vagas:
                    if v["id"] in _parar:
                        return
                    try:
                        await fazer_cena(v, i, cookies, escolha)
                    except ProviderError as exc:
                        c["erro"] = exc.message
                        erros.append(f"Cena {i + 1}: {exc.message}")
                    salvar(v)
            await asyncio.gather(*(uma(i, c) for i, c in enumerate(v["roteiro"]["cenas"])
                                   if c["id"] in cenas_pedidas or None in cenas_pedidas))
            if erros:
                raise ProviderError(erros[0], 502)
        if v["id"] in _parar:
            raise ProviderError("Produção interrompida.", 499)
        _job(v, etapa="montagem", mensagem=ETAPAS["montagem"])
        await montar(v)
        _job(v, rodando=False, etapa="pronto", mensagem="Seu vídeo está pronto!", feito=len(itens))
    except ProviderError as exc:
        _job(v, rodando=False, erro=exc.message, mensagem="")
    except Exception as exc:                      # um erro inesperado não pode deixar o vídeo "produzindo" para sempre
        log.exception("criador: falha inesperada")
        _job(v, rodando=False, erro=f"Erro inesperado: {exc}", mensagem="")
    finally:
        _running.pop(vid, None)
        _parar.discard(vid)


def _iniciar(vid: str, coro) -> None:
    _running[vid] = asyncio.get_running_loop().create_task(coro)


def _ocupado(v: dict) -> None:
    if v["id"] in _running:
        raise ProviderError("Espere a produção atual terminar.", 409)


def publico(v: dict) -> dict:
    out = dict(v)
    out["job"] = {**(v.get("job") or {}), "rodando": v["id"] in _running}
    out["atual"] = bool(v.get("render") and v.get("roteiro") and v["render"].get("sig") == assinatura_render(v))
    return out


# ── rotas ────────────────────────────────────────────────────────────────────────────────
@router.get(API + "/estado")
async def estado(request: Request):
    cfg = config()
    cat = await ias.opcoes(dict(request.cookies))
    for lista in cat["finalidades"].values():
        for o in lista:
            o["custo15"] = ias.custo(o, 15)
            if o["finalidade"] == "video":
                o["custo15_quadros"] = ias.custo(o, 15, True)
    modos = {m: ias.escolher(cat, m, 15, cfg["orcamento"], cfg.get("fixos")) for m in ias.MODOS}
    return {"config": cfg, "estilos": {k: n for k, (n, _) in ESTILOS.items()}, "duracoes": list(ias.CENAS),
            "modos": ias.MODOS, "finalidades": ias.FINALIDADES, "ias": cat, "escolhas": modos, "ffmpeg": ffmpeg_ok()}


@router.post(API + "/config")
async def mudar_config(request: Request):
    return salvar_config(await json_body(request))


@router.get(API + "/videos")
async def listar():
    out = []
    for f in sorted(_pasta().glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            v = carregar(f.stem)
        except ProviderError:
            continue
        out.append({"id": v["id"], "nome": v["produto"].get("nome") or "Produto sem nome", "criado": v["criado"],
                    "atualizado": v.get("atualizado", v["criado"]), "capa": (v.get("render") or {}).get("capa"),
                    "print": v["print"], "video": (v.get("render") or {}).get("url"),
                    "dur": (v.get("render") or {}).get("dur"), "rodando": v["id"] in _running,
                    "erro": (v.get("job") or {}).get("erro") or ""})
    return {"videos": out}


@router.post(API + "/videos")
async def criar(request: Request):
    """Recebe o print (já enviado em /studio/api/uploads) e começa a análise, que é gratuita ou quase."""
    body = await json_body(request)
    url = str(body.get("print") or "")
    path = library.file_path(url)
    if not path or not library.content_type_of(path).startswith("image/"):
        return error(400, "Envie a imagem do print do produto.")
    v = novo(url)
    if body.get("estilo") in ESTILOS:
        v["estilo"] = body["estilo"]
    if body.get("duracao") in ias.CENAS:
        v["duracao"] = body["duracao"]
    salvar(v)
    escolha = await escolher(v, dict(request.cookies))
    if not escolha.get("analise"):
        await recortar(v)
        v["job"] = {"rodando": False, "erro": "Conecte uma IA para ler o produto automaticamente (o Google Gemini tem "
                    "cota gratuita), ou preencha os dados à mão.", "precisa_ia": True}
        salvar(v)
        return publico(v)
    _job(v, rodando=True, etapa="analise", mensagem=ETAPAS["analise"], erro="")

    async def so_analise() -> None:
        try:
            await analisar(v, dict(request.cookies), escolha)
            _job(v, rodando=False, etapa="analisado", mensagem="")
        except ProviderError as exc:
            if not v.get("quadro_base"):
                try:
                    await recortar(v)
                except ProviderError:
                    pass
            _job(v, rodando=False, erro=exc.message, mensagem="")
        finally:
            _running.pop(v["id"], None)
    _iniciar(v["id"], so_analise())
    return publico(v)


@router.get(API + "/videos/{vid}")
async def ver(vid: str):
    return publico(carregar(vid))


@router.delete(API + "/videos/{vid}")
async def apagar(vid: str):
    v = carregar(vid)
    _ocupado(v)
    _arquivo(vid).unlink(missing_ok=True)
    return {"ok": True}


@router.patch(API + "/videos/{vid}")
async def editar(request: Request, vid: str):
    v = carregar(vid)
    _ocupado(v)
    body = await json_body(request)
    p = body.get("produto")
    if isinstance(p, dict):
        for campo in ("nome", "preco", "preco_original", "categoria", "avaliacao", "vendidos", "aparencia"):
            if campo in p:
                v["produto"][campo] = str(p[campo] or "").strip()[:300]
        for campo in ("caracteristicas", "beneficios"):
            if isinstance(p.get(campo), list):
                v["produto"][campo] = [str(x).strip()[:200] for x in p[campo] if str(x).strip()][:10]
    if body.get("estilo") in ESTILOS:
        v["estilo"] = body["estilo"]
    if body.get("duracao") in ias.CENAS and body["duracao"] != v["duracao"]:
        v["duracao"] = body["duracao"]
        v["roteiro"], v["narracao"] = None, None      # outra duração pede outro roteiro
    if body.get("modo") in ias.MODOS:
        v["modo"] = body["modo"]
    if isinstance(body.get("fixos"), dict):
        v["fixos"] = {k: str(x) for k, x in body["fixos"].items() if k in ias.FINALIDADES and x}
    if isinstance(body.get("caixa"), dict):
        c = body["caixa"]
        try:
            caixa = {k: max(0.0, min(1.0, float(c[k]))) for k in ("x", "y", "w", "h")}
        except (KeyError, TypeError, ValueError):
            return error(400, "Recorte inválido.")
        if caixa["w"] > 0.03 and caixa["h"] > 0.03:
            v["caixa"] = caixa
            await recortar(v)
    r = body.get("roteiro")
    if isinstance(r, dict) and v.get("roteiro"):
        for campo in ("gancho", "titulo", "legenda_post"):
            if campo in r:
                v["roteiro"][campo] = str(r[campo] or "")[:1500 if campo == "legenda_post" else 80]
        for c in r.get("cenas") or []:
            alvo = next((x for x in v["roteiro"]["cenas"] if x["id"] == c.get("id")), None)
            if alvo:
                for campo, limite in (("narracao", 400), ("texto_tela", 60), ("movimento", 600), ("cena", 600)):
                    if campo in c:
                        alvo[campo] = str(c[campo] or "").strip()[:limite]
                if c.get("quadro") in ("produto", "cena"):
                    alvo["quadro"] = c["quadro"]
    salvar(v)
    return publico(v)


@router.post(API + "/videos/{vid}/cenas/{sid}/arquivo")
async def trocar_por_arquivo(request: Request, vid: str, sid: str):
    """Substitui o vídeo de uma cena por um arquivo da pessoa (vídeo ou foto)."""
    v = carregar(vid)
    _ocupado(v)
    url = str((await json_body(request)).get("url") or "")
    path = library.file_path(url)
    cena = next((c for c in (v.get("roteiro") or {}).get("cenas") or [] if c["id"] == sid), None)
    if not cena or not path:
        return error(400, "Envie um vídeo ou uma foto.")
    tipo = library.content_type_of(path)
    if tipo.startswith("image/"):
        work = tempfile.mkdtemp(prefix="criador-")
        try:
            await ff("-loop", "1", "-framerate", str(FPS), "-i", str(path), "-t", "6", "-vf",
                     f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,format=yuv420p",
                     "-c:v", "libx264", "-preset", "veryfast", "foto.mp4", cwd=work)
            url = library.save_file(Path(work, "foto.mp4").read_bytes(), "video/mp4", "mp4")
            path = library.file_path(url)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    elif not tipo.startswith("video/"):
        return error(400, "Envie um vídeo ou uma foto.")
    info = await sonda(path)
    cena["clipe"] = {"url": url, "dur": info["dur"], "audio": info["audio"], "sig": "", "modelo": "arquivo", "arquivo": True}
    cena["erro"] = ""
    salvar(v)
    return publico(v)


@router.post(API + "/videos/{vid}/plano")
async def ver_plano(request: Request, vid: str):
    v = carregar(vid)
    body = await json_body(request)
    escolha = await escolher(v, dict(request.cookies))
    itens = plano(v, escolha, body.get("etapas") or [])
    return {"itens": itens, "total": total(itens), "escolha": _resumo(escolha), "orcamento": config()["orcamento"]}


def _resumo(escolha: dict) -> dict:
    return {**{f: (escolha.get(f) or {}).get("rotulo") for f in ias.FINALIDADES},
            **{f + "_provedor": (escolha.get(f) or {}).get("provedor") for f in ias.FINALIDADES},
            "quadros": escolha.get("quadros"), "falta": escolha.get("falta"), "avisos": escolha.get("avisos"),
            "modo": escolha.get("modo"), "custo": escolha.get("custo"), "acima": escolha.get("acima_do_orcamento", False)}


@router.post(API + "/videos/{vid}/gerar")
async def gerar(request: Request, vid: str):
    v = carregar(vid)
    _ocupado(v)
    body = await json_body(request)
    pedido = body.get("etapas") or []
    cookies = dict(request.cookies)
    escolha = await escolher(v, cookies)
    itens = plano(v, escolha, pedido)
    faltam = [ias.FINALIDADES[i["etapa"] if i["etapa"] != "cena" else "video"] for i in itens
              if i["etapa"] in ("analise", "roteiro", "narracao", "cena") and
              not escolha.get({"analise": "analise", "roteiro": "roteiro", "narracao": "voz", "cena": "video"}[i["etapa"]])]
    if faltam:
        return error(401, "Falta conectar uma IA para: " + ", ".join(dict.fromkeys(faltam)) + ".")
    t = total(itens)
    if t["precisa_confirmar"]:
        try:
            limite = float(body.get("max_usd"))
        except (TypeError, ValueError):
            limite = -1.0
        if body.get("confirmado") is not True or limite + 1e-6 < t["usd"]:
            return error(402, f"Esta produção custa cerca de US$ {t['usd']:.2f}. Confirme o valor para continuar.")
    v["job"] = {"rodando": True, "etapa": "inicio", "mensagem": "Preparando...", "erro": ""}
    salvar(v)
    _iniciar(vid, executar(vid, pedido, cookies, escolha))
    return publico(v)


@router.post(API + "/videos/{vid}/parar")
async def parar(vid: str):
    if vid in _running:
        _parar.add(vid)
    return {"ok": True}


@router.get(API + "/videos/{vid}/legendas.srt")
async def legendas(vid: str):
    v = carregar(vid)
    texto = (v.get("render") or {}).get("srt")
    if not texto:
        return error(404, "Este vídeo ainda não tem legendas.")
    return PlainTextResponse(texto, media_type="application/x-subrip",
                             headers={"Content-Disposition": f'attachment; filename="{vid[:8]}.srt"'})


@router.post(API + "/abrir-pasta")
async def abrir_pasta():
    """Abre a pasta dos arquivos no Explorador (só no app instalado)."""
    pasta = library.FILES
    try:
        if os.name == "nt":
            os.startfile(str(pasta))              # noqa: S606 (só abre a pasta do próprio app)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(pasta)])
        else:
            subprocess.Popen(["xdg-open", str(pasta)])
    except OSError as exc:
        return error(500, f"Não foi possível abrir a pasta: {exc}")
    return {"ok": True, "pasta": str(pasta)}
