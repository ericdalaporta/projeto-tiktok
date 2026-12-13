# PyInstaller: TikTok Shop Studio para Windows (pasta única, sem console). Rode da raiz do repositório:
#   python -m PyInstaller --noconfirm --clean packaging/tiktok-shop-studio.spec
# Se existir packaging/ffmpeg/ (ffmpeg.exe e ffprobe.exe), ele vai junto e o app não depende de nada instalado.
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).parent
datas = [(str(root / "web"), "web"), (str(root / "studios"), "studios"), (str(root / "oh.py"), ".")]
datas += [(str(p), "providers") for p in (root / "providers").glob("*.json")]
ffmpeg = root / "packaging" / "ffmpeg"
if ffmpeg.is_dir():
    datas.append((str(ffmpeg), "ffmpeg"))
hidden = (collect_submodules("providers") + collect_submodules("uvicorn") + collect_submodules("websockets")
          + collect_submodules("localgen") + ["multipart", "pypdf", "criador", "ias", "webview"])
if sys.platform == "win32":
    hidden += ["clr", "webview.platforms.edgechromium", "webview.platforms.winforms"]

a = Analysis([str(root / "desktop.py")], pathex=[str(root), str(root / "studios")], datas=datas,
             hiddenimports=hidden, excludes=["tkinter"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="TikTok Shop Studio", console=False,
          icon=str(root / "packaging" / "tiktok-shop-studio.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="TikTok Shop Studio")
