"""Bancada da camada de visão local: amostras sintéticas controladas (defeitos e mudanças legítimas).

    python docs/visao/bancada.py            # gera as amostras, mede e escreve data/visao-bancada/resultados.json

Nada aqui chama serviços externos. As amostras são feitas a partir de produtos desenhados (conjunto de calibração)
e das fotos reais já existentes (conjunto de teste, não usado para escolher limiares). Isto é uma medida técnica
controlada, não prova comercial: defeitos reais de IA são mais variados que os simulados aqui.
"""
from __future__ import annotations

import ctypes
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
import visao  # noqa: E402

SAIDA = RAIZ / "data" / "visao-bancada"
W, H, FPS, N = 480, 854, 24, 72          # como os clipes de 480p da Magic Hour, 3 s
FFMPEG = shutil.which("ffmpeg") or str(next(RAIZ.glob(".venv/*/ffmpeg.exe"), "ffmpeg"))
REAIS = {"ram_na_mao": "d7eb8dce4d974fdab65df631b520fe00.png", "embalagem": "474cf399944241128d39ec4815e2f900.png"}

LEGITIMOS = ("perspectiva", "luz", "fundo", "panoramica", "tremor")
DEFEITOS = ("borrao", "deformacao", "cor", "texto", "salto", "parte_some", "objeto_surge")
ESPERADO = {"borrao": {"nitidez"}, "deformacao": {"forma", "nao_verificavel", "nao_confere"},
            "cor": {"cor"}, "texto": {"forma", "nao_confere"}, "salto": {"salto", "corte"},
            "parte_some": {"forma", "nao_verificavel", "nao_confere"},
            "objeto_surge": {"forma", "nao_verificavel", "nao_confere", "cor"}}


# ── produtos desenhados (calibração) ─────────────────────────────────────────────────────
def _fundo(rng, tom):
    base = np.full((1280, 720, 3), tom, np.uint8).astype(np.float32)
    ruido = cv2.GaussianBlur(rng.normal(0, 18, (1280, 720)).astype(np.float32), (0, 0), 3)[..., None]
    listras = (np.sin(np.arange(1280)[:, None, None] / 9.0) * 10).astype(np.float32)
    return np.clip(base + ruido + listras, 0, 255).astype(np.uint8)


def produto_desenhado(tipo: str):
    rng = np.random.default_rng({"garrafa": 1, "caixa": 2, "caneca": 3}[tipo])
    img = _fundo(rng, {"garrafa": (190, 205, 220), "caixa": (120, 130, 125), "caneca": (60, 80, 110)}[tipo])
    f = cv2.FONT_HERSHEY_DUPLEX
    if tipo == "garrafa":
        cv2.rectangle(img, (300, 250), (420, 330), (40, 40, 40), -1)
        cv2.rectangle(img, (230, 330), (490, 1050), (150, 90, 30), -1)
        cv2.rectangle(img, (250, 520), (470, 860), (245, 245, 245), -1)
        cv2.putText(img, "LUMIA", (262, 620), f, 1.9, (60, 30, 20), 3)
        cv2.putText(img, "SERUM 30ml", (270, 700), f, 0.9, (90, 60, 40), 2)
        for k in range(12):
            cv2.circle(img, (270 + 17 * k, 780), 5, (30 + 15 * k, 120, 200), -1)
    elif tipo == "caixa":
        cv2.rectangle(img, (110, 380), (610, 900), (40, 40, 200), -1)
        for k in range(5):
            cv2.line(img, (140 + 40 * k, 900), (320 + 40 * k, 380), (250, 250, 250), 9)
        cv2.putText(img, "NOVA RUN", (330, 470), f, 1.5, (255, 255, 255), 3)
        for k in range(40):
            cv2.line(img, (420 + 4 * k, 800), (420 + 4 * k, 860), (0, 0, 0) if k % 3 else (255, 255, 255), 2)
        cv2.putText(img, "42 BR", (430, 760), f, 1.0, (255, 255, 255), 2)
    else:
        cv2.rectangle(img, (180, 420), (520, 940), (235, 235, 230), -1)
        cv2.ellipse(img, (520, 680), (90, 130), 0, -90, 90, (235, 235, 230), 26)
        cv2.putText(img, "CAFE BOM", (205, 560), f, 1.3, (30, 60, 120), 3)
        for k in range(6):
            for j in range(4):
                cv2.circle(img, (220 + 55 * k, 640 + 60 * j), 14, (40 + 30 * j, 90, 30 + 30 * k), 3)
    return img


