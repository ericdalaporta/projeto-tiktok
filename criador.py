"""Criador de vídeos para o TikTok Shop: do print do produto ao MP4 vertical pronto para publicar.

Fluxo de um vídeo:
  1. print enviado → a IA multimodal lê o produto (nome, preço, características, benefícios) e onde está a foto dele;
  2. recorte da foto do produto (sem a interface do TikTok) e um quadro 9:16 com ele;
  3. roteiro com gancho, no estilo escolhido (ou escolhido pela IA), só com fatos do print;
  4. narração única em português do Brasil, dividida nas cenas pelas pausas da fala;
  5. cenas: quadro inicial (o produto, ou uma cena com o produto como referência) animado por um modelo de vídeo
     a partir da imagem;
  6. montagem 1080×1920 com a narração, o som ambiente baixo das cenas e legendas palavra a palavra.

O fluxo tem três fases que a pessoa dispara (/gerar com `fase`): "roteiro" (escrever ou reescrever), "narracao"
(gravar; a pessoa ouve e aprova em /narracao/aprovar) e "video" (cenas e montagem, só com a narração aprovada).
A análise e o primeiro roteiro rodam sozinhos quando o print chega.

Cada etapa guarda uma assinatura do que a gerou: mudar a fala pede outra narração; mudar uma cena refaz só aquela
cena; a montagem é refeita quando algo mudou. Nada que custe dinheiro roda sem confirmação: /gerar recalcula o plano
e recusa (402) etapas pagas sem `confirmado` e um `max_usd` que cubra o total. No modo web (hospedagem.py) valem
também os tetos de gasto por vídeo, sessão e dia."""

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

from fastapi import APIRouter, Request, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse

import hospedagem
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
    if hospedagem.ATIVO and v.get("sessao") != hospedagem.sessao.get():      # cada visitante só vê os próprios vídeos
        raise ProviderError("Vídeo não encontrado.", 404)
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


def _gastar(v: dict, usd: float) -> None:
    """Soma ao vídeo (e, no modo web, ao dia da sessão e do site) o custo estimado de uma chamada paga já feita."""
    usd = float(usd or 0)
    if usd > 0:
        v["gasto"] = round(v.get("gasto", 0) + usd, 4)
        hospedagem.registrar(v.get("sessao") or "", usd)


