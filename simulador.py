"""Simulador comercial das assinaturas: quanto custa um anúncio que dá certo e se o plano se sustenta.

Tudo em Decimal (nada de float em dinheiro). As premissas são explícitas e editáveis no laboratório. Até o piloto
real, a taxa de refação, o uso médio da franquia e os custos fixos são hipóteses e o custo vem da tabela de preços.
Depois do piloto, `video_medido_usd` e `voz_medida_usd` (custo real de UMA tentativa completa do anúncio, lido no
razão) substituem a tabela, e `taxa_refacao` recebe a refação observada; o resultado diz de onde veio cada custo.

Contas:
  custo de um anúncio que deu certo (US$) = (vídeo + voz + texto) × (1 + taxa de refação)
      a refação inclui clipes ruins descartados e tentativas que falharam: um clipe barato e inutilizável também custa;
  em reais = US$ × cotação × (1 + spread/IOF do câmbio);
  receita líquida por cliente = preço × (1 − taxa de pagamento − impostos) − tarifa fixa do pagamento;
  custo do cliente no mês = anúncios usados × (custo do anúncio × (1 + reserva) + armazenamento) + suporte
      + parte da hospedagem (hospedagem do mês ÷ clientes);
  margem de contribuição = receita líquida − custo do cliente (NÃO é lucro líquido: não inclui salários, marketing,
      impostos sobre o lucro nem inadimplência).
"""
from __future__ import annotations

from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal, InvalidOperation

import planos
import registro

D = Decimal

PADRAO = {
    "preco_mensal_brl": "79.99", "videos_mes": 30, "duracao_s": 10, "generativo_s": 10,
    "modelo_video": "fal-ai/longcat-video/distilled/image-to-video/720p", "modelo_voz": "elevenlabs/tts/eleven-v4-turbo",
    "quadro_usd": "0", "processamento_brl": "0.01",
    "caracteres": 300, "texto_usd": "0.003", "taxa_refacao": "0.30", "uso_medio": "0.50",
    "cotacao": "5.40", "spread_cambio": "0.06", "taxa_pagamento": "0.0499", "tarifa_fixa_brl": "0.40",
    "impostos": "0.06", "hospedagem_mes_brl": "150", "armazenamento_video_brl": "0.02", "suporte_cliente_brl": "1.50",
    "reserva": "0.10", "margem_alvo": "0.30", "clientes": 100, "aumento_preco_provedor": "0",
    "video_medido_usd": "", "voz_medida_usd": "",          # vazio: tabela de preços; preenchido: medido no piloto
}
CENARIOS = (100, 1000, 10000)
# hospedagem estimada por faixa de clientes (R$/mês): servidor de montagem (ffmpeg, legendas) e banco. Hipótese.
HOSPEDAGEM_POR_FAIXA = {100: "150", 1000: "900", 10000: "7500"}
CPU_S_POR_ANUNCIO = 90          # montagem + legendas + profundidade, medido no PC de desenvolvimento (ordem de grandeza)


def _d(x, nome: str) -> Decimal:
    try:
        v = D(str(x))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{nome}: valor inválido") from None
    if not v.is_finite() or v < 0:
        raise ValueError(f"{nome}: precisa ser um número não negativo")
    return v


def _brl(x: Decimal) -> str:
    return str(x.quantize(D("0.01"), rounding=ROUND_HALF_UP))


