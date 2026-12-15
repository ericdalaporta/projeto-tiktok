"""Economia da Missão 7: o custo completo de um vídeo por arquitetura de cenas e por modo, e o simulador de planos
com tudo o que sai do caixa (taxa do Pix ou do cartão, impostos, reembolsos, comissão de afiliado, hospedagem,
armazenamento, suporte) de 10 a 10.000 clientes.

Nada aqui chama provedor nem lê o razão: é projeção sobre a tabela de preços (`registro`) e premissas explícitas.
Tudo em Decimal. O simulador antigo (`simulador.py`, usado pelo laboratório) continua igual; este módulo responde às
perguntas novas da proposta comercial e alimenta o relatório da Missão 7.

Contas (por cliente e por mês):
  receita bruta            = preço do plano
  taxa de pagamento        = Pix: tarifa fixa; cartão: % + fixa                     (Asaas, ver PAGAMENTOS)
  impostos                 = alíquota × receita bruta                               (6%: ilustrativo, não é parecer)
  reembolsos               = taxa de reembolso × (receita bruta + taxa de pagamento perdida)
  comissão de afiliado     = % × receita bruta × parte dos clientes que vieram por afiliado
  custo de produção        = vídeos usados × custo médio de um vídeo entregue × (1 + reserva)
  custo de entrega         = vídeos usados × (armazenamento + processamento) + suporte + hospedagem ÷ clientes
  margem de contribuição   = receita − tudo acima          (NÃO é lucro: sem salários, marketing pago, IR/CSLL)
  resultado operacional    = contribuição × clientes − custos fixos da empresa (contador, domínio, ferramentas)
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import moda
import planos
import registro

D = Decimal

# ── premissas (hipóteses até o piloto; cada uma tem dono e origem) ──────────────────────────
COTACAO = D("5.40")                 # R$/US$ usado na proposta de 2026-12-15
CAMBIO_EXTRA = D("0.06")            # IOF 3,5% do cartão internacional + spread (hipótese)
VOZ = "elevenlabs/tts/eleven-v4-turbo"
QUADRO_POV = planos.QUADRO_POV_PADRAO
TEXTO_USD = D("0.003")              # roteiro e análise (o padrão usa modelo de texto gratuito; folga)
REFACAO = D("0.30")                 # cenas refeitas por defeito (premissa; o piloto mede)
FALHA_QUADRO = D("0.15")            # quadros de referência refeitos
RESERVA = D("0.10")                 # folga sobre o custo de IA (câmbio, aumento de preço)
ARMAZENAMENTO_BRL = D("0.02")       # por vídeo entregue, 30 dias (≈ 5 MB; ver docs/MISSAO_7_RELATORIO.md §infra)
PROCESSAMENTO_BRL = D("0.01")       # CPU da montagem por vídeo (medido na Missão 7: ≈ 30–90 s de CPU)
SUPORTE_BRL = D("1.50")             # por cliente/mês (hipótese)
IMPOSTOS = D("0.06")                # ilustrativo (a mission pede 6%); depende do regime tributário real
REEMBOLSO = D("0.02")               # 2% da receita devolvida (hipótese)
MARGEM_ALVO = D("0.30")             # para o "custo máximo sustentável por vídeo"
PAGAMENTOS = {                      # Asaas, https://www.asaas.com/precos-e-taxas (2026-12-15)
    "pix": {"pct": D("0"), "fixa": D("1.59"), "fonte": "Asaas: R$ 1,59 por Pix recebido (R$ 0,79 nos 3 primeiros meses)"},
    "pix_promocional": {"pct": D("0"), "fixa": D("0.79"), "fonte": "Asaas: preço dos 3 primeiros meses"},
    "cartao": {"pct": D("0.0299"), "fixa": D("0.49"),
               "fonte": "Asaas anuncia 'a partir de 1,99% + R$ 0,49' nos 3 primeiros meses; 2,99% depois é HIPÓTESE"},
}
# hospedagem total por faixa de clientes (R$/mês): hipótese de ordem de grandeza (ver relatório, §infraestrutura)
HOSPEDAGEM = {10: D("0"), 100: D("150"), 1000: D("900"), 10000: D("7500")}
FIXOS_EMPRESA = {10: D("150"), 100: D("400"), 1000: D("1500"), 10000: D("6000")}   # contador, domínio, e-mail, ferramentas
FAIXAS = (10, 100, 1000, 10000)


def _q(x: Decimal, casas: str = "0.01") -> str:
    return str(x.quantize(D(casas), rounding=ROUND_HALF_UP))


def usd_brl(usd: Decimal) -> Decimal:
    return usd * COTACAO * (1 + CAMBIO_EXTRA)


# ── arquitetura de cenas ──────────────────────────────────────────────────────────────────
def arquitetura(modelo: str, duracao_s: int, cenas: int) -> dict:
    """Quanto se paga para gerar `duracao_s` em `cenas` clipes deste modelo (cena nominal, sem a folga da narração).
    Inviável quando o modelo não gera a cena inteira (a cena viraria foto, o que é proibido)."""
    por = duracao_s / cenas
    c = registro.custo_clipe(modelo, por)
    if c["entregue_s"] * 1.15 + 0.05 < por:
        return {"modelo": modelo, "cenas": cenas, "viavel": False,
                "motivo": f"gera no máximo {c['entregue_s']:g} s por pedido"}
    return {"modelo": modelo, "cenas": cenas, "viavel": True, "por_cena_s": round(por, 2),
            "cobrado_s": round(c["cobrado_s"] * cenas, 2), "desperdicio_s": round(c["cobrado_s"] * cenas - duracao_s, 2),
            "video_usd": c["usd"] * cenas, "uma_cena_usd": c["usd"]}


def comparar_arquiteturas(duracao_s: int, modelos: list[str], opcoes=(1, 2, 3)) -> list[dict]:
    """1 tomada × 2 × 3 cenas para cada modelo: segundos cobrados, desperdício e custo. A refação de UMA cena custa
    menos com mais cenas (refaz-se um pedaço), então o custo esperado com refação também é mostrado."""
    out = []
    for m in modelos:
        for n in opcoes:
            a = arquitetura(m, duracao_s, n)
            if a["viavel"]:
                esperado = a["video_usd"] + a["uma_cena_usd"] * REFACAO * n   # cada cena tem a mesma chance de refação
                a = {**a, "video_usd": _q(a["video_usd"], "0.0001"), "uma_cena_usd": _q(a["uma_cena_usd"], "0.0001"),
                     "com_refacao_usd": _q(esperado, "0.0001"), "com_refacao_brl": _q(usd_brl(esperado))}
            a["nome"] = registro.VIDEO[m]["nome"]
            a["resolucao"] = registro.VIDEO[m]["resolucao"]
            out.append(a)
    return out


def melhor_arquitetura(modelo: str, duracao_s: int, opcoes=(1, 2, 3)) -> dict | None:
    viaveis = [arquitetura(modelo, duracao_s, n) for n in opcoes]
    viaveis = [a for a in viaveis if a["viavel"]]
    if not viaveis:
        return None
    return min(viaveis, key=lambda a: (a["video_usd"] + a["uma_cena_usd"] * REFACAO * a["cenas"], -a["cenas"]))


# ── custo de um vídeo entregue, por modo ─────────────────────────────────────────────────
def custo_video(duracao_s: int, modelo: str, modo: str = "narrado", cenas: int = 0) -> dict:
    """Custo esperado (US$) de UM vídeo entregue: vídeo com refação + voz + quadro(s) + texto.
    modo: "narrado" (voz + legendas), "mudo" (sem voz), "pov_quadro" (narrado com quadro POV por cena) ou "moda"."""
    if modo == "moda":
        r = moda.custo(duracao_s, modelo, refacao=float(REFACAO), falha_quadro=float(FALHA_QUADRO))
        if not r["viavel"]:
            return {"viavel": False, "motivo": r["motivo"]}
        total = r["total_usd"]
        return {"viavel": True, "modo": modo, "cenas": 1, "video_usd": r["video_usd"], "voz_usd": D(0),
                "quadro_usd": r["quadro_usd"], "texto_usd": D(0), "total_usd": total, "total_brl": usd_brl(total)}
    a = (arquitetura(modelo, duracao_s, cenas) if cenas else melhor_arquitetura(modelo, duracao_s))
    if not a or not a["viavel"]:
        return {"viavel": False, "motivo": (a or {}).get("motivo") or "nenhuma arquitetura cobre a duração"}
    video = a["video_usd"] + a["uma_cena_usd"] * REFACAO * a["cenas"]
    voz = registro.custo_voz(VOZ, int(duracao_s * 16 * 1.15) + 20) if modo in ("narrado", "pov_quadro") else D(0)
    quadro = registro.custo_quadro(QUADRO_POV, 3) * a["cenas"] * (1 + FALHA_QUADRO) if modo == "pov_quadro" else D(0)
    total = video + voz + quadro + TEXTO_USD
    return {"viavel": True, "modo": modo, "cenas": a["cenas"], "video_usd": video, "voz_usd": voz,
            "quadro_usd": quadro, "texto_usd": TEXTO_USD, "total_usd": total, "total_brl": usd_brl(total)}


MIX_PADRAO = {"narrado": D("0.50"), "mudo": D("0.15"), "pov_quadro": D("0.20"), "moda": D("0.15")}


def custo_medio(duracao_s: int, modelo: str, mix: dict | None = None, modelo_moda: str = "") -> dict:
    """Custo médio por vídeo para uma mistura de modos (as partes somam 1). A Moda usa o seu próprio modelo (uma
    tomada contínua): se ele não gerar a duração, a parte da Moda fica de fora e isso é dito."""
    mix = {k: D(str(v)) for k, v in (mix or MIX_PADRAO).items()}
    if abs(sum(mix.values()) - 1) > D("0.001"):
        raise ValueError("as partes do mix precisam somar 1")
    partes, total, avisos = {}, D(0), []
    for modo, parte in mix.items():
        if parte == 0:
            continue
        c = custo_video(duracao_s, modelo_moda or modelo if modo == "moda" else modelo, modo)
        if not c["viavel"]:
            avisos.append(f"{modo}: {c['motivo']}")
            continue
        partes[modo] = {"parte": _q(parte), "usd": _q(c["total_usd"], "0.0001"), "brl": _q(c["total_brl"])}
        total += parte * c["total_usd"]
    coberto = sum(D(p["parte"]) for p in partes.values())
    if coberto < 1:
        total = total / coberto if coberto else D(0)      # reparte entre os modos possíveis
    return {"usd": total, "brl": usd_brl(total), "partes": partes, "avisos": avisos}


# ── simulador de planos ─────────────────────────────────────────────────────────────────
def simular_plano(preco_brl, videos_mes: int, duracao_s: int, modelo: str, *, uso=D(1), mix=None, modelo_moda="",
                  pagamento="pix", afiliado_pct=D(0), parte_afiliados=D(0), clientes=FAIXAS) -> dict:
    """Um plano: custo por vídeo, contribuição por cliente e o resultado operacional em cada faixa de clientes."""
    preco = D(str(preco_brl))
    uso = D(str(uso))
    pg = PAGAMENTOS[pagamento]
    cm = custo_medio(duracao_s, modelo, mix, modelo_moda)
    por_video = cm["brl"] * (1 + RESERVA) + ARMAZENAMENTO_BRL + PROCESSAMENTO_BRL
    usados = (D(videos_mes) * uso).to_integral_value(rounding=ROUND_HALF_UP)
    taxa = preco * pg["pct"] + pg["fixa"]
    impostos = preco * IMPOSTOS
    reembolso = REEMBOLSO * (preco + taxa)
    comissao = D(str(afiliado_pct)) * preco * D(str(parte_afiliados))
    receita_liq = preco - taxa - impostos - reembolso - comissao
    producao = usados * por_video
    faixas = []
    for n in clientes:
        hosp = HOSPEDAGEM[max(k for k in HOSPEDAGEM if k <= max(n, 10))]
        contrib_cliente = receita_liq - producao - SUPORTE_BRL - hosp / n
        contrib = contrib_cliente * n
        fixos = FIXOS_EMPRESA[max(k for k in FIXOS_EMPRESA if k <= max(n, 10))]
        faixas.append({"clientes": n, "videos_mes": int(usados * n), "receita_bruta_brl": _q(preco * n),
                       "custo_ia_brl": _q(usados * cm["brl"] * n), "hospedagem_brl": _q(hosp),
                       "contribuicao_brl": _q(contrib), "fixos_empresa_brl": _q(fixos),
                       "resultado_operacional_brl": _q(contrib - fixos),
                       "margem_contribuicao_pct": _q(contrib / (preco * n) * 100) if preco else "0"})
    sobra = receita_liq - SUPORTE_BRL - HOSPEDAGEM[100] / 100 - MARGEM_ALVO * preco
    custo_max = (sobra / usados - ARMAZENAMENTO_BRL - PROCESSAMENTO_BRL) / (1 + RESERVA) if usados and sobra > 0 else D(0)
    return {"preco_brl": _q(preco), "videos_mes": videos_mes, "duracao_s": duracao_s,
            "modelo": registro.VIDEO[modelo]["nome"], "resolucao": registro.VIDEO[modelo]["resolucao"],
            "uso": _q(uso), "pagamento": pagamento,
            "custo_video_ia_brl": _q(cm["brl"]), "custo_video_ia_usd": _q(cm["usd"], "0.0001"),
            "custo_video_total_brl": _q(por_video), "partes": cm["partes"], "avisos": cm["avisos"],
            "por_cliente": {"taxa_pagamento_brl": _q(taxa), "impostos_brl": _q(impostos),
                            "reembolsos_brl": _q(reembolso), "comissao_afiliado_brl": _q(comissao),
                            "receita_liquida_brl": _q(receita_liq), "producao_brl": _q(producao),
                            "suporte_brl": _q(SUPORTE_BRL),
                            "contribuicao_100_clientes_brl": _q(receita_liq - producao - SUPORTE_BRL
                                                                  - HOSPEDAGEM[100] / 100)},
            "custo_max_sustentavel_por_video_brl": _q(max(custo_max, D(0))),
            "faixas": faixas}


LONGCAT = "fal-ai/longcat-video/distilled/image-to-video/720p"
MISCHIEF = "tbc/mischief-1/image-to-video"
LTX_1080 = "fal-ai/ltx-2.3/image-to-video/fast"
WAN_1080_RUNWARE = "runware/alibaba:wan@2.6-flash@1080p"
PRUNA_1080 = "runware/prunaai:p-video@1080p"


def propostas() -> list[dict]:
    """Os planos da proposta, o plano novo de R$ 79,99 (franquias 20 a 60, 10 s e 15 s) e as alternativas do
    Premium, com franquia cheia (o pior caso honesto) e uso de 60%."""
    linhas = []

    def add(rotulo, preco, videos, dur, modelo, **kw):
        for uso in (D(1), D("0.6")):
            r = simular_plano(preco, videos, dur, modelo, uso=uso, **kw)
            linhas.append({"rotulo": rotulo, **r})

    add("Essencial", "59.90", 30, 10, LONGCAT)
    add("Pro", "99.90", 40, 15, LONGCAT)
    for v in (20, 30, 40, 50, 60):
        add(f"R$ 79,99 · {v} vídeos · 10 s", "79.99", v, 10, LONGCAT)
        add(f"R$ 79,99 · {v} vídeos · 15 s", "79.99", v, 15, LONGCAT)
    add("Premium 1080p (LTX, 1 tomada)", "199.90", 60, 20, LTX_1080, modelo_moda=LTX_1080)
    add("Premium 1080p (Wan 2.6 Flash, Runware)", "199.90", 60, 20, WAN_1080_RUNWARE, modelo_moda=LTX_1080)
    add("Premium 1080p · 30 vídeos (LTX)", "199.90", 30, 20, LTX_1080, modelo_moda=LTX_1080)
    add("Premium 1080p · 12 vídeos (LTX)", "199.90", 12, 20, LTX_1080, modelo_moda=LTX_1080)
    add("Premium 1080p · 15 s · 20 vídeos (Wan 2.6 Flash, Runware)", "199.90", 20, 15, WAN_1080_RUNWARE,
        modelo_moda=LTX_1080)
    add("Premium 720p HD · 60 vídeos · 20 s", "199.90", 60, 20, LONGCAT)
    return linhas


def moda_economia() -> list[dict]:
    """Moda em 10 s/720p, 15 s/720p e 20 s/1080p: cada componente, com e sem provador virtual (pipeline C)."""
    out = []
    for dur, modelo in ((10, LONGCAT), (15, LONGCAT), (20, LTX_1080), (20, LONGCAT)):
        for pipeline, tryon in (("B (quadro de referência)", "0"), ("C (prova virtual FASHN + quadro)", "0.075")):
            r = moda.custo(dur, modelo, refacao=float(REFACAO), falha_quadro=float(FALHA_QUADRO), tryon_usd=tryon)
            linha = {"duracao_s": dur, "modelo": registro.VIDEO[modelo]["nome"],
                     "resolucao": registro.VIDEO[modelo]["resolucao"], "pipeline": pipeline, "viavel": r["viavel"]}
            if r["viavel"]:
                linha.update({k: str(v) for k, v in r.items() if k.endswith("_usd")},
                             cobrado_s=r["cobrado_s"], total_brl=_q(usd_brl(r["total_usd"])),
                             com_entrega_brl=_q(usd_brl(r["total_usd"]) + ARMAZENAMENTO_BRL + PROCESSAMENTO_BRL))
            else:
                linha["motivo"] = r["motivo"]
            out.append(linha)
    return out

