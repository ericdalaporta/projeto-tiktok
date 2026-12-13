"""TikTok Shop Studio como aplicativo de computador: a mesma interface numa janela própria, sem terminal e sem navegador.

- Os dados ficam numa pasta própria do usuário (%APPDATA%\\TikTok Shop Studio no Windows), separada da instalação do
  Open Higgsfield, que continua intacta.
- O servidor interno usa uma porta livre escolhida sozinha; a pessoa nunca vê endereço nem porta.
- O ffmpeg que vem junto do aplicativo é usado primeiro.
- Fechar a janela encerra o servidor e todos os processos filhos (no Windows, por um Job Object do sistema).
- `TSS_TESTE=1` sobe o app sem janela, confere as rotas e uma montagem com legendas, e sai (usado na compilação).

Rode com `python desktop.py`, ou gere o instalador com packaging/build_windows.ps1 (ou pelo GitHub Actions)."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path

NAME = "TikTok Shop Studio"
INSTANCIA = 47831                       # porta usada só como trava: um aplicativo aberto por vez


def user_folder() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / NAME


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def aviso(texto: str) -> None:
    """Uma caixa de mensagem do sistema (o app não tem terminal para mostrar erros)."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texto, NAME, 0x40)
    else:
        print(texto, file=sys.stderr)


def _sem_janelas_de_console() -> None:
    """No Windows, nenhum processo filho (ffmpeg, motores locais) abre uma janela preta de console."""
    if sys.platform != "win32":
        return
    original = subprocess.Popen.__init__

    def init(self, *args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | 0x08000000      # CREATE_NO_WINDOW
        original(self, *args, **kwargs)
    subprocess.Popen.__init__ = init


_job = None


def _filhos_morrem_junto() -> None:
    """Coloca o app num Job Object com KILL_ON_JOB_CLOSE: quando ele termina, o Windows encerra todos os filhos."""
    global _job
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class EXT(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]
    k32 = ctypes.windll.kernel32
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    job = k32.CreateJobObjectW(None, None)
    info = EXT()
    info.Basic.LimitFlags = 0x2000                                        # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if job and k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
        if k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(k32.GetCurrentProcess())):
            _job = job                    # o handle fica aberto até o fim do processo