def custo_anuncio_usd(e: dict) -> dict:
    """Custo de UM anúncio que deu certo, com o mínimo gerado coberto por cenas inteiras de IA."""
    n = planos.CENAS_POR_DURACAO.get(int(e["duracao_s"]), 3)
    por_cena = D(int(e["duracao_s"])) / n
    alvo = _d(e["generativo_s"], "generativo_s")
    cena = float(por_cena + D("0.4"))                       # cenas reais variam: folga para a maior
    cobre = D(str(registro.cobertura(e["modelo_video"], cena)))
    if cobre * n < alvo:
        raise ValueError(f"{registro.VIDEO[e['modelo_video']]['nome']} não cobre {alvo} s gerados em {n} cenas")
    cenas_ia = min(n, int((alvo * D("1.1") / cobre).to_integral_value(rounding="ROUND_CEILING")))
    clipe = registro.custo_clipe(e["modelo_video"], cena)
    fator = 1 + _d(e.get("aumento_preco_provedor", 0), "aumento_preco_provedor")
    medido_video = str(e.get("video_medido_usd") or "").strip()
    medida_voz = str(e.get("voz_medida_usd") or "").strip()
    video = (_d(medido_video, "video_medido_usd") if medido_video else clipe["usd"] * cenas_ia) * fator
    voz = (_d(medida_voz, "voz_medida_usd") if medida_voz else registro.custo_voz(e["modelo_voz"], int(e["caracteres"]))) * fator
    texto = _d(e["texto_usd"], "texto_usd")
    quadro = _d(e.get("quadro_usd", 0), "quadro_usd") * fator     # quadros POV preparados (pipeline B), por anúncio
    tentativa = video + voz + texto + quadro
    refacao = _d(e["taxa_refacao"], "taxa_refacao")
    sucesso = (video + quadro) * (1 + refacao) + voz + texto  # refação refaz cenas; a voz e o roteiro são reaproveitados
    return {"cenas_ia": cenas_ia, "cobrado_por_cena_s": clipe["cobrado_s"],
            "gerado_s": float(min(cobre * cenas_ia, D(int(e["duracao_s"])))),
            "video_usd": video, "voz_usd": voz, "texto_usd": texto, "quadro_usd": quadro, "tentativa_usd": tentativa,
            "sucesso_usd": sucesso,
            "fonte_video": "medido no piloto" if medido_video else "tabela de preços",
            "fonte_voz": "medido no piloto" if medida_voz else "tabela de preços"}