def _assina(*partes) -> str:
    return hashlib.sha1(json.dumps(partes, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def novo(print_url: str) -> dict:
    return {"id": uuid.uuid4().hex, "criado": int(time.time()), "print": print_url, "caixa": None, "produto_img": None,
            "quadro_base": None, "sessao": hospedagem.sessao.get() if hospedagem.ATIVO else "", "info": "",
            "voz": config()["voz"],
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
    _gastar(v, ias.custo(opcao, v["duracao"]))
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
    if (v.get("info") or "").strip():
        linhas.append("Informações que o vendedor escreveu (são fatos, pode usar): " + v["info"].strip())
    return "\n".join(linhas)


def prompt_roteiro(v: dict, anterior: Optional[dict] = None) -> str:
    n = ias.CENAS.get(v["duracao"], 3)
    palavras = int(v["duracao"] * 2.4)
    estilo = v.get("estilo") or "auto"
    estilos = "\n".join(f'- "{k}": {d}' for k, (_, d) in ESTILOS.items() if k != "auto")
    pedido = (f'Use o estilo "{estilo}".' if estilo != "auto" else
              "Escolha o estilo visual que mais combina com este produto e com quem compraria ele.")
    outro = ""
    if anterior:
        outro = (f"\nJÁ EXISTE UM ROTEIRO e a pessoa pediu outro. Faça uma abordagem DIFERENTE: outro tipo de gancho e outra "
                 f"estratégia. Não repita o gancho \"{anterior.get('gancho') or ''}\" nem a fala inicial "
                 f"\"{((anterior.get('cenas') or [{}])[0]).get('narracao', '')}\" "
                 f"(estratégia anterior: {anterior.get('estrategia') or '-'}).\n")
    return f"""Você é roteirista de vídeos curtos que vendem no TikTok Shop Brasil. Seu trabalho é fazer a pessoa parar de
rolar o feed, assistir até o fim e tocar no carrinho.
Escreva o roteiro de um vídeo vertical de cerca de {v['duracao']} segundos, com {n} cenas e cerca de {palavras} palavras
de narração no total, sobre este produto:

{_fatos(v)}
{outro}
VERDADE (obrigatório):
- Use só os fatos acima. Não invente características, medidas, preços, descontos, prazos, frete, brindes, avaliações,
  depoimentos, resultados ou números. Se o preço não estiver acima, não fale de preço.
- Ninguém afirma ter usado o produto por um tempo nem conta resultados pessoais. Mostre o produto em uso.

ESTRUTURA QUE PRENDE E VENDE:
1. Cena 1 = GANCHO (0 a 2 s, até 9 palavras). Escolha o tipo que mais combina com o produto:
   uma situação chata do dia a dia que o produto resolve ("Se a sua garrafa vive vazando na bolsa..."),
   uma pergunta direta para quem compraria, uma ação visual surpreendente do próprio produto logo de cara,
   ou um "POV:" de uma cena comum. Nunca comece com saudação, com o nome da marca ou com "Olha esse produto".
2. Meio: uma característica do print por cena, sempre traduzida num benefício concreto e mostrada em ação
   (não leia uma lista de especificações). Inclua um close de detalhe (material, tamanho, acabamento) quando houver.
3. Última cena: chamada leve, como "o link tá no carrinho" ou "toca no carrinho pra ver as cores".
- Cada cena muda algo na imagem (ângulo, ação ou lugar) para manter a atenção.
- Português do Brasil falado, como alguém gravando com o celular: frases de 4 a 12 palavras, segunda pessoa ("você"),
  sem gírias forçadas.
- Nada de clichês de propaganda: "você não vai acreditar", "imperdível", "revolucionário", "o melhor do mercado",
  "corre que é por tempo limitado", "compre já", "simplesmente incrível", "chegou o produto que", "game changer".
- A narração de cada cena deve caber no tempo dela (cerca de {v['duracao'] / n:.1f} s cada).
- "texto_tela" complementa a fala com uma palavra-chave ou um dado do print; não repete a frase inteira.

INSTRUÇÕES PARA A IA DE VÍDEO (em inglês, campos "cena" e "movimento"):
- Uma ação física contínua e simples por cena, que dá para filmar em 5 a 8 segundos, com o produto sempre visível e
  reconhecível; diga o movimento da câmera (slow push-in, handheld, top-down, orbit...).
- Ambientes e pessoas comuns do Brasil; luz natural; nada de texto, telas com texto, logotipos inventados ou outros
  produtos; mãos interagindo de forma plausível.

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
    dados = await perguntar(cookies, opcao, prompt_roteiro(v, v.get("roteiro")), temperatura=0.9 if v.get("roteiro") else 0.8)
    _gastar(v, ias.custo(opcao, v["duracao"]))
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


def assinatura_narracao(v: dict) -> str:
    """O que a narração diz e com que voz: trocar de modelo não pede outra aprovação, mudar a fala pede."""
    return _assina(texto_narrado(v), v.get("voz") or "feminina")


async def narrar(v: dict, cookies: dict, escolha: dict) -> None:
    genero = v.get("voz") or config()["voz"]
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
    _gastar(v, ias.custo(opcao, v["duracao"]))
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
    v["narracao"] = {"url": url, "dur": dur, "pausas": pausas, "sig": assinatura_narracao(v), "aprovada": False,
                     "modelo": opcao["id"], "voz": voz}
    v["render"] = None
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
    _gastar(v, float(video.get("quadro_usd") or 0))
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
    _gastar(v, segundos * float(video.get("usd") or 0))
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
FASES = ("roteiro", "narracao", "video")


async def escolher(v: dict, cookies: dict) -> dict:
    cfg = config()
    cat = await ias.opcoes(cookies)
    fixos = {**cfg.get("fixos", {}), **(v.get("fixos") or {})}
    orcamento = min(cfg["orcamento"], hospedagem.LIMITE_VIDEO) if hospedagem.ATIVO else cfg["orcamento"]
    return ias.escolher(cat, v.get("modo") or cfg["modo"], v["duracao"], orcamento, fixos)


def plano(v: dict, escolha: dict, fase: str, pedido: list) -> list[dict]:
    """Itens que /gerar vai executar nesta fase, com custo estimado. `pedido` (fase vídeo): [] = o que falta, ou
    [{etapa: "cena", cena: id}] para refazer cenas."""
    itens: list[dict] = []
    forcar = {(p.get("etapa"), p.get("cena")) for p in pedido if isinstance(p, dict)}

    def item(etapa: str, rotulo: str, opcao: Optional[dict], usd: float, cena: Optional[str] = None) -> None:
        itens.append({"etapa": etapa, "cena": cena, "rotulo": rotulo, "usd": round(usd, 4),
                      "tipo": (opcao or {}).get("tipo", "local"), "ia": (opcao or {}).get("rotulo", "No servidor"),
                      "provedor": (opcao or {}).get("provedor", "")})
    if fase == "roteiro":
        item("roteiro", "Roteiro e gancho", escolha.get("roteiro"), ias.custo(escolha.get("roteiro"), v["duracao"]))
        return itens
    if fase == "narracao":
        item("narracao", "Narração", escolha.get("voz"), ias.custo(escolha.get("voz"), v["duracao"]))
        return itens
    video = escolha.get("video")
    for i, c in enumerate((v.get("roteiro") or {}).get("cenas") or []):
        refazer = ("cena", c["id"]) in forcar or not c.get("clipe") or \
            (not c["clipe"].get("arquivo") and c["clipe"].get("sig") != assinatura_cena(v, c, escolha))
        if not refazer:
            continue
        segundos = ias.segundos_de_clipe((video or {}).get("duracoes"), _segundos_cena(v, i))
        usd = segundos * float((video or {}).get("usd") or 0)
        if escolha.get("quadros") and video and video.get("quadro") and c["quadro"] == "cena":
            usd += float(video.get("quadro_usd") or 0)
        item("cena", f"Cena {i + 1} · vídeo de {segundos:g} s", video, usd, c["id"])
    item("montagem", "Montagem com narração e legendas", None, 0.0)
    return itens


def total(itens: list[dict]) -> dict:
    usd = round(sum(i["usd"] for i in itens), 3)
    # abaixo de meio centavo (ex.: um roteiro no Gemini) a confirmação mostraria "US$ 0,00": não pede
    return {"usd": usd, "pago": any(i["tipo"] == "pago" and i["usd"] > 0 for i in itens),
            "precisa_confirmar": usd >= 0.005}


# ── execução ─────────────────────────────────────────────────────────────────────────────
def _job(v: dict, **campos) -> None:
    v["job"] = {**(v.get("job") or {}), **campos}
    salvar(v)


async def executar(vid: str, fase: str, pedido: list, cookies: dict, escolha: dict) -> None:
    v = carregar(vid)
    itens = plano(v, escolha, fase, pedido)
    _job(v, rodando=True, fase=fase, erro="", etapa="", mensagem="", feito=0, total=len(itens), inicio=int(time.time()))
    try:
        if fase == "roteiro":
            _job(v, etapa="roteiro", mensagem=ETAPAS["roteiro"])
            await escrever_roteiro(v, cookies, escolha)
        elif fase == "narracao":
            _job(v, etapa="narracao", mensagem=ETAPAS["narracao"])
            await narrar(v, cookies, escolha)
        else:
            pedidas = {i["cena"] for i in itens if i["etapa"] == "cena"}
            if pedidas:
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
                await asyncio.gather(*(uma(i, c) for i, c in enumerate(v["roteiro"]["cenas"]) if c["id"] in pedidas))
                if erros:
                    raise ProviderError(erros[0], 502)
            if v["id"] in _parar:
                raise ProviderError("Produção interrompida.", 499)
            _job(v, etapa="montagem", mensagem=ETAPAS["montagem"])
            await montar(v)
        _job(v, rodando=False, etapa="pronto", mensagem="", feito=len(itens))
    except ProviderError as exc:
        _job(v, rodando=False, erro=exc.message, mensagem="")
    except Exception as exc:                      # um erro inesperado não pode deixar o vídeo "produzindo" para sempre
        log.exception("criador: falha inesperada")
        _job(v, rodando=False, erro=f"Erro inesperado: {exc}", mensagem="")
    finally:
        _running.pop(vid, None)
        _dono.pop(vid, None)
        _parar.discard(vid)
        hospedagem.liberar(vid)


def _iniciar(vid: str, coro) -> None:
    _running[vid] = asyncio.get_running_loop().create_task(coro)


def _ocupado(v: dict) -> None:
    if v["id"] in _running:
        raise ProviderError("Espere a etapa atual terminar.", 409)
    if hospedagem.ATIVO and any(_dono.get(x) == v.get("sessao") for x in _running):
        raise ProviderError("Espere o outro vídeo terminar: uma produção por vez.", 409)


_dono: dict[str, str] = {}          # vídeo em produção → sessão (modo web: uma produção por visitante)


def publico(v: dict) -> dict:
    out = {k: x for k, x in v.items() if k != "sessao"}
    out["job"] = {**(v.get("job") or {}), "rodando": v["id"] in _running}
    narr = v.get("narracao") or {}
    out["narracao_atual"] = bool(narr and v.get("roteiro") and narr.get("sig") == assinatura_narracao(v))
    out["aprovada"] = out["narracao_atual"] and bool(narr.get("aprovada"))
    out["atual"] = bool(v.get("render") and v.get("roteiro") and v["render"].get("sig") == assinatura_render(v))
    return out


async def limpeza() -> None:
    """Modo web: apaga de tempos em tempos o que passou do prazo (vídeos e arquivos temporários)."""
    while True:
        try:
            apagados = await asyncio.to_thread(hospedagem.limpar, _pasta(), set(_running))
            if apagados:
                log.warning("limpeza: %s vídeos expirados apagados", apagados)
        except Exception:                                   # noqa: BLE001 — a limpeza tenta de novo depois
            log.exception("limpeza falhou")
        await asyncio.sleep(600)


def _so_admin() -> None:
    if hospedagem.ATIVO and not hospedagem.admin.get():
        raise ProviderError("Só o administrador do site pode mudar isto.", 403)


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
    orcamento = min(cfg["orcamento"], hospedagem.LIMITE_VIDEO) if hospedagem.ATIVO else cfg["orcamento"]
    modos = {m: ias.escolher(cat, m, 15, orcamento, cfg.get("fixos")) for m in ias.MODOS}
    web = None
    if hospedagem.ATIVO:
        web = {"admin": hospedagem.admin.get(), "tem_admin": bool(hospedagem.ADMIN_TOKEN), "ttl_horas": hospedagem.TTL_HORAS,
               "limite_video": hospedagem.LIMITE_VIDEO, "limite_sessao": hospedagem.LIMITE_SESSAO,
               "max_videos": hospedagem.MAX_VIDEOS, "gastos": hospedagem.gastos(hospedagem.sessao.get())}
        if hospedagem.admin.get():
            web["limite_dia"] = hospedagem.LIMITE_DIA
    return {"config": cfg, "estilos": {k: n for k, (n, _) in ESTILOS.items()}, "duracoes": list(ias.CENAS),
            "modos": ias.MODOS, "finalidades": ias.FINALIDADES, "ias": cat, "escolhas": modos, "ffmpeg": ffmpeg_ok(),
            "web": web}


@router.post(API + "/config")
async def mudar_config(request: Request):
    _so_admin()
    return salvar_config(await json_body(request))


@router.post(API + "/admin")
async def entrar_admin(request: Request):
    body = await json_body(request)
    if not hospedagem.ATIVO or not hospedagem.ADMIN_TOKEN:
        return error(404, "Este site não tem administrador configurado.")
    origem = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")
    if not hospedagem.conferir_token(body.get("token"), origem):
        return error(403, "Token incorreto.")
    resposta = JSONResponse({"ok": True})
    resposta.set_cookie(hospedagem.COOKIE_ADMIN, hospedagem.selo_admin(), max_age=7 * 24 * 3600, httponly=True,
                        samesite="strict", secure=request.url.scheme == "https", path="/")
    return resposta


@router.delete(API + "/admin")
async def sair_admin():
    resposta = JSONResponse({"ok": True})
    resposta.delete_cookie(hospedagem.COOKIE_ADMIN, path="/")
    return resposta


TIPOS_ENVIO = {"image/png", "image/jpeg", "image/webp", "video/mp4", "video/quicktime", "video/webm"}


@router.post(API + "/upload")
async def enviar(file: UploadFile):
    """O print do produto (ou o arquivo que substitui uma cena). Só imagens e vídeos comuns."""
    tipo = (file.content_type or "").split(";")[0].strip().lower()
    if tipo not in TIPOS_ENVIO:
        tipo = library.TYPES.get(Path(file.filename or "").suffix.lstrip(".").lower(), "")
    if tipo not in TIPOS_ENVIO:
        return error(400, "Envie uma imagem (PNG, JPG ou WEBP) ou um vídeo (MP4, MOV ou WEBM).")
    limite = hospedagem.MAX_UPLOAD if hospedagem.ATIVO else 200 * 1024 * 1024
    conteudo = await file.read(limite + 1)
    if len(conteudo) > limite:
        return error(413, f"O arquivo pode ter no máximo {limite // 2**20} MB.")
    return {"url": library.save_file(conteudo, tipo)}


def _meus() -> list[dict]:
    out = []
    for f in sorted(_pasta().glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            out.append(carregar(f.stem))
        except ProviderError:
            continue
    return out


@router.get(API + "/videos")
async def listar():
    out = []
    for v in await asyncio.to_thread(_meus):
        out.append({"id": v["id"], "nome": v["produto"].get("nome") or "Produto sem nome", "criado": v["criado"],
                    "atualizado": v.get("atualizado", v["criado"]), "capa": (v.get("render") or {}).get("capa"),
                    "print": v["print"], "video": (v.get("render") or {}).get("url"),
                    "dur": (v.get("render") or {}).get("dur"), "rodando": v["id"] in _running,
                    "erro": (v.get("job") or {}).get("erro") or "", "roteiro": bool(v.get("roteiro"))})
    return {"videos": out, "expira_horas": hospedagem.TTL_HORAS if hospedagem.ATIVO else None}


@router.post(API + "/videos")
async def criar(request: Request):
    """Recebe o print (já enviado em /api/v/upload) e as informações extras; lê o produto e escreve o primeiro roteiro."""
    body = await json_body(request)
    url = str(body.get("print") or "")
    path = library.file_path(url)
    if not path or not library.content_type_of(path).startswith("image/"):
        return error(400, "Envie a imagem do print do produto.")
    if hospedagem.ATIVO:
        if len(await asyncio.to_thread(_meus)) >= hospedagem.MAX_VIDEOS:
            return error(429, f"Você já tem {hospedagem.MAX_VIDEOS} vídeos. Exclua algum em Meus vídeos para criar outro.")
        if any(_dono.get(x) == hospedagem.sessao.get() for x in _running):
            return error(409, "Espere o outro vídeo terminar: uma produção por vez.")
    v = novo(url)
    v["info"] = str(body.get("info") or "").strip()[:1500]
    if body.get("estilo") in ESTILOS:
        v["estilo"] = body["estilo"]
    if body.get("duracao") in ias.CENAS:
        v["duracao"] = body["duracao"]
    salvar(v)
    cookies = dict(request.cookies)
    escolha = await escolher(v, cookies)
    if not escolha.get("analise"):
        await recortar(v)
        v["job"] = {"rodando": False, "erro": "A leitura automática do print não está disponível agora. Preencha os dados "
                    "do produto à mão" + ("." if hospedagem.ATIVO else " ou conecte uma IA em Inteligências artificiais."),
                    "precisa_ia": True}
        salvar(v)
        return publico(v)
    hospedagem.contar_chamada(v["sessao"])
    estimado = ias.custo(escolha.get("analise"), v["duracao"]) + ias.custo(escolha.get("roteiro"), v["duracao"])
    hospedagem.reservar(v["id"], v["sessao"], 0.0, estimado)
    _job(v, rodando=True, fase="roteiro", etapa="analise", mensagem=ETAPAS["analise"], erro="")

    async def ler_e_escrever() -> None:
        try:
            await analisar(v, cookies, escolha)
            salvar(v)
            if escolha.get("roteiro"):
                _job(v, etapa="roteiro", mensagem=ETAPAS["roteiro"])
                await escrever_roteiro(v, cookies, escolha)
            _job(v, rodando=False, etapa="analisado", mensagem="")
        except ProviderError as exc:
            if not v.get("quadro_base"):
                try:
                    await recortar(v)
                except ProviderError:
                    pass
            _job(v, rodando=False, erro=exc.message, mensagem="")
        except Exception as exc:                  # noqa: BLE001
            log.exception("criador: falha inesperada na análise")
            _job(v, rodando=False, erro=f"Erro inesperado: {exc}", mensagem="")
        finally:
            _running.pop(v["id"], None)
            _dono.pop(v["id"], None)
            hospedagem.liberar(v["id"])
    _dono[v["id"]] = v["sessao"]
    _iniciar(v["id"], ler_e_escrever())
    return publico(v)


@router.get(API + "/videos/{vid}")
async def ver(vid: str):
    return publico(carregar(vid))


@router.delete(API + "/videos/{vid}")
async def apagar(vid: str):
    v = carregar(vid)
    if v["id"] in _running:
        return error(409, "Espere a etapa atual terminar.")
    _arquivo(vid).unlink(missing_ok=True)
    return {"ok": True}


@router.patch(API + "/videos/{vid}")
async def editar(request: Request, vid: str):
    v = carregar(vid)
    if v["id"] in _running:
        return error(409, "Espere a etapa atual terminar.")
    body = await json_body(request)
    p = body.get("produto")
    if isinstance(p, dict):
        for campo in ("nome", "preco", "preco_original", "categoria", "avaliacao", "vendidos", "aparencia"):
            if campo in p:
                v["produto"][campo] = str(p[campo] or "").strip()[:300]
        for campo in ("caracteristicas", "beneficios"):
            if isinstance(p.get(campo), list):
                v["produto"][campo] = [str(x).strip()[:200] for x in p[campo] if str(x).strip()][:10]
    if "info" in body:
        v["info"] = str(body.get("info") or "").strip()[:1500]
    if body.get("voz") in ("feminina", "masculina"):
        v["voz"] = body["voz"]
    if body.get("estilo") in ESTILOS:
        v["estilo"] = body["estilo"]
    if body.get("duracao") in ias.CENAS and body["duracao"] != v["duracao"]:
        v["duracao"] = body["duracao"]
        v["roteiro"], v["narracao"], v["render"] = None, None, None      # outra duração pede outro roteiro
    if not hospedagem.ATIVO or hospedagem.admin.get():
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


@router.post(API + "/videos/{vid}/narracao/aprovar")
async def aprovar_narracao(vid: str):
    v = carregar(vid)
    if not publico(v)["narracao_atual"]:
        return error(409, "O roteiro mudou depois desta narração. Grave a narração de novo.")
    v["narracao"]["aprovada"] = True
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


def _fase(body: dict) -> str:
    fase = body.get("fase") or "video"
    if fase not in FASES:
        raise ProviderError("Fase inválida.", 400)
    return fase


@router.post(API + "/videos/{vid}/plano")
async def ver_plano(request: Request, vid: str):
    v = carregar(vid)
    body = await json_body(request)
    escolha = await escolher(v, dict(request.cookies))
    itens = plano(v, escolha, _fase(body), body.get("etapas") or [])
    cfg = config()
    return {"itens": itens, "total": total(itens), "escolha": _resumo(escolha),
            "orcamento": min(cfg["orcamento"], hospedagem.LIMITE_VIDEO) if hospedagem.ATIVO else cfg["orcamento"]}


def _resumo(escolha: dict) -> dict:
    return {**{f: (escolha.get(f) or {}).get("rotulo") for f in ias.FINALIDADES},
            **{f + "_provedor": (escolha.get(f) or {}).get("provedor") for f in ias.FINALIDADES},
            "quadros": escolha.get("quadros"), "falta": escolha.get("falta"), "avisos": escolha.get("avisos"),
            "modo": escolha.get("modo"), "custo": escolha.get("custo"), "acima": escolha.get("acima_do_orcamento", False)}


PRECISA = {"roteiro": "roteiro", "narracao": "voz", "video": "video"}


@router.post(API + "/videos/{vid}/gerar")
async def gerar(request: Request, vid: str):
    """Dispara uma fase: "roteiro" (reescrever), "narracao" (gravar) ou "video" (cenas e montagem)."""
    v = carregar(vid)
    _ocupado(v)
    body = await json_body(request)
    fase, pedido = _fase(body), body.get("etapas") or []
    if fase in ("roteiro", "narracao", "video") and not (v["produto"].get("nome") or "").strip():
        return error(400, "Informe o nome do produto.")
    if fase in ("narracao", "video") and not v.get("roteiro"):
        return error(409, "Escreva o roteiro primeiro.")
    if fase == "video" and not publico(v)["aprovada"]:
        return error(409, "Ouça e aprove a narração antes de gerar o vídeo.")
    cookies = dict(request.cookies)
    escolha = await escolher(v, cookies)
    if not escolha.get(PRECISA[fase]):
        falta = ias.FINALIDADES[PRECISA[fase]]
        return error(401, f"Nenhuma IA de {falta.lower()} está disponível no site agora. Tente mais tarde." if hospedagem.ATIVO
                     else f"Falta uma IA para: {falta}. Conecte em Inteligências artificiais.")
    itens = plano(v, escolha, fase, pedido)
    t = total(itens)
    if t["precisa_confirmar"]:
        try:
            limite = float(body.get("max_usd"))
        except (TypeError, ValueError):
            limite = -1.0
        if body.get("confirmado") is not True or limite + 1e-6 < t["usd"]:
            return error(402, f"Esta etapa custa cerca de {hospedagem.brl(t['usd'])}. Confirme o valor para continuar.")
    if fase != "video":
        hospedagem.contar_chamada(v.get("sessao") or "")
    hospedagem.reservar(vid, v.get("sessao") or "", float(v.get("gasto") or 0), t["usd"])
    v["job"] = {"rodando": True, "fase": fase, "etapa": "inicio", "mensagem": "Preparando...", "erro": ""}
    salvar(v)
    _dono[vid] = v.get("sessao") or ""
    _iniciar(vid, executar(vid, fase, pedido, cookies, escolha))
    return publico(v)


@router.post(API + "/videos/{vid}/parar")
async def parar(vid: str):
    carregar(vid)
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
    if hospedagem.ATIVO:
        return error(404, "Não disponível no site.")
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
