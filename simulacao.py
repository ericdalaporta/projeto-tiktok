"""Produção simulada: um "provedor" local que imita a geração de vídeo e de voz sem chamar ninguém e sem custo.

Serve para demonstrar e testar o fluxo do cliente antes de existir orçamento real. Tudo que sai daqui é marcado:
  - o clipe "gerado" é a própria foto do produto em movimento, com a faixa SIMULAÇÃO na imagem;
  - a narração simulada é uma sequência de bipes (uma por palavra), nunca uma voz que finge ser a escolhida;
  - o custo registrado é o PREÇO DE TABELA do modelo que seria usado, lançado como "simulado" no razão (nunca como
    gasto real) — é o que permite ver no laboratório quanto aquela produção custaria.
Nada aqui abre conexão de rede.
"""
from __future__ import annotations

import asyncio
import io
import json
import math
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

import registro
from providers.base import Output

PROVEDOR = "simulacao"
FONTE = Path(__file__).resolve().parent / "web" / "app" / "fontes" / "Poppins-SemiBold.ttf"


def opcao_video(modelo_real: str) -> dict:
    """Opção no formato do criador, com as regras de duração e o preço do modelo real que está sendo simulado."""
    m = registro.VIDEO[modelo_real]
    c = m["cobranca"]
    if c["tipo"] in ("quadros", "megapixel"):
        duracoes = [round(q / c["fps"], 3) for q in range(c["min_quadros"], c["max_quadros"] + 1)]
    elif c["tipo"] == "video":
        duracoes = [float(c["segundos"])]
    else:
        duracoes = [float(d) for d in c["duracoes"]]
    return {"id": modelo_real, "provider_id": PROVEDOR, "provedor": "Simulação", "rotulo": f"{m['nome']} (simulado)",
            "finalidade": "video", "ativo": True, "erro": "", "usd": float(registro.custo_por_segundo(modelo_real)),
            "unidade": "s", "duracoes": duracoes, "licenca": "simulacao", "modelo_real": modelo_real, "verificado": True}


def opcao_voz(modelo_real: str) -> dict:
    return {"id": modelo_real, "provider_id": PROVEDOR, "provedor": "Simulação", "rotulo": "Narração simulada (bipes)",
            "finalidade": "voz", "ativo": True, "erro": "", "usd": float(registro.VOZ[modelo_real]["preco"]),
            "unidade": "mil caracteres", "licenca": "simulacao", "modelo_real": modelo_real, "verificado": True}


def _ffmpeg() -> str:
    import criador                       # (criador importa este módulo)
    return criador._exe("ffmpeg")


