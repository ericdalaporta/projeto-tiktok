"""Gera o PDF de um relatório Markdown de docs/ (padrão: RELATORIO_GERAL.md), com imagens e diagramas embutidos.
    <venv>/python docs/relatorio/gerar_pdf.py [MISSAO_7_RELATORIO.md]

Precisa de um ambiente separado com `markdown` e `playwright` (não são dependências do app):
    <venv>/python docs/relatorio/gerar_pdf.py
Usa o Edge do sistema (channel="msedge"); nada sai do computador."""
import base64
import mimetypes
import re
import sys
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1]
MD = DOCS / (sys.argv[1] if len(sys.argv) > 1 else "RELATORIO_GERAL.md")
PDF = MD.with_suffix(".pdf")
TITULO = MD.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()

CSS = """
@page { size: A4; margin: 16mm 14mm 18mm; }
body { font-family: "Segoe UI", Inter, Arial, sans-serif; color: #15171B; font-size: 10.5pt; line-height: 1.45; }
h1 { font-size: 21pt; margin: 0 0 6pt; letter-spacing: -0.01em; }
h2 { font-size: 14.5pt; margin: 18pt 0 6pt; padding-top: 6pt; border-top: 1px solid #E2E5EA; break-after: avoid; }
h3 { font-size: 12pt; margin: 12pt 0 4pt; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
hr { border: 0; border-top: 1px solid #E2E5EA; margin: 10pt 0; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #EEF0F3; padding: 0 3px; border-radius: 3px; }
pre { background: #EEF0F3; padding: 8pt; border-radius: 6px; white-space: pre-wrap; font-size: 8.8pt; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 8.8pt; break-inside: auto; }
tr { break-inside: avoid; }
th, td { border: 1px solid #E2E5EA; padding: 3.5pt 5pt; vertical-align: top; text-align: left; }
th { background: #F5F6F8; font-weight: 600; }
img { max-width: 100%; border: 1px solid #E2E5EA; border-radius: 6px; }
td img { max-height: 340px; }
p > img { display: block; margin: 6pt auto; max-height: 520px; }
strong { font-weight: 650; }
"""


def embutir(html: str) -> str:
    def troca(m):
        src = m.group(1)
        if src.startswith(("http:", "https:", "data:")):
            return m.group(0)
        arq = (DOCS / src).resolve()
        tipo = mimetypes.guess_type(arq.name)[0] or "application/octet-stream"
        return f'src="data:{tipo};base64,{base64.b64encode(arq.read_bytes()).decode()}"'
    return re.sub(r'src="([^"]+)"', troca, html)


def main() -> int:
    corpo = markdown.markdown(MD.read_text(encoding="utf-8"), extensions=["tables", "fenced_code", "sane_lists"])
    html = f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>{TITULO}</title><style>{CSS}</style><body>{embutir(corpo)}</body></html>'
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge")
        pg = nav.new_page()
        pg.set_content(html, wait_until="load")
        pg.pdf(path=str(PDF), format="A4", print_background=True, display_header_footer=True,
               header_template="<span></span>",
               footer_template='<div style="font-size:8px;color:#676D78;width:100%;text-align:center">'
                               f'{TITULO} · <span class="pageNumber"></span>/<span class="totalPages"></span></div>',
               margin={"top": "16mm", "bottom": "18mm", "left": "14mm", "right": "14mm"})
        nav.close()
    print(PDF, PDF.stat().st_size // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
