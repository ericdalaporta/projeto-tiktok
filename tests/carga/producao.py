"""Medição de produção simultânea com provedores FALSOS e dados temporários (nada sai do computador, nada é pago).

Sobe o app de verdade (tests/e2e/servidor_falso.py) numa pasta temporária, liga a produção simulada, cria N clientes
simulados com plano, envia a foto e pede N anúncios AO MESMO TEMPO. Mede, por anúncio, o tempo na fila, o tempo em
produção e o resultado; e, no processo do servidor (com os ffmpeg filhos), CPU, memória, disco e latência da API.
Opcionalmente, ocupa a CPU com processos "queimadores" (para imitar a suíte de testes rodando junto).

Uso (psutil fica no ambiente de medição, não é dependência do app):
    <python com psutil> tests/carga/producao.py <python do app> --n 10 [--porta 8820] [--queimar 6]
        [--env MAX_PRODUCOES_SIMULTANEAS=3] [--saida pasta] [--narracao 0|1]
Imprime um JSON com o resumo e grava <saida>/carga.json."""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import multiprocessing
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def queimar(fim: float) -> None:
    x = 0
    while time.time() < fim:
        x = (x * 31 + 7) % 1_000_003


class Cliente:
    def __init__(self, base: str):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def api(self, caminho: str, metodo: str = "GET", corpo=None, dados: bytes | None = None,
            tipo: str = "application/json") -> tuple[int, dict, float]:
        corpo_b = dados if dados is not None else (json.dumps(corpo).encode() if corpo is not None else None)
        req = urllib.request.Request(self.base + caminho, method=metodo, data=corpo_b, headers={"Content-Type": tipo})
        t = time.perf_counter()
        try:
            with self.op.open(req, timeout=120) as r:
                return r.status, json.loads(r.read() or b"{}"), time.perf_counter() - t
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}"), time.perf_counter() - t
            except ValueError:
                return e.code, {}, time.perf_counter() - t

    def enviar(self, arquivo: Path) -> str:
        borda = uuid.uuid4().hex
        dados = (f"--{borda}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{arquivo.name}\"\r\n"
                 "Content-Type: image/png\r\n\r\n").encode() + arquivo.read_bytes() + f"\r\n--{borda}--\r\n".encode()
        st, r, _ = self.api("/api/c/envio", "POST", dados=dados, tipo=f"multipart/form-data; boundary={borda}")
        assert st == 200, (st, r)
        return r["url"]


