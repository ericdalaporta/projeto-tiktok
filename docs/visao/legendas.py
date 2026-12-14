"""Experimento: tempos das palavras na legenda. Método atual (proporção de letras dentro das pausas) x Faster-Whisper.

    python docs/visao/legendas.py [--modelo base]

1) Verdade conhecida: a voz pt-BR do Windows (SAPI) informa o instante exato de cada palavra que sintetiza (gravada
   em 16 kHz: em 22 kHz o relógio dos eventos do SAPI sai escalado por 22050/16000). Usamos os
   roteiros reais e outros de categorias diferentes, e medimos o erro do início de cada palavra.
2) Narrações reais do Gemini (sem verdade conhecida): diferença entre os métodos e quantas palavras cada um põe
   dentro de um silêncio detectado (um erro certo).
Só roda no Windows (SAPI). Tudo local; o modelo Whisper é baixado uma vez do Hugging Face (MIT).
"""
from __future__ import annotations

import asyncio
import difflib
import json
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
import criador  # noqa: E402

SAIDA = RAIZ / "data" / "visao-bancada"
ROTEIROS = {
    "ram_aprovado": ["PC lento? Veja esse kit de memória RAM DDR4 Asgard",
                     "Dois módulos com dissipador prateado e contatos dourados",
                     "Confira esse kit no carrinho da TikTok Shop"],
    "ram_15s": ["Olha os contatos dourados desse kit de dois módulos. Eles encaixam direto nos slots da placa-mãe.",
                "Dois módulos idênticos com dissipador prateado. A mão segura cada um para mostrar o tamanho real.",
                "Tocando no carrinho você garante esse kit. Confere agora no link da bio."],
    "serum": ["Sua pele seca no fim do dia? Esse sérum de 30 ml resolve.",
              "Duas gotas de manhã e a textura some em segundos, sem deixar brilho.",
              "Toque no carrinho e garanta o seu com frete grátis."],
    "tenis": ["Corre todo dia e o joelho reclama? Olha esse tênis.",
              "Amortecimento em gel, solado de borracha e só 240 gramas no 42.",
              "Garanta o seu agora mesmo no carrinho laranja."],
    "caneca": ["Café frio às dez da manhã nunca mais.",
               "A caneca térmica mantém a bebida quente por seis horas, com tampa que não vaza.",
               "Escolha a sua cor favorita no carrinho."],
}
REAIS = {"4a1ec921dde74026bcd1074f41040495.wav": "ram_15s", "e1fd4d3ea7c241c1960f4d6282d967ad.wav": "ram_aprovado"}

CS = r'''
using System; using System.Text; using System.Speech.Synthesis;
public static class Falar {
  public static string Gravar(string texto, string wav) {
    var s = new SpeechSynthesizer(); var sb = new StringBuilder();
    foreach (var v in s.GetInstalledVoices()) if (v.VoiceInfo.Culture.Name == "pt-BR") { s.SelectVoice(v.VoiceInfo.Name); break; }
    s.SpeakProgress += (o, e) => sb.AppendLine(e.AudioPosition.TotalMilliseconds + "\t" + e.Text);
    s.SetOutputToWaveFile(wav, new System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,
      System.Speech.AudioFormat.AudioBitsPerSample.Sixteen, System.Speech.AudioFormat.AudioChannel.Mono));
    s.Speak(texto); s.SetOutputToNull(); return sb.ToString(); } }
'''


def sapi(texto: str, wav: Path) -> list[tuple[str, float]]:
    ps = (f"Add-Type -ReferencedAssemblies System.Speech -TypeDefinition @'\n{CS}\n'@\n"
          f"[Console]::OutputEncoding=[Text.Encoding]::UTF8\n"
          f"[Falar]::Gravar([IO.File]::ReadAllText('{wav.with_suffix('.txt')}'), '{wav}')")
    wav.with_suffix(".txt").write_text(texto, "utf-8")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=120, check=True)
    palavras = []
    for linha in out.stdout.decode("utf-8", "ignore").splitlines():
        if "\t" in linha:
            ms, txt = linha.split("\t", 1)
            palavras.append((txt.strip(), float(ms.replace(",", ".")) / 1000))
    return palavras


def norm(p: str) -> str:
    p = unicodedata.normalize("NFKD", p.lower())
    return re.sub(r"[^0-9a-z]", "", "".join(c for c in p if not unicodedata.combining(c)))


def metodo_atual(cenas: list[str], wav: Path) -> list[float]:
    """Exatamente o que o app faz hoje: pausas do ffmpeg, divisão por cena e blocos proporcionais às letras."""
    dur = asyncio.run(criador.sonda(wav))["dur"]
    pausas = asyncio.run(criador.silencios(wav))
    v = {"roteiro": {"cenas": [{"narracao": c} for c in cenas]}}
    limites = criador.dividir(v, dur, pausas)
    grupos = []
    for c, lim in zip(cenas, limites):
        grupos += criador.blocos(c, lim["ini"] + 0.03, lim["fala_fim"])
    grupos = criador.sem_sobrepor(grupos)
    return [a for g in grupos for a, _ in g["tempos"]], pausas, dur


