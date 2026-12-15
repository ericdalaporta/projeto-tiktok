"""Vídeo de divulgação 9:16 feito SÓ com telas reais do app (capturas do Playwright) e FFmpeg, sem IA paga.

    python marketing/promo.py <pasta de capturas> [saída.mp4]

A pasta é a que `docs/ui/capturas.py` gera (arquivos `<tela>_390x844_<tema>.png`). Cada cena mostra uma tela do
celular rolando devagar, com uma frase curta. Nada aqui afirma resultado de venda, número de clientes ou depoimento:
o texto diz o que o app faz e que ele ainda está em desenvolvimento. Precisa do `ffmpeg` (com libass) no PATH.
Fica fora do app de propósito: não entra no Docker nem nas dependências do cliente."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

W, H, FPS = 720, 1280, 30
CENA, TRANSICAO = 3.6, 0.5

# (captura, frase) — a ordem conta a história: escolher o modo → configurar → receber o vídeo
CENAS = [
    ("inicio", "Vídeos curtos para TikTok Shop\na partir da foto do produto"),
    ("criar-1-moda", "Escolha o modo\n(aqui: Moda, sem narração)"),
    ("criar-2-moda", "Defina o estilo\ne o texto na tela"),
    ("criar-3-moda", "Revise antes de gerar:\no consumo aparece antes"),
    ("anuncio-pronto", "Assista, baixe\nou programe a publicação"),
]
FINAL = "Cenara (nome provisório)\nem desenvolvimento · telas reais do app"


def _caminho_filtro(p: Path) -> str:
    return p.as_posix().replace(":", "\\:")


def _ass(texto: str, dur: float, caminho: Path) -> None:
    linhas = texto.replace("\n", "\\N")
    fim = f"0:00:{dur:05.2f}"
    caminho.write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 720\nPlayResY: 1280\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, "
        "Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
        "Style: T,Segoe UI,46,&H00FFFFFF,&H00000000,&HB4101114,1,3,18,0,2,60,60,120\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Text\n"
        f"Dialogue: 0,0:00:00.30,{fim},T,{{\\fad(250,200)}}{linhas}\n", encoding="utf-8")


def _cena(img: Path, texto: str, saida: Path, tmp: Path) -> None:
    ass = tmp / (saida.stem + ".ass")
    _ass(texto, CENA, ass)
    # a captura do celular (390 px) vira 720 px de largura; se for mais alta que a tela, rola de cima para baixo
    filtro = (f"scale={W}:-2:flags=lanczos,pad=iw:max(ih\\,{H}):0:0:color=0x101114,"
              f"crop={W}:{H}:0:'(ih-{H})*min(t/{CENA - 0.6}\\,1)',fps={FPS},format=yuv420p,"
              f"subtitles='{_caminho_filtro(ass)}'")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", str(CENA), "-i", str(img),
                    "-vf", filtro, "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-an", str(saida)], check=True)


def _final(saida: Path, tmp: Path) -> None:
    ass = tmp / "final.ass"
    _ass(FINAL, CENA, ass)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", str(CENA), "-i",
                    f"color=c=0x101114:s={W}x{H}:r={FPS}", "-vf",
                    f"format=yuv420p,subtitles='{_caminho_filtro(ass)}'",
                    "-c:v", "libx264", "-crf", "21", "-an", str(saida)], check=True)


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    if not shutil.which("ffmpeg"):
        print("ffmpeg não encontrado no PATH")
        return 1
    pasta = Path(sys.argv[1])
    destino = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("saida") / "promo_app.mp4"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        partes = []
        for i, (nome, texto) in enumerate(CENAS):
            img = pasta / f"{nome}_390x844_dark.png"
            if not img.exists():
                print("faltou a captura", img.name, "(pulada)")
                continue
            partes.append(tmp / f"c{i}.mp4")
            _cena(img, texto, partes[-1], tmp)
        partes.append(tmp / "final.mp4")
        _final(partes[-1], tmp)
        # junta com transição suave
        entradas = sum((["-i", str(p)] for p in partes), [])
        cadeia, anterior, desloc = [], "0:v", 0.0
        for i in range(1, len(partes)):
            desloc += CENA - TRANSICAO
            rotulo = f"v{i}"
            cadeia.append(f"[{anterior}][{i}:v]xfade=transition=fade:duration={TRANSICAO}:offset={desloc:.2f}[{rotulo}]")
            anterior = rotulo
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", ";".join(cadeia),
                        "-map", f"[{anterior}]", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(destino)], check=True)
    print(destino, destino.stat().st_size // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
