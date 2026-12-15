"""O app de verdade com provedores falsos, para os testes no navegador. Nenhuma chamada externa sai daqui.

- As seis funções que falam com provedores (texto, texto do Google, voz, vídeo, quadro e saldo da Magic Hour) e a
  verificação dos modelos são trocadas por versões locais e determinísticas. O vídeo "gerado" é a própria foto em
  movimento, feita com o ffmpeg; a voz é um tom curto.
- Toda requisição HTTP que não seja para 127.0.0.1 ou localhost é recusada (httpx), então nada escapa por engano.
- O arquivo DATA_DIR/falso.json controla os provedores durante o teste: {"texto": "ok" | "429" | "503",
  "saldo": 500, "video": "ok" | "falha_depois_do_envio", "video_espera": 0 (1 = segura o vídeo)}. DATA_DIR/falso_chamadas.json conta o
  que foi "enviado" (envios, retomadas, textos, vozes), para conferir que nada foi pedido duas vezes.

Uso: DATA_DIR=<pasta vazia> python tests/e2e/servidor_falso.py <porta>
Não carrega o .env: as chaves são valores falsos.
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import time
import wave
from io import BytesIO
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
DATA = Path(os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="tss-e2e-")))
for nome in ("OPENROUTER_API_KEY", "GEMINI_API_KEY", "MAGIC_HOUR_API_KEY"):
    os.environ[nome] = "falso-" + nome.lower()
for nome in ("FAL_KEY", "RUNWARE_API_KEY", "WAVESPEED_API_KEY", "TSS_WEB", "RUNWARE_BONUS_USD"):
    os.environ.pop(nome, None)
os.environ.update(VISAO_BAIXAR="0", COTACAO_USD_BRL="5.40", GEMINI_SEM_FATURAMENTO="1", MAGIC_HOUR_TESTE_PESSOAL="1")

import httpx  # noqa: E402

_envio_real = (httpx.AsyncClient.send, httpx.Client.send)


def _so_local(url) -> None:
    if url.host not in ("127.0.0.1", "localhost"):
        raise httpx.ConnectError(f"teste: chamada externa bloqueada ({url.host})")


async def _async_send(self, request, *a, **k):
    _so_local(request.url)
    return await _envio_real[0](self, request, *a, **k)


def _send(self, request, *a, **k):
    _so_local(request.url)
    return _envio_real[1](self, request, *a, **k)


httpx.AsyncClient.send, httpx.Client.send = _async_send, _send

import criador  # noqa: E402
import geradores  # noqa: E402
import ias  # noqa: E402
from providers import ProviderError  # noqa: E402
from providers.base import Output  # noqa: E402

CONTROLE = DATA / "falso.json"
CHAMADAS = DATA / "falso_chamadas.json"
FFMPEG = criador._exe("ffmpeg")


def controle() -> dict:
    try:
        return {"texto": "ok", "saldo": 500, "video": "ok", "video_espera": 0, **json.loads(CONTROLE.read_text("utf-8"))}
    except (OSError, ValueError):
        return {"texto": "ok", "saldo": 500, "video": "ok", "video_espera": 0}


def contar(chave: str) -> None:
    try:
        c = json.loads(CHAMADAS.read_text("utf-8"))
    except (OSError, ValueError):
        c = {}
    c[chave] = c.get(chave, 0) + 1
    tmp = CHAMADAS.with_suffix(".tmp")              # troca atômica: o teste nunca lê o arquivo pela metade
    tmp.write_text(json.dumps(c), "utf-8")
    os.replace(tmp, CHAMADAS)


# ── respostas de texto ─────────────────────────────────────────────────────────────────────
ANALISE = {
    "e_produto": True, "nome": "Garrafa térmica azul", "preco": "R$ 59,90", "preco_original": "",
    "caracteristicas": ["Aço inox", "500 ml", "Tampa de rosca"], "beneficios": ["Mantém gelado por 12 horas"],
    "categoria": "garrafa térmica", "avaliacao": "", "vendidos": "", "aparencia": "garrafa cilíndrica azul fosca",
    "marca_visivel": "", "diferenciais_visiveis": ["acabamento fosco"], "publico": "quem treina ou trabalha fora",
    "uso": "levar bebida gelada no dia a dia", "subcategoria": "", "duvidas_compra": ["vaza na bolsa?"],
    "demonstracoes": ["mostrar a tampa de rosca"], "riscos_ia": [], "apresentacao": "na_mao", "tipo_imagem": "print",
    "caixa_produto": [0, 0, 1000, 1000], "observacoes": ""}
# print de loja: o benefício (12 horas) foi lido no anúncio e pode ser dito; numa foto comum ele seria só dedução
# do modelo e a frase sairia do roteiro (tests/test_area_cliente.py, classe Fatos)
FALAS = ["Sua água esquenta antes do almoço? Olha esta garrafa térmica azul de aço inox.",
         "São 500 ml com tampa de rosca. Ela mantém gelado por 12 horas, segundo o anúncio.",
         "Acabamento fosco e bonito para levar todo dia. Confira no carrinho deste vídeo."]
MOVIMENTOS = ["The hand holds the bottle steady and tilts it a few degrees toward the light.",
              "The hand slowly unscrews the cap a quarter turn and stops.",
              "The hand raises the bottle slightly toward the camera."]


def roteiro() -> dict:
    return {"estilo": "maos", "estrategia": "problema e solução", "alternativas": [], "angulo": "água quente incomoda.",
            "ganchos_considerados": ["pergunta"], "titulo": "Garrafa térmica azul", "gancho": "Água gelada o dia todo",
            "continuidade": "Same kitchen counter and daylight in every scene.",
            "cenas": [{"narracao": f, "texto_tela": t, "ia": i < 2, "quadro": "produto", "enquadramento": "close-up",
                       "camera": c, "cena": "", "movimento": m}
                      for i, (f, t, c, m) in enumerate(zip(FALAS, ["Água gelada", "500 ml", "No carrinho"],
                                                           ["push_in", "estavel", "tilt"], MOVIMENTOS))],
            "legenda_post": "Garrafa térmica azul de 500 ml.", "hashtags": ["#tiktokshop"]}


REVISAO = {"referencia": "garrafa azul", "nota": 9, "problemas": [], "resumo": "Mesmo produto, movimento natural."}


def resposta_de_texto(prompt: str) -> str:
    estado = controle()["texto"]
    contar("textos")
    if estado == "429":
        raise ProviderError("Rate limit exceeded: too many requests", 429)
    if estado == "503":
        raise ProviderError("Service unavailable", 503)
    if "painel 1" in prompt:
        return json.dumps(REVISAO)
    if '"e_produto"' in prompt:
        return json.dumps(ANALISE, ensure_ascii=False)
    return json.dumps(roteiro(), ensure_ascii=False)


async def texto(key, opcao, prompt, imagem, temperatura):
    return resposta_de_texto(prompt), 0.0, True


async def texto_gemini(key, modelo, prompt, imagem, temperatura):
    return resposta_de_texto(prompt)


# ── voz, vídeo e saldo ─────────────────────────────────────────────────────────────────────
def tom(segundos: float = 12.0, taxa: int = 24000) -> bytes:
    buf = BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(b"".join(struct.pack("<h", int(1500 * math.sin(2 * math.pi * 220 * n / taxa)))
                               for n in range(int(segundos * taxa))))
    return buf.getvalue()


async def voz(cookies, o, texto_, genero, estilo, parar, nome=""):
    contar("vozes")
    return Output(content=tom(), content_type="audio/wav"), 0.0


def _clipe(imagem: Path, segundos: float) -> bytes:
    with tempfile.TemporaryDirectory() as d:
        saida = Path(d, "c.mp4")
        subprocess.run([FFMPEG, "-v", "error", "-y", "-loop", "1", "-i", str(imagem), "-t", f"{segundos:.2f}", "-r", "24",
                        "-vf", "scale=480:854:force_original_aspect_ratio=increase,crop=480:854,format=yuv420p",
                        "-c:v", "libx264", "-preset", "ultrafast", str(saida)], check=True)
        return saida.read_bytes()


async def video(cookies, o, imagem, prompt, negativo, segundos, parar, tarefa=None, ao_enviar=None):
    c = controle()
    if tarefa:
        contar("retomadas")                         # consulta de um pedido já aceito: sem novo envio
    else:
        contar("envios")
        if ao_enviar:
            ao_enviar({"prov": o["provider_id"], "id": f"falso-{time.time_ns()}"})
    inicio = time.time()                            # "video_espera" > 0 segura a geração até o teste soltar
    while float(controle().get("video_espera") or 0) > 0 and time.time() - inicio < float(controle().get("video_espera_max") or 120):
        if parar():
            raise ProviderError("Produção interrompida.", 499)
        await asyncio.sleep(0.2)
    if c["video"] == "falha_depois_do_envio":
        raise ProviderError("Too many requests", 429)
    cobrado = ias.segundos_cobrados(o, segundos)
    dados = await asyncio.to_thread(_clipe, imagem, cobrado)
    return Output(content=dados, content_type="video/mp4"), cobrado, 0.0, f"{int(cobrado * 24)} créditos Magic Hour (uso pessoal)"


async def quadro(*a, **k):
    raise ProviderError("Sem geração de quadro nos testes.", 503)


async def saldo_magichour(key):
    contar("saldos")
    return int(controle()["saldo"])


def verificacao() -> dict:
    ver = {"em": int(time.time()), "avisos": [], "openrouter": {}, "fal": {}, "outros": {}}
    livre = "google/gemma-4-31b-it:free"            # texto gratuito do OpenRouter (como a verificação ao vivo monta)
    ver["openrouter"][livre] = {"prov": "openrouter", "rotulo": ias.OPENROUTER[livre][0], "criador": ias.OPENROUTER[livre][1],
                                "finalidade": "texto", "ativo": True, "erro": "", "gratis": True, "in": 0.0, "out": 0.0,
                                "imagem": 0.0, "verificado": True}
    for mid in ("gemini-texto", "gemini-tts", "minimax-h3"):
        r = ias._base(mid)
        r.update(ativo=True, verificado=True, licenca="personal" if r["prov"] == "magichour" else "commercial")
        ver["openrouter" if r["prov"] == "openrouter" else "outros"][mid] = r
    return ver


async def verificar(cookies=None, forcar=False):
    return verificacao()


geradores.texto, geradores.texto_gemini, geradores.voz = texto, texto_gemini, voz
geradores.video, geradores.quadro, geradores.saldo_magichour = video, quadro, saldo_magichour
ias.verificar = verificar

import simulacao  # noqa: E402

_video_simulado = simulacao.video


async def video_simulado(o, imagem, segundos):
    """A produção SIMULADA também respeita "video_espera" (as capturas mostram um vídeo em produção)."""
    inicio = time.time()
    while float(controle().get("video_espera") or 0) > 0 and \
            time.time() - inicio < float(controle().get("video_espera_max") or 120):
        await asyncio.sleep(0.2)
    return await _video_simulado(o, imagem, segundos)


simulacao.video = video_simulado
ias.chave = lambda cookies, pid: {"tem": True, "estado": "nao_testada", "mensagem": ""}


def fixtures() -> None:
    """Foto do produto, um clipe para trocar uma cena e um arquivo inválido, em DATA_DIR/fixtures."""
    pasta = DATA / "fixtures"
    pasta.mkdir(parents=True, exist_ok=True)
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=1", "-frames:v", "1",
                    str(pasta / "produto.png")], check=True)
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=480x854:rate=24", "-t", "3",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(pasta / "meu_clipe.mp4")],
                   check=True)
    (pasta / "nao_e_imagem.png").write_bytes(b"isto nao e uma imagem")


if __name__ == "__main__":
    import uvicorn

    import app as aplicativo
    fixtures()
    CONTROLE.write_text(json.dumps({"texto": "ok", "saldo": 500, "video": "ok", "video_espera": 0}), "utf-8")
    uvicorn.run(aplicativo.app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8799,
                log_level="warning")