def simular(entrada: dict) -> dict:
    e = {**PADRAO, **{k: v for k, v in (entrada or {}).items() if k in PADRAO}}
    if e["modelo_video"] not in registro.VIDEO or e["modelo_voz"] not in registro.VOZ:
        raise ValueError("modelo desconhecido")
    if int(e["generativo_s"]) < planos.MIN_GENERATIVO_S:
        raise ValueError(f"todo plano precisa de pelo menos {planos.MIN_GENERATIVO_S} s de vídeo gerado")
    preco = _d(e["preco_mensal_brl"], "preco_mensal_brl")
    videos = int(e["videos_mes"])
    cot = _d(e["cotacao"], "cotacao") * (1 + _d(e["spread_cambio"], "spread_cambio"))
    taxas = _d(e["taxa_pagamento"], "taxa_pagamento") + _d(e["impostos"], "impostos")
    reserva = _d(e["reserva"], "reserva")
    arm = _d(e["armazenamento_video_brl"], "armazenamento_video_brl")
    suporte = _d(e["suporte_cliente_brl"], "suporte_cliente_brl")
    margem_alvo = _d(e["margem_alvo"], "margem_alvo")
    clientes = max(1, int(e["clientes"]))
    hosp_cliente = _d(e["hospedagem_mes_brl"], "hospedagem_mes_brl") / clientes
    ca = custo_anuncio_usd(e)
    anuncio_brl = ca["sucesso_usd"] * cot
    proc = _d(e.get("processamento_brl", 0), "processamento_brl")    # CPU da montagem (e GPU, se houver), por anúncio
    arm = arm + proc
    por_video_brl = anuncio_brl * (1 + reserva) + arm
    receita = preco * (1 - taxas) - _d(e["tarifa_fixa_brl"], "tarifa_fixa_brl")

    def margem(uso: Decimal, mult: Decimal = D(1)) -> Decimal:
        usados = (D(videos) * uso).to_integral_value(rounding=ROUND_HALF_UP)
        custo_video = anuncio_brl * mult * (1 + reserva) + arm
        return receita - usados * custo_video - suporte - hosp_cliente

    uso = _d(e["uso_medio"], "uso_medio")
    fixo = suporte + hosp_cliente
    sobra = receita - fixo - margem_alvo * preco
    max_sustentavel = int((sobra / por_video_brl).to_integral_value(rounding=ROUND_FLOOR)) if sobra > 0 else 0
    custo_max = D(videos) * por_video_brl + fixo
    custo_medio = (D(videos) * uso).to_integral_value(rounding=ROUND_HALF_UP) * por_video_brl + fixo
    divisor = 1 - taxas - margem_alvo
    equilibrio = lambda custo: _brl((custo + _d(e["tarifa_fixa_brl"], "t")) / divisor) if divisor > 0 else "inviável"
    cenarios = []
    for n in CENARIOS:
        hosp = D(HOSPEDAGEM_POR_FAIXA[n])
        usados = (D(videos) * uso).to_integral_value(rounding=ROUND_HALF_UP) * n
        provedor_brl = usados * anuncio_brl
        rec = receita * n
        contrib = rec - usados * (anuncio_brl * (1 + reserva) + arm) - suporte * n - hosp
        cpu_h = usados * CPU_S_POR_ANUNCIO / D(3600)
        cenarios.append({"clientes": n, "anuncios_mes": int(usados), "receita_liquida_brl": _brl(rec),
                         "provedor_brl": _brl(provedor_brl), "provedor_usd": _brl(usados * ca["sucesso_usd"]),
                         "hospedagem_brl": _brl(hosp), "contribuicao_brl": _brl(contrib),
                         "margem_pct": _brl(contrib / (preco * n) * 100) if preco else "0",
                         "cpu_horas_mes": _brl(cpu_h),
                         "nucleos_cpu": int((cpu_h / D(720) / D("0.6")).to_integral_value(rounding="ROUND_CEILING")),
                         "premissa_hospedagem": "hipótese por faixa; não é cotação"})
    return {
        "entrada": {k: str(v) for k, v in e.items()},
        "anuncio": {"cenas_ia": ca["cenas_ia"], "gerado_s": ca["gerado_s"], "cobrado_por_cena_s": ca["cobrado_por_cena_s"],
                    "video_usd": str(ca["video_usd"].quantize(D("0.0001"))), "voz_usd": str(ca["voz_usd"].quantize(D("0.0001"))),
                    "texto_usd": str(ca["texto_usd"]), "tentativa_usd": str(ca["tentativa_usd"].quantize(D("0.0001"))),
                    "sucesso_usd": str(ca["sucesso_usd"].quantize(D("0.0001"))), "sucesso_brl": _brl(anuncio_brl),
                    "por_video_com_reserva_brl": _brl(por_video_brl),
                    "fonte_video": ca["fonte_video"], "fonte_voz": ca["fonte_voz"]},
        "receita_liquida_cliente_brl": _brl(receita),
        "provedor_mes_uso_medio_brl": _brl((D(videos) * uso).to_integral_value(rounding=ROUND_HALF_UP) * anuncio_brl),
        "provedor_mes_uso_maximo_brl": _brl(D(videos) * anuncio_brl),
        "margem_uso_medio_brl": _brl(margem(uso)), "margem_uso_maximo_brl": _brl(margem(D(1))),
        "max_videos_sustentaveis": max_sustentavel,
        "preco_equilibrio_uso_maximo_brl": equilibrio(custo_max),
        "preco_equilibrio_uso_medio_brl": equilibrio(custo_medio),
        "sensibilidade": [{"aumento_pct": int(a * 100), "margem_uso_medio_brl": _brl(margem(uso, 1 + a)),
                           "margem_uso_maximo_brl": _brl(margem(D(1), 1 + a))} for a in (D("0.25"), D("0.5"), D(1))],
        "promocao": "Os preços usados são os de tabela do fal em " + registro.CONFERIDO + "; nenhum é promocional, "
                    "então o fim de uma promoção não muda esta conta.",
        "cenarios": cenarios,
        "aviso": "Margem de contribuição estimada, não lucro líquido. Uso médio, refação e custos fixos são hipóteses "
                 "até o piloto real.",
    }


