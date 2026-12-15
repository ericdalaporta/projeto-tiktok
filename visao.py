"""Visão computacional local e gratuita: evidências objetivas para a revisão das cenas.

Tudo aqui é opcional. Sem numpy/OpenCV/onnxruntime, ou sem os pesos, as funções devolvem None (ou um estado
"indisponivel") e o app segue exatamente como antes. Nada chama serviços pagos; os pesos oficiais são baixados uma
vez (download gratuito) para DATA_DIR/modelos, que não vai para o git.

O que fica (medido em amostras sintéticas e nos clipes reais, veja docs/visao):
- OpenCV: nitidez, fluxo óptico (saltos de movimento, cintilação), alinhamento por pontos (SIFT + RANSAC), SSIM e
  cor (Lab) só depois de alinhar a cena à foto.
- Segmentação U²-Netp (pesos do rembg, em ONNX direto, sem o pacote rembg): a região do produto na foto.
- Tesseract (se o executável existir): leitura de textos com confiança; nunca inventa: abaixo da confiança fica
  "inconclusivo".
- Depth Anything V2 Small (ONNX): profundidade para a foto em movimento com paralaxe (opcional).
"""
from __future__ import annotations

import difflib
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Optional

log = logging.getLogger("open-higgsfield")

try:                                                   # dependências opcionais
    import numpy as np
    import cv2
except Exception:                                      # noqa: BLE001 (qualquer falha de import desliga a camada)
    np = cv2 = None

DATA = Path(os.environ.get("DATA_DIR") or Path(__file__).parent / "data").resolve()
MODELOS = Path(os.environ.get("VISAO_MODELOS") or DATA / "modelos")

# nome do arquivo, endereço oficial, tamanho mínimo esperado (bytes) e licença do peso
PESOS = {
    "segmentacao": ("u2netp.onnx", "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx",
                    4_000_000, "Apache-2.0 (U-2-Net)"),
    "profundidade": ("depth-anything-v2-small.onnx",
                     "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx",
                     90_000_000, "Apache-2.0 (só o Small; Base/Large são não comerciais)"),
}

_sessoes: dict = {}
_falhas: dict = {}                                     # nome -> instante da última falha (tenta de novo depois)
_trava = threading.Lock()
# operações pesadas (redes neurais, fluxo óptico) uma de cada vez: não disputam a CPU com a montagem
PESADO = threading.BoundedSemaphore(max(1, int(os.environ.get("VISAO_PARALELO") or 1)))


def disponivel() -> bool:
    return np is not None and cv2 is not None and os.environ.get("VISAO_DESLIGADA") != "1"


_importa: dict = {}


def importa_sem_travar(modulo: str) -> bool:
    """Testa o import num processo à parte, uma vez: certas versões de onnxruntime/ctranslate2 derrubam o processo
    (falha nativa, sem exceção) com um runtime C++ antigo do Windows. Assim o app nunca cai por causa delas."""
    if modulo not in _importa:
        if getattr(sys, "frozen", False):
            _importa[modulo] = True                    # app empacotado: sem interpretador à parte para testar
        else:
            try:
                r = subprocess.run([sys.executable, "-I", "-c", f"import {modulo}"], capture_output=True, timeout=120)
                _importa[modulo] = r.returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                _importa[modulo] = False
            if not _importa[modulo]:
                log.warning("visao: %s indisponível neste computador", modulo)
    return _importa[modulo]


def _ort():
    if not importa_sem_travar("onnxruntime"):
        return None
    try:
        import onnxruntime
        return onnxruntime
    except Exception:                                  # noqa: BLE001 (DLL ausente no Windows, etc.)
        return None


def _baixar(nome: str) -> Optional[Path]:
    arquivo, url, minimo, _ = PESOS[nome]
    destino = MODELOS / arquivo
    if destino.exists() and destino.stat().st_size >= minimo:
        return destino
    if os.environ.get("VISAO_BAIXAR", "1") == "0":
        return None
    MODELOS.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(".part")
    log.info("visao: baixando %s (uma vez)", arquivo)
    with urllib.request.urlopen(url, timeout=60) as r, open(parcial, "wb") as f:   # noqa: S310 (URL fixa, oficial)
        shutil.copyfileobj(r, f, 1 << 20)
    if parcial.stat().st_size < minimo:
        parcial.unlink(missing_ok=True)
        raise OSError(f"download incompleto de {arquivo}")
    parcial.replace(destino)
    return destino


def sessao(nome: str):
    """Carrega o modelo na primeira vez e reaproveita depois. Falhou? Tenta de novo só após 10 minutos."""
    with _trava:
        if nome in _sessoes:
            return _sessoes[nome]
        if time.time() - _falhas.get(nome, 0) < 600 or not disponivel():
            return None
        ort = _ort()
        try:
            arquivo = _baixar(nome) if ort else None
            if not arquivo:
                _falhas[nome] = time.time()
                return None
            opcoes = ort.SessionOptions()
            opcoes.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))
            s = ort.InferenceSession(str(arquivo), opcoes, providers=["CPUExecutionProvider"])
        except Exception:                              # noqa: BLE001
            log.warning("visao: modelo %s indisponível", nome, exc_info=True)
            _falhas[nome] = time.time()
            return None
        _sessoes[nome] = s
        return s


# ── utilidades ──────────────────────────────────────────────────────────────────────────
def ler(path) -> Optional["np.ndarray"]:
    dados = np.fromfile(str(path), dtype=np.uint8)     # aceita acentos no caminho (Windows)
    return cv2.imdecode(dados, cv2.IMREAD_COLOR) if dados.size else None


def _reduzir(img, lado: int):
    h, w = img.shape[:2]
    s = lado / max(h, w)
    return cv2.resize(img, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA) if s < 1 else img