# ── geração dos clipes ───────────────────────────────────────────────────────────────────
def _capa(img):
    """Corta a foto para 9:16 e reduz para 480x854 (como o quadro que vai para a IA de vídeo)."""
    h, w = img.shape[:2]
    alvo = W / H
    if w / h > alvo:
        nw = int(h * alvo)
        img = img[:, (w - nw) // 2:(w - nw) // 2 + nw]
    else:
        nh = int(w / alvo)
        img = img[(h - nh) // 2:(h - nh) // 2 + nh]
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)


def _homografia(t, giro=0.0, incl=0.0, esc=1.0, dx=0.0, dy=0.0, rot=0.0):
    f = 1.3 * W
    k = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]])
    a, b, c = math.radians(giro), math.radians(incl), math.radians(rot)
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    hmat = k @ rz @ ry @ rx @ np.linalg.inv(k)
    s = np.array([[esc, 0, (1 - esc) * W / 2 + dx * W], [0, esc, (1 - esc) * H / 2 + dy * H], [0, 0, 1]])
    return s @ hmat


def _tremor(seed):
    rng = np.random.default_rng(seed)
    r = cv2.GaussianBlur(rng.normal(0, 1, (N, 3)).astype(np.float32), (0, 0), 4)
    return r / (np.abs(r).max(0) + 1e-6)


