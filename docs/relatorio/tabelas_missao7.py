"""Imprime, em Markdown, as tabelas financeiras do relatório da Missão 7 a partir de economia.py e piloto.py.
Os números do relatório saem daqui; nada é digitado à mão.   python docs/relatorio/tabelas_missao7.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import economia  # noqa: E402
import piloto  # noqa: E402


def brl(v) -> str:
    s = f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−R$ " + s[1:]) if s.startswith("-") else "R$ " + s


def planos() -> None:
    print("| Proposta | Preço | Vídeos | Duração | Resol. | Uso | Custo total/vídeo | Contribuição/cliente | Máx. sustentável/vídeo | Resultado 10 | 100 | 1.000 | 10.000 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for p in economia.propostas():
        f = {x["clientes"]: x["resultado_operacional_brl"] for x in p["faixas"]}
        print(f"| {p['rotulo']} | {brl(p['preco_brl'])} | {p['videos_mes']} | {p['duracao_s']} s | {p['resolucao']} | "
              f"{float(p['uso']):.0%} | {brl(p['custo_video_total_brl'])} | {brl(p['por_cliente']['contribuicao_100_clientes_brl'])} | "
              f"{brl(p['custo_max_sustentavel_por_video_brl'])} | {brl(f[10])} | {brl(f[100])} | {brl(f[1000])} | {brl(f[10000])} |")


def moda() -> None:
    print("\n| Duração | Resolução | Pipeline | Quadro | Prova virtual | Vídeo | Total US$ | Total R$ | Com entrega |")
    print("|---|---|---|---|---|---|---|---|---|")
    for m in economia.moda_economia():
        print(f"| {m['duracao_s']} s | {m['resolucao']} | {m['pipeline']} | US$ {m['quadro_usd']} | US$ {m['tryon_usd']} | "
              f"US$ {m['video_usd']} | US$ {m['total_usd']} | {brl(m['total_brl'])} | {brl(m['com_entrega_brl'])} |")


def orcamentos() -> None:
    print("\n| Orçamento | Anúncios (Moda) | Repetições | 1080p | Esperado | Teto | Depósito | Incerteza |")
    print("|---|---|---|---|---|---|---|---|")
    for o in piloto.orcamentos():
        print(f"| {o['nome']} | {o['anuncios']} ({o.get('anuncios_moda', 0)}) | {o.get('repeticoes', 0)} | "
              f"{'sim' if o.get('tem_1080p') else 'não'} | {brl(o['esperado_brl'])} (US$ {o['esperado_usd']}) | "
              f"{brl(o['teto_brl'])} (US$ {o['teto_usd']}) | US$ {o['deposito_usd']} ≈ {brl(o['deposito_brl'])} | {o.get('incerteza', '')} |")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    planos()
    moda()
    orcamentos()