def quadros_do_clipe(clipe, largura: int = 192, maximo: int = 240) -> tuple[list, float]:
    """Todos os quadros do clipe, pequenos (para o fluxo óptico), e o fps."""
    cap = cv2.VideoCapture(str(clipe))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    saida = []
    while len(saida) < maximo:
        ok, q = cap.read()
        if not ok:
            break
        h, w = q.shape[:2]
        saida.append(cv2.resize(q, (largura, max(2, round(h * largura / w))), interpolation=cv2.INTER_AREA))
    cap.release()
    return saida, float(fps)


# ── segmentação (U²-Netp) ───────────────────────────────────────────────────────────────
def mascara(img) -> Optional["np.ndarray"]:
    """Probabilidade (0..1) de cada pixel ser o objeto principal. None sem o modelo."""
    s = sessao("segmentacao")
    if s is None:
        return None
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (320, 320), interpolation=cv2.INTER_AREA).astype(np.float32)
    x = x / max(1.0, float(x.max()))
    x = (x - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
    with PESADO:
        y = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0, 0]
    y = (y - y.min()) / max(1e-6, float(y.max() - y.min()))
    return cv2.resize(y, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)


def caixa_da_mascara(m, limiar: float = 0.5, margem: float = 0.04) -> Optional[tuple[int, int, int, int]]:
    ys, xs = np.nonzero(m > limiar)
    if xs.size < 0.01 * m.size:
        return None
    h, w = m.shape
    dx, dy = int(margem * w), int(margem * h)
    return max(0, xs.min() - dx), max(0, ys.min() - dy), min(w, xs.max() + dx + 1), min(h, ys.max() + dy + 1)


def recortar_produto(img, m=None):
    """Produto isolado em fundo neutro (o "remover fundo" do rembg), para comparações que não devem ver o cenário."""
    m = mascara(img) if m is None else m
    if m is None:
        return img
    cx = caixa_da_mascara(m)
    alfa = np.clip((m - 0.3) / 0.4, 0, 1)[..., None]
    fundo = np.full_like(img, 127)
    sem_fundo = (img * alfa + fundo * (1 - alfa)).astype(np.uint8)
    return sem_fundo[cx[1]:cx[3], cx[0]:cx[2]] if cx else sem_fundo


# ── medidas clássicas (OpenCV) ──────────────────────────────────────────────────────────
def nitidez(cinza, mascara_bool=None) -> float:
    """Energia de bordas dividida pelo contraste: escurecer ou clarear a cena não conta como perder nitidez."""
    g = cinza.astype(np.float32)
    lap = cv2.Laplacian(g, cv2.CV_32F, ksize=3)
    sel = mascara_bool if mascara_bool is not None and mascara_bool.any() else np.ones(g.shape, bool)
    return float(lap[sel].var() / (g[sel].var() + 1.0))


def ssim_mapa(a, b):
    """SSIM (Wang et al. 2004, janela gaussiana 11/1.5) em tons de cinza, mapa por pixel."""
    a, b = a.astype(np.float32), b.astype(np.float32)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    g = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)  # noqa: E731
    ma, mb = g(a), g(b)
    va, vb, cov = g(a * a) - ma * ma, g(b * b) - mb * mb, g(a * b) - ma * mb
    return ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))


_sift = None


def _pontos(cinza, m=None):
    global _sift
    if _sift is None:
        _sift = cv2.SIFT_create(nfeatures=1500)
    return _sift.detectAndCompute(cinza, None if m is None else m.astype(np.uint8) * 255)


def alinhar(ref_cinza, ref_pontos, quadro_cinza) -> Optional[dict]:
    """Homografia foto→quadro por pontos SIFT e RANSAC. Um produto rígido que só mudou de ângulo é explicado por ela;
    o que não se explica (deformação, peças trocadas) aparece depois na comparação alinhada."""
    kp1, d1 = ref_pontos
    kp2, d2 = _pontos(quadro_cinza)
    if d1 is None or d2 is None or len(kp1) < 8 or len(kp2) < 8:
        return None
    pares = cv2.BFMatcher(cv2.NORM_L2).knnMatch(d1, d2, k=2)
    bons = [m for m, *n in pares if n and m.distance < 0.75 * n[0].distance]
    if len(bons) < 12:
        return {"ok": False, "pares": len(bons), "inliers": 0, "fracao": 0.0}
    src = np.float32([kp1[m.queryIdx].pt for m in bons])
    dst = np.float32([kp2[m.trainIdx].pt for m in bons])
    hmat, inl = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
    n = int(inl.sum()) if inl is not None else 0
    if hmat is None or n < 12:
        return {"ok": False, "pares": len(bons), "inliers": n, "fracao": n / len(bons)}
    det = float(np.linalg.det(hmat[:2, :2]))
    plausivel = 0.05 < det < 20 and abs(hmat[2, 0]) < 0.003 and abs(hmat[2, 1]) < 0.003
    return {"ok": bool(plausivel), "pares": len(bons), "inliers": n, "fracao": n / len(bons), "H": hmat,
            "escala": float(np.sqrt(abs(det)))}