def _regiao_detalhe(img, m):
    """Retângulo do produto com mais bordas (letreiro/logotipo), para os defeitos de texto e peças."""
    g = cv2.Canny(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 80, 160).astype(np.float32) * (m > 0.5)
    centro = np.zeros_like(g)
    centro[int(0.12 * H):int(0.88 * H), int(0.18 * W):int(0.82 * W)] = 1       # longe das bordas do quadro
    g *= centro
    bw, bh = W // 4, H // 9
    soma = cv2.boxFilter(g, -1, (bw, bh), normalize=False)
    y, x = np.unravel_index(np.argmax(soma), soma.shape)
    return max(0, x - bw // 2), max(0, y - bh // 2), bw, bh


def gerar(base, m, caso: str, seed: int = 0) -> list:
    """Os quadros de um caso. Todos têm um leve "push-in" e tremor de mão, como os clipes reais."""
    sh = _tremor(seed)
    quadros = []
    rx, ry, rw, rh = _regiao_detalhe(base, m)
    fundo_novo = None
    if caso == "fundo":
        fundo_novo = cv2.GaussianBlur(_capa(produto_desenhado("caneca") if seed % 2 else _fundo(
            np.random.default_rng(9), (90, 140, 170))), (0, 0), 6)
    alfa = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2)[..., None]
    for i in range(N):
        t = i / (N - 1)
        img = base.copy()
        # defeitos que mudam a imagem antes do movimento (o produto em si)
        if caso == "borrao" and t > 0.3:
            img = cv2.GaussianBlur(img, (0, 0), 0.3 + 3.2 * (t - 0.3) / 0.7)
        if caso == "deformacao":
            img = _bojo(img, rx + rw // 2, ry + rh // 2, 0.13 * W, 0.9 * min(1, t / 0.6))
        if caso == "cor":
            lab = cv2.cvtColor(img.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
            lab[..., 1] += 16 * min(1, t / 0.5) * m
            lab[..., 2] += 24 * min(1, t / 0.5) * m
            img = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2BGR) * 255, 0, 255).astype(np.uint8)
        if caso == "texto" and t > 0.25:
            trecho = img[ry:ry + rh, rx:rx + rw]
            trocado = cv2.flip(np.roll(trecho, rw // 3, axis=1), 1)
            k = min(1, (t - 0.25) / 0.2)
            img[ry:ry + rh, rx:rx + rw] = (trecho * (1 - k) + trocado * k).astype(np.uint8)
        if caso == "parte_some" and t > 0.25:
            buraco = np.zeros(m.shape, np.uint8)
            buraco[ry:ry + rh, rx:rx + rw] = 255
            apagado = cv2.inpaint(img, buraco, 7, cv2.INPAINT_TELEA)
            k = min(1, (t - 0.25) / 0.2)
            img = (img * (1 - k) + apagado * k).astype(np.uint8)
        if caso == "objeto_surge" and t > 0.3:
            k = min(1, (t - 0.3) / 0.4)
            cx, cy = int(rx + rw * 0.5), int(H * 1.05 - k * (H * 1.05 - (ry + rh)))
            cv2.ellipse(img, (cx, cy), (int(0.045 * W), int(0.2 * H)), 8, 0, 360, (120, 150, 205), -1)
            cv2.ellipse(img, (cx, cy - int(0.17 * H)), (int(0.03 * W), int(0.02 * H)), 8, 0, 360, (170, 185, 225), -1)
        if caso == "fundo":
            img = (img * alfa + fundo_novo * (1 - alfa)).astype(np.uint8)
        if caso == "luz":
            ganho = 1.0 - 0.3 * t
            img = np.clip(img.astype(np.float32) * ganho + np.array([-6, 0, 8]) * t, 0, 255).astype(np.uint8)
        # movimento de câmera
        j = sh[i] * (3.0 if caso == "tremor" else 0.6)
        kw = dict(esc=1.0 + 0.06 * t, dx=0.004 * j[0], dy=0.004 * j[1], rot=0.4 * j[2])
        if caso == "perspectiva":
            kw.update(giro=16 * t, incl=-6 * t)
        if caso == "panoramica":
            kw.update(dx=-0.15 + 0.3 * t, rot=3 * t)
        if caso == "tremor":
            kw.update(dx=0.012 * j[0], dy=0.012 * j[1], rot=1.5 * j[2])
        if caso == "salto" and i >= N // 2:
            kw.update(dx=0.09, dy=0.03)
        hm = _homografia(t, **kw)
        quadros.append(cv2.warpPerspective(img, hm, (W, H), borderMode=cv2.BORDER_REFLECT))
    return quadros


def _bojo(img, cx, cy, raio, forca):
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    r = np.sqrt(dx * dx + dy * dy) / raio
    f = np.where(r < 1, 1 - forca * (1 - r) ** 2, 1.0)
    ang = np.where(r < 1, forca * 0.9 * (1 - r) ** 2, 0.0)       # torção + bojo: forma derretida
    mx = cx + (dx * np.cos(ang) - dy * np.sin(ang)) * f
    my = cy + (dx * np.sin(ang) + dy * np.cos(ang)) * f
    return cv2.remap(img, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def gravar(quadros, destino: Path):
    p = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "24", "-pix_fmt", "yuv420p",
                          str(destino)], stdin=subprocess.PIPE)
    for q in quadros:
        p.stdin.write(q.tobytes())
    p.stdin.close()
    p.wait()


# ── medição ─────────────────────────────────────────────────────────────────────────────
def pico_memoria_mb() -> float:
    if os.name != "nt":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024

    class C(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("a", ctypes.c_size_t), ("b", ctypes.c_size_t),
                    ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", ctypes.c_size_t), ("f", ctypes.c_size_t)]
    c = C()
    c.cb = ctypes.sizeof(C)
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.PeakWorkingSetSize / 2 ** 20


def avaliar(lim: dict, linhas: list[dict], conjunto: str) -> dict:
    tp = fp = fn = tn = certos = 0
    for r in linhas:
        if r["conjunto"] != conjunto:
            continue
        tipos = {s["tipo"] for s in visao.sinais(r["ev"], lim)}
        if r["caso"] in LEGITIMOS:
            fp += bool(tipos)
            tn += not tipos
        else:
            tp += bool(tipos)
            fn += not tipos
            certos += bool(tipos & ESPERADO[r["caso"]])
    return {"defeitos_detectados": f"{tp}/{tp + fn}", "tipo_certo": f"{certos}/{tp + fn}",
            "falsos_positivos": f"{fp}/{fp + tn}"}


def main(so_medir: bool = False):
    SAIDA.mkdir(parents=True, exist_ok=True)
    bases = {f"desenho_{k}": ("calibracao", produto_desenhado(k)) for k in ("garrafa", "caixa", "caneca")}
    for nome, arq in REAIS.items():
        img = visao.ler(RAIZ / "data" / "files" / arq)
        if img is not None:
            bases[f"foto_{nome}"] = ("teste", img)
    linhas, tempos = [], []
    for nome, (conjunto, original) in bases.items():
        base = _capa(original)
        m = visao.mascara(base)
        m = (m > 0.5).astype(np.float32) if m is not None else np.ones(base.shape[:2], np.float32)
        cv2.imwrite(str(SAIDA / f"{nome}.png"), base)
        ref = visao.Referencia(base)
        for seed, caso in enumerate(LEGITIMOS + DEFEITOS):
            arquivo = SAIDA / f"{nome}__{caso}.mp4"
            if not (so_medir and arquivo.exists()):
                quadros = gerar(base, m, caso, seed)
                gravar(quadros, arquivo)
                cv2.imwrite(str(SAIDA / f"{nome}__{caso}.jpg"),
                            np.hstack([cv2.resize(quadros[int((N - 1) * p)], (180, 320)) for p in (0.12, 0.5, 0.88)]))
            t0 = time.perf_counter()
            ev = visao.analisar_clipe(arquivo, ref)
            tempos.append(time.perf_counter() - t0)
            linhas.append({"base": nome, "conjunto": conjunto, "caso": caso, "legitimo": caso in LEGITIMOS, "ev": ev})
            print(f"{nome:22s} {caso:13s} {[s['tipo'] for s in visao.sinais(ev)]}", flush=True)
    resultado = {"limiares": visao.LIMIARES, "linhas": linhas,
                 "calibracao": avaliar(visao.LIMIARES, linhas, "calibracao"),
                 "teste": avaliar(visao.LIMIARES, linhas, "teste"),
                 "segundos_por_clipe": {"mediana": round(float(np.median(tempos)), 2), "max": round(max(tempos), 2)},
                 "pico_memoria_mb": round(pico_memoria_mb())}
    (SAIDA / "resultados.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1, default=float), "utf-8")
    print(json.dumps({k: resultado[k] for k in ("calibracao", "teste", "segundos_por_clipe", "pico_memoria_mb")}))


if __name__ == "__main__":
    main(so_medir="--medir" in sys.argv)