def _ffmpeg_junto() -> None:
    """O ffmpeg empacotado com o app vem antes do que estiver instalado no sistema."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for pasta in (base / "ffmpeg", Path(sys.executable).resolve().parent / "ffmpeg"):
        if (pasta / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")).is_file():
            os.environ["PATH"] = str(pasta) + os.pathsep + os.environ.get("PATH", "")
            return
    if sys.platform == "darwin":        # um app aberto pelo Finder tem PATH curto: o ffmpeg costuma estar no Homebrew
        os.environ["PATH"] += os.pathsep + os.pathsep.join(["/opt/homebrew/bin", "/usr/local/bin"])


class Ponte:
    """O que a página pode pedir à janela: salvar um arquivo onde a pessoa escolher."""

    def __init__(self, base: str) -> None:
        self.base = base
        self.janela = None

    def salvar(self, url: str, nome: str) -> dict:
        import webview
        try:
            destino = self.janela.create_file_dialog(webview.SAVE_DIALOG, save_filename=nome or "video.mp4")
        except Exception as exc:          # noqa: BLE001 — a janela pode recusar o diálogo
            return {"ok": False, "erro": f"Não foi possível abrir a janela de salvar: {exc}"}
        if not destino:
            return {"ok": False}
        destino = destino[0] if isinstance(destino, (list, tuple)) else destino
        try:
            with urllib.request.urlopen(self.base + url, timeout=120) as resposta, open(destino, "wb") as saida:
                shutil.copyfileobj(resposta, saida)
        except OSError as exc:
            return {"ok": False, "erro": f"Não foi possível salvar: {exc}"}
        return {"ok": True, "caminho": destino}


def _servidor(porta: int):
    import uvicorn
    import app as application
    server = uvicorn.Server(uvicorn.Config(application.app, host="127.0.0.1", port=porta, log_config=None,
                                           log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(300):
        if server.started:
            return server, thread
        if not thread.is_alive():
            break
        time.sleep(0.1)
    raise RuntimeError("O servidor interno não iniciou.")


def _teste(base: str) -> int:
    """Autoteste do pacote: rotas principais, ffmpeg empacotado e uma montagem com legendas e a fonte do app."""
    import asyncio
    import json
    import criador
    for rota in ("/criar", "/app/app.js", "/api/v/estado"):
        with urllib.request.urlopen(base + rota, timeout=60) as r:
            assert r.status == 200, rota
            if rota == "/api/v/estado":
                estado = json.load(r)
                assert estado["ffmpeg"], "ffmpeg não encontrado no pacote"
    pasta = Path(os.environ["DATA_DIR"]) / "teste-montagem"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "l.ass").write_text(criador.legendas_ass(criador.blocos("Teste de legenda", 0.1, 1.5), [], "Poppins ExtraBold"),
                                 "utf-8")
    shutil.copytree(criador.FONTES, pasta / "fontes", dirs_exist_ok=True)

    async def montar() -> None:
        await criador.ff("-f", "lavfi", "-i", "color=c=0x334455:s=1080x1920:d=2", "-vf",
                         "subtitles=l.ass:fontsdir=fontes", "-c:v", "libx264", "-pix_fmt", "yuv420p", "t.mp4", cwd=str(pasta))
        info = await criador.sonda(pasta / "t.mp4")
        assert info["w"] == 1080 and info["h"] == 1920, info
    asyncio.run(montar())
    if sys.platform == "win32":                 # a janela usa o WebView2 por meio do pythonnet
        import webview  # noqa: F401
        import clr  # noqa: F401
    print("TSS_TESTE_OK", criador._exe("ffmpeg"), flush=True)
    return 0


_trava = None


def _ja_aberto() -> bool:
    """Um aplicativo aberto por vez: um mutex nomeado no Windows, uma porta reservada nos outros sistemas."""
    global _trava
    if sys.platform == "win32":
        import ctypes
        _trava = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\TikTokShopStudio")
        return ctypes.windll.kernel32.GetLastError() == 183          # ERROR_ALREADY_EXISTS
    _trava = socket.socket()
    try:
        _trava.bind(("127.0.0.1", INSTANCIA))
    except OSError:
        return True
    return False


def main() -> None:
    if sys.argv[1:3] == ["-m", "localgen.worker"]:        # o motor local reabre este executável como worker
        import runpy
        sys.argv = [sys.argv[0]] + sys.argv[3:]
        runpy.run_module("localgen.worker", run_name="__main__")
        return
    home = user_folder()
    home.mkdir(parents=True, exist_ok=True)
    teste = os.environ.get("TSS_TESTE") == "1"
    if not teste and _ja_aberto():
        aviso("O TikTok Shop Studio já está aberto.")
        return
    log = open(home / "app.log", "a", encoding="utf-8", buffering=1)
    if getattr(sys, "frozen", False):           # sem console: tudo vai para o app.log
        sys.stdout = sys.stderr = log
    _sem_janelas_de_console()
    _filhos_morrem_junto()
    _ffmpeg_junto()
    os.environ.setdefault("DATA_DIR", str(home / "dados"))
    os.environ.setdefault("MODELS_DIR", str(home / "modelos"))
    os.environ.setdefault("ENGINE_HOME", str(home))
    porta = free_port()
    os.environ["HOST"], os.environ["PORT"] = "127.0.0.1", str(porta)
    base = f"http://127.0.0.1:{porta}"
    try:
        server, thread = _servidor(porta)
    except Exception:                       # noqa: BLE001
        log.write(traceback.format_exc())
        aviso("Não foi possível iniciar o aplicativo. Detalhes em:\n" + str(home / "app.log"))
        return
    if teste:
        try:
            code = _teste(base)
        except Exception:                   # noqa: BLE001
            traceback.print_exc()
            code = 1
        server.should_exit = True
        thread.join(10)
        os._exit(code)

    try:
        import webview
    except ImportError:                     # sem toolkit de janela (Linux sem pywebview): usa o navegador
        webview = None
    if webview is not None and not os.environ.get("TSS_NAVEGADOR"):
        ponte = Ponte(base)
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        ponte.janela = webview.create_window(NAME, base + "/criar", width=1320, height=900, min_size=(900, 640),
                                             js_api=ponte, text_select=True)
        webview.start(private_mode=False, storage_path=str(home / "webview"))
    else:
        webbrowser.open(base + "/criar")
        print(f"{NAME} está aberto em {base}. Pressione Ctrl+C para fechar.")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
    server.should_exit = True               # janela fechada: encerra o servidor e, com ele, os processos filhos
    thread.join(8)
    log.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