class Referencia:
    """A foto do produto preparada uma vez: região do produto (segmentação) e pontos para alinhar."""

    def __init__(self, foto, lado: int = 720):
        img = ler(foto) if not isinstance(foto, np.ndarray) else foto
        if img is None:
            raise ValueError("foto ilegível")
        self.img = _reduzir(img, lado)
        self.cinza = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY)
        m = mascara(self.img)
        self.segmentada = m is not None
        self.mascara = (m > 0.5) if m is not None else np.ones(self.cinza.shape, bool)
        if self.mascara.mean() < 0.02:                  # segmentação vazia: usa a foto inteira
            self.mascara = np.ones(self.cinza.shape, bool)
        self.pontos = _pontos(self.cinza, self.mascara)
        cx = caixa_da_mascara(self.mascara.astype(np.float32))
        self.caixa = cx or (0, 0, self.img.shape[1], self.img.shape[0])
        self.entorno = cv2.dilate(self.mascara.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0
        self.lab = cv2.cvtColor(self.img.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)


def comparar_quadro(ref: Referencia, quadro) -> dict:
    """Evidências de um quadro contra a foto. Primeiro alinha (o ângulo e o enquadramento mudam de propósito); só
    então compara estrutura (SSIM local), cor (relativa ao cenário) e nitidez (relativa ao contraste)."""
    q = _reduzir(quadro, 720)
    qc = cv2.cvtColor(q, cv2.COLOR_BGR2GRAY)
    out: dict = {}
    al = alinhar(ref.cinza, ref.pontos, qc)
    confiavel = bool(al and al.get("ok") and al["inliers"] >= 15 and al["fracao"] >= 0.45)
    out["alinhamento"] = {**{k: (round(v, 3) if isinstance(v, float) else v) for k, v in (al or {}).items() if k != "H"},
                          "confiavel": confiavel}
    if al and al.get("ok"):
        h, w = ref.cinza.shape
        alinhado = cv2.warpPerspective(q, al["H"], (w, h), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR)
        valido = cv2.warpPerspective(np.ones(qc.shape, np.uint8), al["H"], (w, h),
                                     flags=cv2.WARP_INVERSE_MAP | cv2.INTER_NEAREST)
        valido = cv2.erode(valido, np.ones((9, 9), np.uint8)) > 0
        regiao = ref.mascara & valido
        out["cobertura"] = round(float(regiao.sum() / max(1, ref.mascara.sum())), 3)
        if regiao.sum() > 500:
            # a foto passa pela mesma resolução efetiva do quadro: comparamos estrutura, não definição de câmera
            esc = min(1.0, al["escala"])
            base = ref.img if esc > 0.95 else cv2.resize(cv2.resize(ref.img, None, fx=esc, fy=esc,
                                                                    interpolation=cv2.INTER_AREA), (w, h))
            g1 = cv2.GaussianBlur(cv2.cvtColor(base, cv2.COLOR_BGR2GRAY), (5, 5), 1.2)
            g2 = cv2.GaussianBlur(cv2.cvtColor(alinhado, cv2.COLOR_BGR2GRAY), (5, 5), 1.2)
            mapa = ssim_mapa(g1, g2)
            out["ssim"] = round(float(mapa[regiao].mean()), 3)
            out["ssim_local"], out["pior_regiao"] = _pior_janela(mapa, regiao)
            lab = cv2.cvtColor(alinhado.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
            dp = _desvio_ab(lab, ref.lab, regiao)
            cenario = valido & ~ref.entorno
            dc = _desvio_ab(lab, ref.lab, cenario) if cenario.sum() > 0.05 * cenario.size else np.zeros(2)
            out["delta_cor"] = round(float(np.hypot(*dp)), 1)              # ΔE de cromaticidade (a*, b*) no produto
            out["delta_cor_rel"] = round(float(np.hypot(*(dp - dc))), 1)  # descontado o que mudou no cenário todo
            out["delta_luz"] = round(float(np.median(lab[..., 0][regiao]) - np.median(ref.lab[..., 0][regiao])), 1)
            out["nitidez_rel"] = round(nitidez(g2, regiao) / max(1e-6, nitidez(g1, regiao)), 3)
    return out


def _desvio_ab(lab, ref_lab, regiao):
    return np.array([np.median(lab[..., c][regiao]) - np.median(ref_lab[..., c][regiao]) for c in (1, 2)])


def _lugar(fy: float, fx: float) -> str:
    v = "alto" if fy < 1 / 3 else "baixo" if fy >= 2 / 3 else "meio"
    return v + ("-esquerda" if fx < 1 / 3 else "-direita" if fx >= 2 / 3 else "")


def _pior_janela(mapa, regiao) -> tuple[Optional[float], str]:
    """O trecho do produto (janela de ~1/7 da imagem) que menos se parece com a foto depois de alinhar."""
    h, w = mapa.shape
    k = max(15, min(h, w) // 7) | 1
    r = regiao.astype(np.float32)
    cobre = cv2.boxFilter(r, -1, (k, k))
    media = cv2.boxFilter(mapa * r, -1, (k, k)) / np.maximum(cobre, 1e-6)
    media = np.where(cobre > 0.6, media, 9.0)
    y, x = np.unravel_index(int(np.argmin(media)), media.shape)
    if media[y, x] > 1.5:
        return None, ""
    return round(float(media[y, x]), 3), _lugar(y / h, x / w)


def movimento(quadros: list, fps: float) -> dict:
    """Fluxo óptico entre quadros seguidos: velocidade típica, saltos bruscos, cortes e cintilação de luz."""
    if len(quadros) < 3:
        return {}
    cinzas = [cv2.cvtColor(q, cv2.COLOR_BGR2GRAY) for q in quadros]
    largura = cinzas[0].shape[1]
    mags, medios, luz = [], [], []
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    with PESADO:
        for a, b in zip(cinzas, cinzas[1:]):
            f = dis.calc(a, b, None)
            mags.append(float(np.median(np.linalg.norm(f, axis=2))) / largura * 100)    # % da largura por quadro
            medios.append(f.reshape(-1, 2).mean(0) / largura * 100)
            luz.append(float(b.mean()) - float(a.mean()))
    mags, medios, luz = np.array(mags), np.array(medios), np.array(luz)
    saltos, cortes = [], []
    for t in range(len(mags)):
        viz = np.concatenate([mags[max(0, t - 4):t], mags[t + 1:t + 5]])
        base = float(np.median(viz)) if viz.size else 0.0
        if mags[t] > max(3.0 * base, base + 1.5):               # bem acima dos vizinhos e > 1,5% da largura
            saltos.append(round((t + 1) / fps, 2))
        dif = float(np.mean(cv2.absdiff(cinzas[t], cinzas[t + 1])))
        if dif > 40 and mags[t] < 1.0:                           # tudo mudou sem movimento coerente: corte
            cortes.append(round((t + 1) / fps, 2))
    acel = np.linalg.norm(np.diff(medios, axis=0), axis=1) if len(medios) > 1 else np.zeros(1)
    cintila = [round((t + 1) / fps, 2) for t in range(len(luz))
               if abs(luz[t]) > max(6.0, 4 * float(np.median(np.abs(luz)) + 0.5))]
    return {"velocidade": round(float(np.median(mags)), 2), "pico": round(float(mags.max()), 2),
            "tremor": round(float(np.median(acel)), 3), "saltos": saltos[:5], "cortes": cortes[:5],
            "cintilacao": cintila[:5], "quadros": len(quadros)}


# ── leitura de texto (Tesseract opcional) ───────────────────────────────────────────────
def tesseract() -> Optional[str]:
    caminho = os.environ.get("TESSERACT") or shutil.which("tesseract")
    if not caminho and os.name == "nt":
        for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", "")):
            p = Path(base, "Programs" if "Local" in base else "", "Tesseract-OCR", "tesseract.exe")
            if base and p.exists():
                return str(p)
    return caminho


def _ocr_tsv(binario: str, img) -> list[tuple[str, float]]:
    ok, png = cv2.imencode(".png", img)
    r = subprocess.run([binario, "stdin", "stdout", "--psm", "11", "-l", "eng", "tsv"], input=png.tobytes(),
                       capture_output=True, timeout=30, check=False)
    palavras = []
    for linha in r.stdout.decode("utf-8", "ignore").splitlines()[1:]:
        c = linha.split("\t")
        if len(c) >= 12 and c[11].strip():
            try:
                palavras.append((c[11].strip(), float(c[10])))
            except ValueError:
                continue
    return palavras


def ler_textos(img, minimo: float = 75.0) -> dict:
    """Textos do produto com confiança. Gira (0/90/180/270), recorta, aumenta o contraste (CLAHE) e amplia antes
    de ler. Só devolve palavras com confiança alta; o resto vira "inconclusivo", nunca um palpite."""
    binario = tesseract()
    if not binario or not disponivel():
        return {"estado": "indisponivel"}
    m = mascara(img)
    cx = caixa_da_mascara(m) if m is not None else None
    base = img[cx[1]:cx[3], cx[0]:cx[2]] if cx else img
    cinza = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
    fator = max(1.0, 1400 / max(cinza.shape))
    cinza = cv2.resize(cinza, None, fx=fator, fy=fator, interpolation=cv2.INTER_CUBIC)
    cinza = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(cinza)
    achados: dict[str, float] = {}
    duvidosos: set[str] = set()
    with PESADO:
        for giro in (None, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180, cv2.ROTATE_90_COUNTERCLOCKWISE):
            g = cinza if giro is None else cv2.rotate(cinza, giro)
            for variante in (g, 255 - g):
                for palavra, conf in _ocr_tsv(binario, variante):
                    limpa = re.sub(r"[^0-9A-Za-zÀ-ÿ]", "", palavra)
                    if len(limpa) < 3:
                        continue
                    if conf >= minimo:
                        achados[limpa] = max(conf, achados.get(limpa, 0))
                    elif conf >= 30:
                        duvidosos.add(limpa)
    textos = [{"texto": t, "confianca": round(c)} for t, c in sorted(achados.items(), key=lambda x: -x[1])][:8]
    return {"estado": "lido" if textos else "inconclusivo", "textos": textos,
            "duvidosos": sorted(duvidosos - set(achados))[:8]}


def confere_marca(marca: str, leitura: dict) -> Optional[dict]:
    """A marca informada aparece na leitura? `confere` é True ou None (não confirmado); nunca False."""
    if not marca or leitura.get("estado") != "lido":
        return None
    alvo = re.sub(r"[^0-9a-z]", "", marca.lower())
    melhor = max((difflib.SequenceMatcher(None, alvo, t["texto"].lower()).ratio(), t["texto"])
                 for t in leitura["textos"])
    # só confirma, nunca nega: nos testes reais o Tesseract leu "EXD" com confiança 83 onde estava "Asgard"
    return {"semelhanca": round(melhor[0], 2), "lido": melhor[1], "confere": True if melhor[0] >= 0.8 else None}


# ── conjunto: evidências de um clipe e parecer combinado ─────────────────────────────────
LIMIARES = {             # escolhidos só com o conjunto de calibração (produtos desenhados); veja docs/visao
    "salto": 1,          # quantidade de saltos bruscos de movimento
    "ssim_local": 0.60,  # pior trecho do produto depois de alinhar (só com alinhamento confiável)
    "delta_cor": 16.0,   # ΔE de cromaticidade (a*, b*) no produto, também descontado o cenário
    "nitidez_rel": 0.35,  # nitidez/contraste do quadro ÷ o mesmo da foto, na mesma resolução
}


_referencias: dict = {}


def referencia(foto) -> Referencia:
    """A foto preparada (segmentação e pontos) é reaproveitada entre as cenas do mesmo produto."""
    chave = (str(foto), Path(foto).stat().st_mtime)
    with _trava:
        if chave in _referencias:
            return _referencias[chave]
    ref = Referencia(foto)
    with _trava:
        if len(_referencias) >= 4:
            _referencias.pop(next(iter(_referencias)))
        _referencias[chave] = ref
    return ref


def resumo(ev: dict) -> dict:
    """O que vale guardar na cena: as medidas principais de cada quadro e do movimento."""
    chaves = ("ssim_local", "pior_regiao", "delta_cor", "delta_cor_rel", "nitidez_rel")
    return {"movimento": {k: ev["movimento"].get(k) for k in ("velocidade", "pico", "saltos", "cortes")}
            if ev.get("movimento") else {},
            "quadros": [{"alinhado": bool((q.get("alinhamento") or {}).get("confiavel")),
                         **{k: q[k] for k in chaves if k in q}} for q in ev.get("quadros") or []],
            "segundos": ev.get("segundos")}


def analisar_clipe(clipe, referencia, quadros_revisao: Optional[list] = None) -> Optional[dict]:
    """Evidências locais de um clipe. `quadros_revisao`: os quadros que a revisão já extraiu (reaproveitados)."""
    if not disponivel():
        return None
    t0 = time.perf_counter()
    ref = referencia if isinstance(referencia, Referencia) else globals()["referencia"](referencia)
    pequenos, fps = quadros_do_clipe(clipe)
    mov = movimento(pequenos, fps)
    imagens = [ler(p) for p in quadros_revisao] if quadros_revisao else _amostrar(clipe, 3)
    por_quadro = [comparar_quadro(ref, q) for q in imagens if q is not None]
    return {"movimento": mov, "quadros": por_quadro, "segmentacao": ref.segmentada,
            "segundos": round(time.perf_counter() - t0, 2)}


def _amostrar(clipe, n: int) -> list:
    cap = cv2.VideoCapture(str(clipe))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    saida = []
    for k in range(n):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (0.12 + 0.76 * k / max(1, n - 1))))
        ok, q = cap.read()
        if ok:
            saida.append(q)
    cap.release()
    return saida


def sinais(ev: dict, lim: dict = LIMIARES) -> list[dict]:
    """Sinais objetivos (sem nota única). Cada um diz o que foi medido e onde; nenhum é prova sozinho."""
    out = []
    mov = ev.get("movimento") or {}
    if len(mov.get("saltos") or []) >= lim["salto"]:
        out.append({"tipo": "salto", "descricao": "movimento brusco em " + ", ".join(f"{t:g}s" for t in mov["saltos"])})
    if mov.get("cortes"):
        out.append({"tipo": "corte", "descricao": "troca repentina de imagem em " + ", ".join(f"{t:g}s" for t in mov["cortes"])})
    if mov.get("cintilacao") and not mov.get("saltos"):
        out.append({"tipo": "cintilacao", "descricao": "variação brusca de luz em " + ", ".join(f"{t:g}s" for t in mov["cintilacao"])})
    qs = ev.get("quadros") or []
    for k, q in enumerate(qs, 2):                 # quadros 2..4, como na imagem da revisão (1 é a foto)
        confiavel = (q.get("alinhamento") or {}).get("confiavel")
        cor = min(q.get("delta_cor", 0), q.get("delta_cor_rel", 0)) > lim["delta_cor"]
        borrado = "nitidez_rel" in q and q["nitidez_rel"] < lim["nitidez_rel"]
        if cor:
            out.append({"tipo": "cor", "quadro": k, "descricao": f"cor do produto mudou (ΔE {q['delta_cor']:g})"})
        if borrado:
            out.append({"tipo": "nitidez", "quadro": k, "descricao": "produto bem menos nítido que na foto"})
        if (confiavel and not (cor or borrado) and q.get("ssim_local") is not None   # cor/borrão já explicam
                and q["ssim_local"] < lim["ssim_local"]):
            out.append({"tipo": "forma", "quadro": k, "descricao": f"trecho {q['pior_regiao'] or 'do produto'} "
                        "não corresponde à foto mesmo depois de alinhar (forma, peça, dedo ou texto)"})
    alinhou = [bool((q.get("alinhamento") or {}).get("ok")) for q in qs]
    if qs and not any(alinhou):
        out.append({"tipo": "nao_verificavel", "descricao": "não foi possível alinhar a cena à foto (ângulo muito "
                    "diferente, produto encoberto ou trocado)"})
    elif alinhou and alinhou[0] and not all(alinhou):
        k = alinhou.index(False) + 2
        out.append({"tipo": "nao_confere", "quadro": k, "descricao": f"a partir do quadro {k} o produto deixa de "
                    "corresponder à foto (virou muito, foi encoberto ou mudou de forma)"})
    return _agrupar(out)


def _agrupar(lista: list[dict]) -> list[dict]:
    vistos: dict[str, dict] = {}
    for s in lista:
        if s["tipo"] in vistos:
            if "quadro" in s:
                vistos[s["tipo"]].setdefault("quadros", []).append(s["quadro"])
            continue
        s = dict(s)
        if "quadro" in s:
            s["quadros"] = [s.pop("quadro")]
        vistos[s["tipo"]] = s
    return list(vistos.values())


def combinar(qc_llm: Optional[dict], local: Optional[list]) -> dict:
    """Junta a revisão por IA com os sinais locais, sem nota única: diz se concordam e o que conferir."""
    if local is None:
        return {"estado": "sem_local"}
    objetivos = [s for s in local if s["tipo"] not in ("nao_verificavel", "nao_confere")]
    duvida = any(s["tipo"] in ("nao_verificavel", "nao_confere") for s in local)
    llm_feita = bool(qc_llm and qc_llm.get("estado") == "feita")
    llm_ok = bool(llm_feita and qc_llm.get("ok"))
    if not llm_feita:
        acordo = "so_local"
    elif llm_ok and objetivos:
        acordo = "divergem"            # a IA aprovou, mas a medição achou algo: conferir antes de usar
    elif not llm_ok and not objetivos and not duvida:
        acordo = "divergem"            # a IA reprovou e a medição não confirma: pode ser falso alarme da IA
    elif duvida and not objetivos:
        acordo = "incerto"             # a medição não consegue afirmar nada: vale olhar a cena
    else:
        acordo = "concordam"
    return {"estado": "feita", "acordo": acordo, "sinais": local}


# ── a foto enviada: orientação, qualidade e onde estão os detalhes ────────────────────────
def orientacao_exif(dados: bytes) -> int:
    """Orientação EXIF (1 a 8) de um JPEG; 1 quando não há. Leitura direta dos bytes, sem biblioteca."""
    if dados[:2] != b"\xff\xd8":
        return 1
    i = 2
    while i + 4 <= len(dados) and dados[i] == 0xFF:
        marcador, tam = dados[i + 1], int.from_bytes(dados[i + 2:i + 4], "big")
        if marcador == 0xE1 and dados[i + 4:i + 10] == b"Exif\x00\x00":
            t = dados[i + 10:i + 2 + tam]
            ordem = "little" if t[:2] == b"II" else "big"
            if len(t) < 8:
                return 1
            ifd = int.from_bytes(t[4:8], ordem)
            if ifd + 2 > len(t):
                return 1
            for k in range(int.from_bytes(t[ifd:ifd + 2], ordem)):
                e = ifd + 2 + 12 * k
                if e + 12 <= len(t) and int.from_bytes(t[e:e + 2], ordem) == 0x0112:
                    valor = int.from_bytes(t[e + 8:e + 10], ordem)
                    return valor if 1 <= valor <= 8 else 1
            return 1
        if marcador in (0xDA, 0xD9):
            break
        i += 2 + tam
    return 1


def avaliar_foto(foto) -> Optional[dict]:
    """Medidas objetivas da foto do produto (sem modelo): tamanho, nitidez, exposição, reflexos e densidade de
    detalhes, com avisos para a pessoa. A nitidez usa o melhor quarto da imagem: fundo desfocado não conta."""
    img = foto if isinstance(foto, np.ndarray) else ler(foto)
    if img is None:
        return None
    h, w = img.shape[:2]
    p = _reduzir(img, 1024)
    cinza = cv2.cvtColor(p, cv2.COLOR_BGR2GRAY)
    gh, gw = cinza.shape
    blocos = [nitidez(cinza[y:y + gh // 4, x:x + gw // 4]) for y in range(0, gh - gh // 4 + 1, gh // 4)
              for x in range(0, gw - gw // 4 + 1, gw // 4)]
    nit = float(np.percentile(blocos, 75)) if blocos else nitidez(cinza)
    hsv = cv2.cvtColor(p, cv2.COLOR_BGR2HSV)
    m = {"largura": w, "altura": h, "nitidez": round(nit, 3), "luz": round(float(cinza.mean()), 1),
         "escuro": round(float((cinza < 25).mean()), 3), "estourado": round(float((cinza > 250).mean()), 3),
         "reflexo": round(float(((hsv[..., 2] > 245) & (hsv[..., 1] < 30)).mean()), 4),
         "detalhe": round(float((cv2.Canny(cinza, 80, 160) > 0).mean()), 3)}
    avisos = []
    if min(w, h) < 480:
        avisos.append(f"Foto pequena ({w}×{h}): o produto pode ficar borrado no vídeo. Se puder, envie uma maior.")
    if nit < LIMITES_FOTO["nitidez"]:
        avisos.append("A foto parece desfocada: as cenas herdam o desfoque. Uma foto mais nítida ajuda.")
    if m["luz"] < LIMITES_FOTO["luz"] and m["escuro"] > 0.45:
        avisos.append("A foto está escura: detalhes do produto podem sumir nas cenas.")
    if m["estourado"] > LIMITES_FOTO["estourado"]:
        avisos.append("Partes da foto estão estouradas (brancas demais): esses detalhes não podem ser recuperados.")
    m["avisos"] = avisos
    return m


LIMITES_FOTO = {"nitidez": 0.8, "luz": 55, "estourado": 0.12}   # calibrados em fotos reais e versões degradadas


def regiao_de_detalhe(img, proporcao: float = 9 / 16, fracao: float = 0.6, m=None) -> Optional[tuple[int, int, int, int]]:
    """A janela (x0, y0, x1, y1), na proporção do vídeo, com mais detalhe visível (bordas) do PRODUTO: para um plano
    de detalhe tirado da própria foto, sem gerar nada. Só contam as bordas dentro da máscara do produto (`m`, mesmo
    tamanho da foto) ou, sem ela, com peso maior no centro (tapete, mão e fundo também têm textura). None se a janela
    não for bem menor que a foto."""
    h, w = img.shape[:2]
    jw = int(min(w, h * proporcao) * fracao)
    jh = int(jw / proporcao)
    if jw < 2 or jh > h or jw > w:
        return None
    p = _reduzir(img, 720)
    esc = p.shape[1] / w
    bordas = (cv2.Canny(cv2.cvtColor(p, cv2.COLOR_BGR2GRAY), 80, 160) > 0).astype(np.float32)
    if m is not None:
        dentro = cv2.resize((m > 0.5).astype(np.uint8), (p.shape[1], p.shape[0]), interpolation=cv2.INTER_NEAREST)
        if dentro.mean() < 0.02:
            return None
        bordas *= cv2.dilate(dentro, np.ones((9, 9), np.uint8)).astype(np.float32)
    else:
        yy, xx = np.mgrid[0:p.shape[0], 0:p.shape[1]].astype(np.float32)
        bordas *= np.exp(-(((xx / p.shape[1] - 0.5) / 0.3) ** 2 + ((yy / p.shape[0] - 0.5) / 0.3) ** 2))
    soma = cv2.integral(bordas)
    pw, ph = max(1, int(jw * esc)), max(1, int(jh * esc))
    passo = max(1, min(pw, ph) // 10)
    melhor, onde = -1.0, None
    for y in range(0, bordas.shape[0] - ph + 1, passo):
        for x in range(0, bordas.shape[1] - pw + 1, passo):
            v = soma[y + ph, x + pw] - soma[y, x + pw] - soma[y + ph, x] + soma[y, x]
            if v > melhor:
                melhor, onde = float(v), (x, y)
    if onde is None or melhor <= 0:
        return None
    x0, y0 = int(onde[0] / esc), int(onde[1] / esc)
    x0, y0 = min(max(0, x0), w - jw), min(max(0, y0), h - jh)
    return x0, y0, x0 + jw, y0 + jh


def separacao(img) -> Optional[dict]:
    """Quão bem o produto se separa do fundo (segmentação local). Serve para decidir se a animação com profundidade
    é segura: com separação ruim, o produto poderia "rasgar" e fica o zoom de sempre. None sem o modelo."""
    m = mascara(_reduzir(img, 720))
    if m is None:
        return None
    fg = m > 0.5
    n, rotulos, stats, _ = cv2.connectedComponentsWithStats(fg.astype(np.uint8))
    areas = sorted((int(a) for a in stats[1:, cv2.CC_STAT_AREA]), reverse=True)
    principal = areas[0] / max(1, int(fg.sum())) if areas else 0.0
    confianca = float(np.abs(m - 0.5).mean() * 2)
    cobertura = float(fg.mean())
    boa = 0.06 <= cobertura <= 0.75 and confianca >= 0.6 and principal >= 0.8
    return {"cobertura": round(cobertura, 3), "confianca": round(confianca, 3), "principal": round(principal, 3),
            "boa": bool(boa)}


# ── foto em movimento com paralaxe (Depth Anything V2 Small) ─────────────────────────────
def profundidade(img) -> Optional["np.ndarray"]:
    """Profundidade relativa (0 = longe, 1 = perto), suavizada para não rasgar as bordas. None sem o modelo."""
    s = sessao("profundidade")
    if s is None:
        return None
    h, w = img.shape[:2]
    esc = 518 / max(h, w)
    ph, pw = max(14, round(h * esc / 14) * 14), max(14, round(w * esc / 14) * 14)
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (pw, ph), interpolation=cv2.INTER_AREA).astype(np.float32)
    x = (x / 255.0 - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
    with PESADO:
        d = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0]
    d = d.reshape(d.shape[-2], d.shape[-1])
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    d = np.clip((d - lo) / max(1e-6, hi - lo), 0, 1).astype(np.float32)
    d = cv2.dilate(d, np.ones((5, 5), np.uint8))        # o objeto da frente leva junto uma borda: menos "rasgo"
    d = cv2.GaussianBlur(d, (0, 0), 3)
    return cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)


TRAJETOS = (  # deslocamento da câmera (fração da largura) e zoom ao longo do trecho, alternados entre as cenas
    lambda t: (-0.5 + t, 0.0, 1.04 + 0.04 * t),
    lambda t: (0.0, 0.5 - t, 1.08 - 0.04 * t),
    lambda t: (0.5 - t, -0.2 + 0.4 * t, 1.06),
)


_MAPAS: dict = {}                    # (arquivo, data, tamanho, largura, altura) → (imagem, profundidade)
_MAPAS_MAX = 4                       # cada par tem ~16 MB em 1080×1920: guarda só os últimos
_mapas_lock = threading.Lock()


def _chave_do_arquivo(foto, largura: int, altura: int):
    """Identifica a foto pelo conteúdo do disco (caminho, data e tamanho): se o arquivo mudar, a chave muda."""
    if isinstance(foto, np.ndarray):
        return None
    try:
        st = Path(foto).stat()
    except (OSError, TypeError):
        return None
    return str(Path(foto).resolve()), st.st_mtime_ns, st.st_size, largura, altura


def quadros_paralaxe(foto, largura: int, altura: int, n: int, k: int, amplitude: float = 0.022):
    """Gera os quadros de uma "câmera" que se move diante da foto: o que está perto desloca mais que o fundo.
    Devolve None sem o modelo de profundidade (quem chama usa o zoom de sempre). A profundidade e o recorte de uma
    mesma foto valem para todas as cenas que a usam: ficam guardados (em memória, só neste processo)."""
    if not disponivel():
        return None
    chave = _chave_do_arquivo(foto, largura, altura)
    with _mapas_lock:
        guardado = _MAPAS.pop(chave, None) if chave else None
        if guardado:
            _MAPAS[chave] = guardado          # vai para o fim: o mais recente sai por último
    if guardado:
        img, d = guardado
    else:
        mapas = _mapas_da_foto(foto, largura, altura)
        if mapas is None:
            return None
        img, d = mapas
        if chave:
            with _mapas_lock:
                _MAPAS[chave] = (img, d)
                while len(_MAPAS) > _MAPAS_MAX:
                    _MAPAS.pop(next(iter(_MAPAS)))
    return _camera(img, d, largura, altura, n, k, amplitude)


def _mapas_da_foto(foto, largura: int, altura: int):
    img = ler(foto) if not isinstance(foto, np.ndarray) else foto
    if img is None:
        return None
    h0, w0 = img.shape[:2]
    s = max(largura / w0, altura / h0)
    img = cv2.resize(img, (round(w0 * s), round(h0 * s)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    y0, x0 = (img.shape[0] - altura) // 2, (img.shape[1] - largura) // 2
    img = np.ascontiguousarray(img[y0:y0 + altura, x0:x0 + largura])
    d = profundidade(img)
    if d is None:
        return None
    m = mascara(img)
    if m is not None and (m > 0.5).mean() > 0.02:
        # o produto anda como uma peça rígida (profundidade única): bordas retas continuam retas; o que estica é
        # só o entorno (mão, fundo), longe das bordas do produto
        nucleo = cv2.erode((m > 0.5).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
        borda = max(9, round(0.045 * largura)) | 1     # a peça rígida inclui uma margem (contatos, bordas finas)
        alfa = np.minimum(1.0, 1.3 * cv2.GaussianBlur(cv2.dilate((m > 0.5).astype(np.float32),
                                                                 np.ones((borda, borda), np.uint8)), (0, 0), borda / 4))
        d = alfa * float(np.median(d[nucleo] if nucleo.any() else d[m > 0.5])) + (1 - alfa) * d
    return img, d.astype(np.float32)


def _camera(img, d, largura: int, altura: int, n: int, k: int, amplitude: float):
    foco = float(np.percentile(d, 50))                  # o plano do meio fica parado; frente e fundo se opõem
    yy, xx = np.mgrid[0:altura, 0:largura].astype(np.float32)
    cx, cy = largura / 2, altura / 2
    trajeto = TRAJETOS[k % len(TRAJETOS)]

    def quadro(i: int):
        t = i / max(1, n - 1)
        t = t * t * (3 - 2 * t)                          # começa e termina suave
        ox, oy, z = trajeto(t)
        desloc = (d - foco) * amplitude * largura
        mx = cx + (xx - cx) / z - ox * desloc
        my = cy + (yy - cy) / z - oy * desloc
        return cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return quadro


# ── tempos das palavras na narração (Faster-Whisper small, num processo à parte) ─────────
WHISPER = os.environ.get("VISAO_WHISPER") or "small"    # "base" errou palavras demais nos testes (docs/visao)


def _norm(p: str) -> str:
    import unicodedata
    p = unicodedata.normalize("NFKD", p.lower())
    return re.sub(r"[^0-9a-z]", "", "".join(c for c in p if not unicodedata.combining(c)))


def alinhar_palavras(roteiro: list[str], ditas: list[tuple[str, float]]) -> tuple[list[float], float]:
    """Casa as palavras reconhecidas com as do roteiro (o texto da legenda é sempre o do roteiro) e devolve o início
    de cada palavra do roteiro. As não reconhecidas são interpoladas entre as vizinhas."""
    a = [_norm(p) for p in roteiro]
    b = [_norm(p) for p, _ in ditas]
    inicio: list = [None] * len(a)
    for bloco in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(bloco.size):
            inicio[bloco.a + k] = ditas[bloco.b + k][1]
    conhecidos = [(i, t) for i, t in enumerate(inicio) if t is not None]
    for i in range(len(inicio)):
        if inicio[i] is None:
            antes = [(j, t) for j, t in conhecidos if j < i]
            depois = [(j, t) for j, t in conhecidos if j > i]
            if antes and depois:
                (j0, t0), (j1, t1) = antes[-1], depois[0]
                inicio[i] = t0 + (t1 - t0) * (i - j0) / (j1 - j0)
            else:
                inicio[i] = (antes[-1][1] + 0.3) if antes else (depois[0][1] - 0.3 if depois else 0.0)
    for i in range(1, len(inicio)):                     # sempre em ordem
        inicio[i] = max(inicio[i], inicio[i - 1])
    return [round(float(t), 3) for t in inicio], len(conhecidos) / max(1, len(a))


def tempos_das_palavras(audio, texto: str, ffmpeg: str = "ffmpeg", minimo: float = 0.85,
                        idioma: str = "pt") -> Optional[dict]:
    """Início de cada palavra do texto na narração. None sem o Faster-Whisper; {"ok": False} quando o reconhecimento
    não bate com o texto (a legenda então usa o método de sempre)."""
    if os.environ.get("VISAO_LEGENDAS") == "0" or getattr(sys, "frozen", False) \
            or not importa_sem_travar("faster_whisper"):
        return None
    if os.environ.get("VISAO_BAIXAR", "1") == "0" and not whisper_presente():
        return None              # sem download no meio de uma produção (antes o Whisper baixava 464 MB assim mesmo)
    palavras = texto.split()
    with PESADO:
        try:
            r = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--fala", str(audio), ffmpeg,
                                WHISPER, str(MODELOS / "whisper"), idioma if idioma in ("pt", "en", "es") else "pt"],
                               input=texto.encode("utf-8"), capture_output=True,
                               timeout=900)
        except (OSError, subprocess.TimeoutExpired):
            return None
    if r.returncode:
        log.warning("visao: reconhecimento de fala falhou (%s)", r.returncode)
        return None
    import json
    try:
        ditas = [(p, float(t)) for p, t in json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1])]
    except (ValueError, IndexError):
        return None
    inicios, fracao = alinhar_palavras(palavras, ditas)
    return {"ok": fracao >= minimo, "inicios": inicios, "reconhecidas": round(fracao, 2), "modelo": f"whisper-{WHISPER}"}


def whisper_presente() -> bool:
    """O modelo de fala já está na pasta de modelos (faster-whisper guarda como models--Systran--faster-whisper-X)."""
    pasta = MODELOS / "whisper"
    return any(pasta.glob(f"models--*faster-whisper-{WHISPER}*/snapshots/*/model.bin"))


def _trabalhador_fala(audio: str, ffmpeg: str, modelo: str, pasta: str, idioma: str = "pt") -> None:
    import json
    from faster_whisper import WhisperModel
    pcm = subprocess.run([ffmpeg, "-v", "error", "-i", audio, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout      # decodifica aqui: dispensa o PyAV
    som = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    m = WhisperModel(modelo, device="cpu", compute_type="int8", download_root=pasta,
                     cpu_threads=max(1, min(4, (os.cpu_count() or 2) // 2)))
    roteiro = " ".join(sys.stdin.buffer.read().decode("utf-8").split())   # roteiro como contexto, numa linha só
    # (com quebras de linha o decodificador ficou ~4x mais lento nos testes)
    segs, _ = m.transcribe(som, language=idioma, word_timestamps=True, beam_size=5, vad_filter=False,
                           initial_prompt=roteiro or None)
    print(json.dumps([[w.word.strip(), round(w.start, 3)] for s in segs for w in (s.words or [])], ensure_ascii=False))


if __name__ == "__main__" and len(sys.argv) in (6, 7) and sys.argv[1] == "--fala":
    sys.stdout.reconfigure(encoding="utf-8")
    _trabalhador_fala(*sys.argv[2:])