def plano_para_entrada(p: dict, modelo_video: str) -> dict:
    return {"preco_mensal_brl": str(D(p["preco_centavos"]) / 100), "videos_mes": p["videos_mes"],
            "duracao_s": p["duracao_s"], "generativo_s": p["min_generativo_s"], "modelo_video": modelo_video,
            "modelo_voz": p["voz_modelo"], "caracteres": planos.caracteres_previstos(p)}


# ── proposta comercial de 2026-12-15: os três planos em três cenários ─────────────────────
CENARIOS_PROPOSTA = {
    "otimista": {"taxa_refacao": "0.15", "cotacao": "5.20", "aumento_preco_provedor": "0", "quadro_pov": False,
                 "uso": ("1", "0.6")},
    "realista": {"taxa_refacao": "0.30", "cotacao": "5.40", "aumento_preco_provedor": "0", "quadro_pov": False,
                 "uso": ("1", "0.6")},
    "pessimista": {"taxa_refacao": "0.60", "cotacao": "5.90", "aumento_preco_provedor": "0.25", "quadro_pov": True,
                   "uso": ("1", "0.8")},
}


def proposta() -> dict:
    """Para cada plano, cada cenário e o 1º modelo da lista do plano: custo por anúncio aproveitável, margem de IA com a
    franquia inteira usada (a conta do fundador: 1 − vídeos × custo ÷ preço) e margem de contribuição depois de taxas,
    impostos, armazenamento, processamento, suporte e hospedagem. Tudo determinístico; nada aqui é lucro medido."""
    out = []
    for p in planos.todos().values():
        mid = p["video_modelos"][0]
        linha = {"plano": p["id"], "nome": p["nome"], "preco_brl": str(D(p["preco_centavos"]) / 100),
                 "videos_mes": p["videos_mes"], "duracao_s": p["duracao_s"], "resolucao": p["resolucao_alvo"],
                 "modelo": registro.VIDEO[mid]["nome"], "validacao": p["validacao"],
                 "meta_custo_brl": p["custo_alvo_brl"], "cenarios": {}}
        for nome, c in CENARIOS_PROPOSTA.items():
            q = registro.custo_quadro(p["quadro_pov_modelo"] or planos.QUADRO_POV_PADRAO, 3) * planos.cenas(p) \
                if c["quadro_pov"] else D(0)
            ent = {**plano_para_entrada(p, mid), "taxa_refacao": c["taxa_refacao"], "cotacao": c["cotacao"],
                   "aumento_preco_provedor": c["aumento_preco_provedor"], "quadro_usd": str(q), "uso_medio": c["uso"][1]}
            r = simular(ent)
            preco = D(p["preco_centavos"]) / 100
            custo = D(r["anuncio"]["sucesso_brl"])
            ia_cheia = (1 - D(p["videos_mes"]) * custo / preco) * 100 if preco else D(0)
            linha["cenarios"][nome] = {
                "custo_anuncio_brl": r["anuncio"]["sucesso_brl"], "custo_anuncio_usd": r["anuncio"]["sucesso_usd"],
                "dentro_da_meta": custo <= D(p["custo_alvo_brl"]),
                "margem_ia_franquia_cheia_pct": _brl(ia_cheia),
                "margem_contribuicao_cheia_brl": r["margem_uso_maximo_brl"],
                "margem_contribuicao_parcial_brl": r["margem_uso_medio_brl"], "uso_parcial": c["uso"][1],
                "viavel": D(r["margem_uso_maximo_brl"]) > 0}
        out.append(linha)
    return {"planos": out, "premissas": {k: {x: str(y) for x, y in v.items()} for k, v in CENARIOS_PROPOSTA.items()},
            "aviso": "Hipóteses até o piloto real: refação, câmbio e uso da franquia não foram medidos. Margem de IA "
                     "com a franquia cheia é a conta da proposta (sem taxas); a margem de contribuição desconta taxa de "
                     "pagamento, impostos (6%), armazenamento, processamento, suporte e hospedagem."}

