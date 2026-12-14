"""Verificação independente da montagem. Use apenas mídia local própria e confiável."""
import argparse
import asyncio
import os
from pathlib import Path
import shutil
import sys
import tempfile


async def verificar(args, pasta):
    os.environ.update(DATA_DIR=pasta, TSS_WEB="0", OH_HOSTED="0")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import criador as c
    import library

    for nome in ("ffprobe", "ffmpeg"):
        if not shutil.which(c._exe(nome)):
            raise SystemExit(f"Falta {nome}. Adicione a pasta dos binários ao PATH.")
    falas = [s.strip() for s in args.roteiro.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    if not 2 <= len(falas) <= 7 or len(args.clipe) > len(falas):
        raise SystemExit("Use de 2 a 7 falas, uma por linha. No máximo um clipe por fala, em ordem.")
    library.FILES.mkdir(exist_ok=True)
    def guardar(path, tipos):
        mime = library.content_type_of(path)
        if mime not in tipos:
            raise SystemExit(f"Tipo de arquivo inválido para esta entrada ({mime}).")
        return library.save_file(path.read_bytes(), mime)

    v = c.novo(guardar(args.foto, {"image/png", "image/jpeg", "image/webp"}))
    await c.recortar(v)
    audio = guardar(args.voz, {"audio/wav", "audio/mpeg", "audio/mp4", "audio/x-wav"})
    path = library.file_path(audio)
    info = await c.sonda(path)
    dur = info["dur"]
    if not info["audio"] or not 3 <= dur <= 60:
        raise SystemExit("Use uma narração de 3 a 60 s.")
    cenas = [{"tipo": "foto", "narracao": fala, "texto_tela": ""} for fala in falas]
    for cena, clipe in zip(cenas, args.clipe):
        url = guardar(clipe, {"video/mp4", "video/quicktime", "video/webm"})
        dados = await c.sonda(library.file_path(url))
        if not dados["w"] or not dados["dur"]:
            raise SystemExit("Clipe sem imagem ou sem duração.")
        cena["clipe"] = dict(url=url, dur=dados["dur"], arquivo=True, audio=False)
    v["roteiro"] = dict(cenas=cenas, gancho=args.gancho)
    pausas = await c.silencios(path)
    limites = c.dividir(v, dur, pausas)
    if any(l["fim"] - l["ini"] < 0.6 or l["fala_fim"] - l["ini"] < 0.43 for l in limites):
        raise SystemExit("Intervalos inválidos. Confira volume, pausas e transcrição.")
    v["narracao"] = dict(url=audio, dur=dur, limites=limites)
    await c.montar(v)
    r = v["render"]
    if (r["w"], r["h"]) != (1080, 1920):
        raise SystemExit("Resolução inesperada.")
    dados = await c.sonda(library.file_path(r["url"]))
    if not dados["audio"] or not r["srt"].strip():
        raise SystemExit("Faltou áudio ou legenda.")
    args.saida.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(library.file_path(r["url"]), args.saida / "piloto.mp4")
    (args.saida / "piloto.srt").write_text(r["srt"], encoding="utf-8")
    print(f"Áudio {dur:.3f} s | MP4 {r['dur']} s | 1080×1920 | {len(cenas)} cenas | {len(args.clipe)} clipes")
    print(args.saida.resolve())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for campo in ("foto", "voz", "roteiro", "saida"):
        p.add_argument(campo, type=Path)
    p.add_argument("--gancho", default="")
    p.add_argument("--clipe", type=Path, action="append", default=[])
    args = p.parse_args()
    if args.saida.exists():
        p.error("Escolha uma pasta de saída nova.")
    with tempfile.TemporaryDirectory(prefix="tss-piloto-") as pasta:
        asyncio.run(verificar(args, pasta))