def _clipe(imagem: Path, segundos: float) -> bytes:
    with tempfile.TemporaryDirectory(prefix="criador-sim-") as d:
        fonte = ""
        if FONTE.is_file():
            shutil.copy(FONTE, Path(d, "fonte.ttf"))
            fonte = "fontfile=fonte.ttf:"
        quadros = max(12, int(round(segundos * 24)))
        filtro = ("scale=540:960:force_original_aspect_ratio=increase,crop=540:960,"
                  f"zoompan=z='min(zoom+0.0016,1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={quadros}:s=540x960:fps=24,"
                  f"drawtext={fonte}text='SIMULAÇÃO':x=(w-text_w)/2:y=h*0.06:fontsize=30:fontcolor=white@0.9:"
                  "box=1:boxcolor=black@0.5:boxborderw=10,format=yuv420p")
        subprocess.run([_ffmpeg(), "-v", "error", "-y", "-i", str(imagem), "-vf", filtro, "-frames:v", str(quadros),
                        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26", "c.mp4"], cwd=d, check=True,
                       creationflags=0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0)
        return Path(d, "c.mp4").read_bytes()


async def video(o: dict, imagem: Path, segundos: float) -> tuple[Output, float, float, str]:
    """(arquivo, segundos cobrados, US$ de tabela, observação) como o gerador real devolveria."""
    custo = registro.custo_clipe(o["modelo_real"], segundos)
    dados = await asyncio.to_thread(_clipe, imagem, custo["entregue_s"])
    return (Output(content=dados, content_type="video/mp4"), custo["cobrado_s"], float(custo["usd"]),
            "simulado: preço de tabela, nada foi cobrado")


def opcao_quadro(modelo_real: str) -> dict:
    """Primeiro quadro POV simulado (a foto do produto com a faixa SIMULAÇÃO · POV), ao preço de tabela do modelo."""
    m = registro.QUADRO[modelo_real]
    return {"id": modelo_real, "provider_id": PROVEDOR, "provedor": "Simulação", "rotulo": f"{m['nome']} (simulado)",
            "finalidade": "quadro", "ativo": True, "erro": "", "usd": float(registro.custo_quadro(modelo_real, 1)),
            "unidade": "imagem", "licenca": "simulacao", "modelo_real": modelo_real, "verificado": True}


def _quadro(imagem: Path) -> bytes:
    with tempfile.TemporaryDirectory(prefix="criador-sim-") as d:
        fonte = ""
        if FONTE.is_file():
            shutil.copy(FONTE, Path(d, "fonte.ttf"))
            fonte = "fontfile=fonte.ttf:"
        filtro = ("scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,"
                  f"drawtext={fonte}text='SIMULAÇÃO · QUADRO':x=(w-text_w)/2:y=h*0.06:fontsize=34:fontcolor=white@0.9:"
                  "box=1:boxcolor=black@0.5:boxborderw=10")
        subprocess.run([_ffmpeg(), "-v", "error", "-y", "-i", str(imagem), "-vf", filtro, "-frames:v", "1", "q.png"],
                       cwd=d, check=True, creationflags=0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0)
        return Path(d, "q.png").read_bytes()


async def quadro(o: dict, imagem: Path, referencias: int = 1) -> tuple[Output, float]:
    usd = float(registro.custo_quadro(o["modelo_real"], referencias))
    return Output(content=await asyncio.to_thread(_quadro, imagem), content_type="image/png"), usd


def bipes(texto: str, taxa: int = 22050) -> bytes:
    """Um bipe por palavra (0,24 s) com pausas curtas, e pausa maior no fim das frases: a duração e as pausas
    parecem as de uma fala, para a montagem dividir as cenas, mas ninguém confunde com uma voz."""
    amostras: list[int] = []
    for palavra in texto.split():
        n = int(0.24 * taxa)
        amostras += [int(1800 * math.sin(2 * math.pi * 330 * k / taxa) * math.sin(math.pi * k / n)) for k in range(n)]
        pausa = 0.42 if palavra[-1:] in ".!?" else 0.13
        amostras += [0] * int(pausa * taxa)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(b"".join(struct.pack("<h", a) for a in amostras or [0] * taxa))
    return buf.getvalue()


async def voz(o: dict, texto: str) -> tuple[Output, float]:
    usd = float(registro.custo_voz(o["modelo_real"], len(texto)))
    return Output(content=await asyncio.to_thread(bipes, texto), content_type="audio/wav"), usd


# ── texto simulado (só quando não há modelo gratuito de texto disponível) ─────────────────
def analise(nome: str, info: str) -> str:
    nome = (nome or "Seu produto").strip()[:80]
    return json.dumps({"e_produto": True, "nome": nome, "preco": "", "preco_original": "", "caracteristicas": [],
                       "beneficios": [], "categoria": "geral", "avaliacao": "", "vendidos": "",
                       "aparencia": "produto da foto", "marca_visivel": "", "diferenciais_visiveis": [],
                       "publico": "", "uso": "", "subcategoria": "", "duvidas_compra": [], "demonstracoes": [],
                       "riscos_ia": [], "apresentacao": "", "tipo_imagem": "foto", "caixa_produto": [0, 0, 1000, 1000],
                       "observacoes": "análise simulada (sem IA)"}, ensure_ascii=False)


FALAS = {  # roteiro simulado em cada idioma do vídeo (sem IA): só para a demonstração local
    "en": (["Take a look at {nome}! You can see every detail up close.",
            "Notice the finish and the shape, just like in the photo.",
            "It's the kind of product that catches your eye right away.",
            "Here it is from a few angles so you can see what it's like.",
            "Which detail caught your eye first? Tell me in the comments."], "Look at this detail", "{nome} up close.",
           ["#tiktokfinds", "#musthave"]),
    "es": (["¡Mira {nome}! Se ve cada detalle de cerca.",
            "Fíjate en el acabado y la forma, tal como en la foto.",
            "Es el tipo de producto que llama la atención de inmediato.",
            "Aquí lo ves desde varios ángulos para que sepas cómo es.",
            "¿Qué detalle te llamó la atención primero? Cuéntame en los comentarios."], "Mira este detalle",
           "{nome} de cerca.", ["#hallazgos", "#producto"]),
}


def roteiro(nome: str, n: int, idioma: str = "pt-BR") -> str:
    nome = (nome or "este produto").strip()[:60]
    if idioma in FALAS:
        modelos, gancho, legenda, tags = FALAS[idioma]
        falas = [f.format(nome=nome) for f in modelos]
    else:
        gancho, legenda, tags = "Olha esse detalhe", "{nome} em detalhes.", ["#achadinhos", "#produto"]
        falas = None
    falas = falas or [f"Olha só {nome}! Dá para ver cada detalhe de pertinho.",
             "Repara no acabamento e no formato, do jeito que aparece na foto.",
             "É o tipo de produto que chama atenção logo de primeira.",
             "Mostrei de vários ângulos para você ver como ele é.",
             "Qual detalhe chamou mais a sua atenção? Conta nos comentários."]
    cenas = [{"narracao": falas[i % len(falas)] if i < n - 1 else falas[-1], "texto_tela": "", "ia": True,
              "quadro": "produto", "enquadramento": "close-up", "camera": "push_in", "cena": "",
              "movimento": "The camera slowly moves around the product on the table."} for i in range(n)]
    return json.dumps({"estilo": "maos", "estrategia": "apresentação", "alternativas": [], "angulo": "detalhes visíveis",
                       "ganchos_considerados": [], "titulo": nome, "gancho": gancho,
                       "continuidade": "Same table and daylight in every scene.", "cenas": cenas,
                       "legenda_post": legenda.format(nome=nome), "hashtags": tags},
                      ensure_ascii=False)