def tamanho(pasta: Path) -> int:
    total = 0
    for raiz, _, arquivos in os.walk(pasta):
        for a in arquivos:
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                pass
    return total


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("python")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--porta", type=int, default=8820)
    ap.add_argument("--queimar", type=int, default=0, help="processos que ocupam a CPU durante a medição")
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--saida", default="")
    ap.add_argument("--narracao", type=int, default=1)
    ap.add_argument("--limite", type=float, default=900, help="segundos até desistir de esperar")
    a = ap.parse_args()
    import psutil                                     # noqa: PLC0415 — só no ambiente de medição

    data = Path(tempfile.mkdtemp(prefix="tss-carga-"))
    saida = Path(a.saida or data / "resultado")
    saida.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "DATA_DIR": str(data), "PYTHONIOENCODING": "utf-8"}
    env.pop("TSS_WEB", None)
    for kv in a.env:
        k, _, val = kv.partition("=")
        env[k] = val
    base = f"http://127.0.0.1:{a.porta}"
    log = open(data / "servidor.log", "ab")
    proc = subprocess.Popen([a.python, str(RAIZ / "tests" / "e2e" / "servidor_falso.py"), str(a.porta)], cwd=RAIZ,
                            env=env, stdout=log, stderr=subprocess.STDOUT)
    queimadores: list = []
    amostras: list[dict] = []
    parar_monitor = threading.Event()
    try:
        dono = Cliente(base)
        for _ in range(120):
            try:
                urllib.request.urlopen(base + "/saude", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError("o servidor não subiu")
        assert dono.api("/api/lab/config", "POST", {"producao_simulada": True})[0] == 200
        assert dono.api("/api/lab/vozes/julia/previa-teste", "POST")[0] == 200
        assert dono.api("/api/lab/vozes/julia", "POST", {"visivel": True})[0] == 200
        foto = data / "fixtures" / "produto.png"
        clientes = []
        for i in range(a.n):
            c = Cliente(base)
            assert c.api("/api/c/conta")[0] == 200
            st, r, _ = c.api("/api/c/assinatura", "POST", {"plano": "essencial", "chave": f"carga-{uuid.uuid4().hex}"})
            assert st == 200, (st, r)
            c.foto = c.enviar(foto)
            clientes.append(c)
        disco_antes = tamanho(data)
        temp_antes = sum(tamanho(Path(tempfile.gettempdir(), d)) for d in os.listdir(tempfile.gettempdir())
                         if d.startswith("criador-"))
        servidor = psutil.Process(proc.pid)

        def monitor() -> None:
            servidor.cpu_percent(None)
            filhos_cpu: dict = {}
            while not parar_monitor.is_set():
                try:
                    filhos = servidor.children(recursive=True)
                    cpu = servidor.cpu_percent(None)
                    rss = servidor.memory_info().rss
                    for f in filhos:
                        try:
                            if f.pid not in filhos_cpu:
                                filhos_cpu[f.pid] = f
                                f.cpu_percent(None)
                            f = filhos_cpu[f.pid]
                            cpu += f.cpu_percent(None)
                            rss += f.memory_info().rss
                        except psutil.Error:
                            pass
                    amostras.append({"t": time.time(), "cpu": cpu, "rss_mb": rss / 2 ** 20, "filhos": len(filhos),
                                     "cpu_maquina": psutil.cpu_percent(None)})
                except psutil.Error:
                    break
                parar_monitor.wait(0.5)
        threading.Thread(target=monitor, daemon=True).start()
        if a.queimar:
            fim = time.time() + a.limite
            queimadores = [multiprocessing.Process(target=queimar, args=(fim,), daemon=True) for _ in range(a.queimar)]
            for q in queimadores:
                q.start()
        resultados: list[dict] = [{} for _ in clientes]
        corpo = {"formato": "pov_review", "narracao": bool(a.narracao), "legendas": bool(a.narracao), "voz": "julia",
                 "idioma": "pt-BR", "estilo_legenda": "padrao", "confirmado": True}

        def pedir(i: int, c: Cliente) -> None:
            t0 = time.time()
            st, r, lat = c.api("/api/c/anuncios", "POST", {**corpo, "foto": c.foto, "chave": f"carga-{uuid.uuid4().hex}"})
            resultados[i] = {"i": i, "pedido_status": st, "latencia_pedido_s": round(lat, 3), "t0": t0,
                             "vid": r.get("id"), "erro_pedido": "" if st == 200 else r.get("error") or r.get("detail")}
        inicio = time.time()
        fios = [threading.Thread(target=pedir, args=(i, c)) for i, c in enumerate(clientes)]
        for f in fios:
            f.start()
        for f in fios:
            f.join()
        latencias_get: list[float] = []
        pendentes = {i for i, r in enumerate(resultados) if r.get("vid")}
        while pendentes and time.time() - inicio < a.limite:
            for i in list(pendentes):
                st, r, lat = clientes[i].api(f"/api/c/anuncios/{resultados[i]['vid']}")
                latencias_get.append(lat)
                etapa = next((e["id"] for e in r.get("etapas") or [] if e["estado"] == "atual"), "")
                agora = time.time()
                res = resultados[i]
                if r.get("fila") and "fila_ate" not in res:
                    res.setdefault("viu_fila", True)
                if not r.get("fila") and r.get("estado") == "produzindo" and "fila_ate" not in res:
                    res["fila_ate"] = agora
                if etapa:
                    res.setdefault("etapas", {}).setdefault(etapa, round(agora - res["t0"], 1))
                if r.get("estado") in ("pronto", "falhou"):
                    res.update(estado=r["estado"], total_s=round(agora - res["t0"], 1), erro=r.get("erro") or "")
                    pendentes.discard(i)
            time.sleep(1.0)
        parar_monitor.set()
        for i in pendentes:
            resultados[i].update(estado="sem_resposta_no_limite", total_s=round(time.time() - resultados[i]["t0"], 1))
        for r in resultados:                         # o motivo interno da falha (só no laboratório)
            if r.get("vid"):
                try:
                    v = json.loads((data / "videos" / f"{r['vid']}.json").read_text("utf-8"))
                    r["erro_interno"] = (v.get("job") or {}).get("erro_interno", "")
                    r["fila_s"] = (v.get("job") or {}).get("fila_s")
                    r["gerado_s"] = (v.get("render") or {}).get("gerado_s")
                    arq = (v.get("render") or {}).get("url") or ""
                    if arq:
                        p = data / "files" / arq.rsplit("/", 1)[-1]
                        r["mp4_bytes"] = p.stat().st_size if p.is_file() else None
                except (OSError, ValueError):
                    pass
            if "fila_ate" in r:
                r["fila_obs_s"] = round(r.pop("fila_ate") - r["t0"], 1)
        prontos = [r for r in resultados if r.get("estado") == "pronto"]
        tempos = [r["total_s"] for r in prontos]
        cpu = [x["cpu"] for x in amostras] or [0]
        rss = [x["rss_mb"] for x in amostras] or [0]
        resumo = {
            "n": a.n, "queimadores": a.queimar, "env": a.env, "narracao": bool(a.narracao), "cpus": os.cpu_count(),
            "prontos": len(prontos), "falhos": sum(r.get("estado") == "falhou" for r in resultados),
            "recusados_na_entrada": sum(r.get("pedido_status") not in (200, None) for r in resultados),
            "sem_resposta": sum(r.get("estado") == "sem_resposta_no_limite" for r in resultados),
            "tempo_total_s": round(time.time() - inicio, 1),
            "por_anuncio_s": {"min": min(tempos, default=None), "mediana": statistics.median(tempos) if tempos else None,
                              "max": max(tempos, default=None)},
            "cpu_servidor_pct": {"media": round(statistics.mean(cpu), 1), "pico": round(max(cpu), 1)},
            "memoria_servidor_mb": {"media": round(statistics.mean(rss), 1), "pico": round(max(rss), 1)},
            "processos_filhos_pico": max((x["filhos"] for x in amostras), default=0),
            "latencia_get_s": {"mediana": round(statistics.median(latencias_get), 3) if latencias_get else None,
                               "p95": round(sorted(latencias_get)[int(len(latencias_get) * 0.95) - 1], 3)
                               if len(latencias_get) > 20 else None, "max": round(max(latencias_get, default=0), 3)},
            "latencia_pedido_s": {"max": max((r.get("latencia_pedido_s") or 0) for r in resultados)},
            "disco_mb": {"antes": round(disco_antes / 2 ** 20, 1), "depois": round(tamanho(data) / 2 ** 20, 1)},
            "temp_criador_mb_antes": round(temp_antes / 2 ** 20, 1),
            "mp4_kb": [round((r.get("mp4_bytes") or 0) / 1024) for r in prontos],
            "anuncios": [{k: x for k, x in r.items() if k not in ("t0",)} for r in resultados],
        }
        (saida / "carga.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1), "utf-8")
        print(json.dumps({k: x for k, x in resumo.items() if k != "anuncios"}, ensure_ascii=False, indent=1))
        for r in resumo["anuncios"]:
            print(r)
        return 0 if len(prontos) == a.n else 1
    finally:
        parar_monitor.set()
        for q in queimadores:
            q.terminate()
        proc.kill()
        proc.wait(timeout=20)
        log.close()
        shutil.rmtree(data, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
