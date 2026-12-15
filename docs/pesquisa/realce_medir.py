"""Mede variantes de ampliação 720p→1080×1920 só com FFmpeg (sem instalar nada). Referência: um vídeo 1080×1920
(o anúncio aprovado, lido sem alterar, e um padrão sintético). Reduz para 720×1280, amplia de volta e compara."""
import json, re, subprocess, sys, time, pathlib, hashlib
import cv2, numpy as np
REF, SINT, OUT = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
VARIANTES = {
    "bicubica": "scale=1080:1920:flags=bicubic",
    "lanczos": "scale=1080:1920:flags=lanczos",
    "lanczos+unsharp": "scale=1080:1920:flags=lanczos,unsharp=5:5:0.6:3:3:0.0",
    "hqdn3d+lanczos+unsharp": "hqdn3d=1.5:1.5:3:3,scale=1080:1920:flags=lanczos,unsharp=5:5:0.6:3:3:0.0",
}
def run(args):
    t = time.perf_counter(); r = subprocess.run(args, capture_output=True, text=True); return time.perf_counter() - t, r
def nitidez(path, n=12):
    cap = cv2.VideoCapture(str(path)); tot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); vals, dif, ant = [], [], None
    for i in np.linspace(0, tot - 1, n).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i)); ok, f = cap.read()
        if not ok: continue
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); vals.append(cv2.Laplacian(g, cv2.CV_64F).var())
    cap.release()
    # cintilação: diferença média entre quadros consecutivos (60 primeiros)
    cap = cv2.VideoCapture(str(path))
    for _ in range(60):
        ok, f = cap.read()
        if not ok: break
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if ant is not None: dif.append(float(np.abs(g - ant).mean()))
        ant = g
    cap.release()
    return round(float(np.mean(vals)), 1), round(float(np.mean(dif)), 3)
def comparar(a, ref):
    _, r = run(["ffmpeg", "-hide_banner", "-i", str(a), "-i", str(ref), "-lavfi", "[0:v][1:v]ssim;[0:v][1:v]psnr", "-f", "null", "-"])
    ssim = re.search(r"SSIM .*All:([\d.]+)", r.stderr); psnr = re.search(r"PSNR .*average:([\d.inf]+)", r.stderr)
    return float(ssim.group(1)) if ssim else None, psnr.group(1) if psnr else None
res = {}
for nome, ref in (("anuncio_aprovado", REF), ("padrao_sintetico", SINT)):
    h = hashlib.sha256(pathlib.Path(ref).read_bytes()).hexdigest()
    base = OUT / f"{nome}_720.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", ref, "-vf", "scale=720:1280:flags=area", "-c:v", "libx264", "-crf", "16", "-an", str(base)])
    linhas = {"referencia_1080": {"nitidez_laplaciano": nitidez(ref)[0], "dif_temporal": nitidez(ref)[1]}}
    for v, vf in VARIANTES.items():
        saida = OUT / f"{nome}_{v.replace('+', '_')}.mp4"
        t, r = run(["ffmpeg", "-y", "-v", "error", "-i", str(base), "-vf", vf, "-c:v", "libx264", "-crf", "16", "-an", str(saida)])
        ssim, psnr = comparar(saida, ref); ni, dt = nitidez(saida)
        linhas[v] = {"tempo_s": round(t, 2), "ssim": ssim, "psnr_db": psnr, "nitidez_laplaciano": ni, "dif_temporal": dt}
    res[nome] = {"sha256_referencia": h, "variantes": linhas,
                 "intacto": hashlib.sha256(pathlib.Path(ref).read_bytes()).hexdigest() == h}
print(json.dumps(res, indent=1, ensure_ascii=False))