def metodo_whisper(modelo, cenas: list[str], wav: Path) -> tuple[list[float], list]:
    palavras_roteiro = " ".join(cenas).split()
    pcm = subprocess.run([criador._exe("ffmpeg"), "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "s16le",
                          "-"], capture_output=True, check=True).stdout     # o PyAV 19 não aceita o open() do faster-whisper
    import numpy as np
    audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    segs, _ = modelo.transcribe(audio, language="pt", word_timestamps=True, beam_size=5,
                                initial_prompt=" ".join(cenas), vad_filter=False)
    ditas = [w for s in segs for w in (s.words or [])]
    a = [norm(p) for p in palavras_roteiro]
    b = [norm(w.word) for w in ditas]
    inicio: list = [None] * len(a)
    for bloco in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(bloco.size):
            inicio[bloco.a + k] = ditas[bloco.b + k].start
    conhecidos = [(i, t) for i, t in enumerate(inicio) if t is not None]
    for i in range(len(inicio)):                       # palavras não reconhecidas: interpola entre as vizinhas
        if inicio[i] is None:
            antes = [(j, t) for j, t in conhecidos if j < i]
            depois = [(j, t) for j, t in conhecidos if j > i]
            if antes and depois:
                (j0, t0), (j1, t1) = antes[-1], depois[0]
                inicio[i] = t0 + (t1 - t0) * (i - j0) / (j1 - j0)
            else:
                inicio[i] = (antes[-1][1] + 0.3) if antes else (depois[0][1] - 0.3 if depois else 0.0)
    return inicio, len(conhecidos) / max(1, len(a))


def estat(erros: list[float]) -> dict:
    e = sorted(abs(x) for x in erros)
    n = len(e)
    return {"medio_ms": round(1000 * sum(e) / n), "mediana_ms": round(1000 * e[n // 2]),
            "p90_ms": round(1000 * e[int(0.9 * (n - 1))]), "ate_150ms": f"{sum(x <= 0.15 for x in e)}/{n}"}


def main():
    from faster_whisper import WhisperModel
    nome = sys.argv[sys.argv.index("--modelo") + 1] if "--modelo" in sys.argv else "base"
    t0 = time.perf_counter()
    modelo = WhisperModel(nome, device="cpu", compute_type="int8")
    carga = time.perf_counter() - t0
    res = {"modelo": nome, "carga_s": round(carga, 1), "sapi": {}, "gemini": {}}
    todos_atual, todos_whisper = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for chave, cenas in ROTEIROS.items():
            wav = Path(tmp, f"{chave}.wav")
            verdade = sapi("\n".join(cenas), wav)
            palavras = " ".join(cenas).split()
            # SAPI informa as palavras na mesma ordem; casamos pelo texto normalizado
            ver = [t for p, t in verdade if norm(p)]
            if len(ver) != len(palavras):
                print("aviso: contagem diferente em", chave, len(ver), len(palavras))
                continue
            atual, _, dur = metodo_atual(cenas, wav)
            t1 = time.perf_counter()
            wh, reconhecidas = metodo_whisper(modelo, cenas, wav)
            tw = time.perf_counter() - t1
            ea = [x - y for x, y in zip(atual, ver)]
            ew = [x - y for x, y in zip(wh, ver)]
            todos_atual += ea
            todos_whisper += ew
            res["sapi"][chave] = {"dur": round(dur, 2), "atual": estat(ea), "whisper": estat(ew),
                                  "reconhecidas": round(reconhecidas, 2), "whisper_s": round(tw, 2)}
            print(chave, res["sapi"][chave], flush=True)
    res["sapi_total"] = {"atual": estat(todos_atual), "whisper": estat(todos_whisper)}
    for arq, chave in REAIS.items():
        wav = RAIZ / "data" / "files" / arq
        if not wav.exists():
            continue
        cenas = ROTEIROS[chave]
        atual, pausas, dur = metodo_atual(cenas, wav)
        t1 = time.perf_counter()
        wh, reconhecidas = metodo_whisper(modelo, cenas, wav)
        tw = time.perf_counter() - t1
        no_silencio = lambda ts: sum(any(a + 0.05 < t < b - 0.05 for a, b in pausas) for t in ts)  # noqa: E731
        res["gemini"][chave] = {"dur": round(dur, 2), "diferenca": estat([x - y for x, y in zip(atual, wh)]),
                                "palavras_no_silencio": {"atual": no_silencio(atual), "whisper": no_silencio(wh)},
                                "reconhecidas": round(reconhecidas, 2), "whisper_s": round(tw, 2),
                                "tempos": [{"palavra": p, "atual": round(a, 2), "whisper": round(w, 2)}
                                           for p, a, w in zip(" ".join(cenas).split(), atual, wh)]}
        print(chave, {k: v for k, v in res["gemini"][chave].items() if k != "tempos"}, flush=True)
    SAIDA.mkdir(parents=True, exist_ok=True)
    (SAIDA / f"legendas_{nome}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(res["sapi_total"]), "carga", res["carga_s"])


if __name__ == "__main__":
    main()
