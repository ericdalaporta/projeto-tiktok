"""O primeiro piloto pago, preparado e TRAVADO: nada aqui gasta sem autorização explícita do dono.

O que o piloto responde: qual modelo econômico dá movimento natural e preserva o produto, se o vídeo barato é
aceitável comercialmente, qual voz ElevenLabs soa mais natural em português do Brasil e quanto custa de verdade um
anúncio utilizável. Compara anúncios TERMINADOS (com narração e legendas), não só clipes soltos.

Execução só quando TODAS as travas abrem:
  1. FAL_KEY no servidor e saldo lido da conta fal (consulta gratuita) maior que o orçamento do piloto;
  2. teto mensal de gasto real (laboratório) maior ou igual ao orçamento do piloto;
  3. PILOTO_AUTORIZADO=1 no ambiente do servidor (decisão do dono fora da página);
  4. o dono digita o valor do orçamento na confirmação.
Cada anúncio do piloto passa pelo mesmo caminho de produção dos clientes (reserva, autorização antes de cada
chamada, gasto registrado por chamada, pendências), com um cliente de laboratório e um plano de teste."""
from __future__ import annotations

import os
from decimal import ROUND_CEILING, Decimal

import financeiro
import planos
import registro

D = Decimal
COTACAO_REF = D(os.environ.get("COTACAO_USD_BRL", "5.40"))
SPREAD_CARTAO = D("0.035")          # IOF de compra internacional no cartão (3,5%), sem contar o spread do banco
# Piloto redesenhado em 2026-12-15 para a arquitetura comercial nova (720p nativo; 1080p só como candidato).
# Fase 1 (executável aqui): os 2 modelos 720p dos planos, os 4 modos visuais, anúncios de 10 s (Essencial).
MODELOS = ["fal-ai/longcat-video/distilled/image-to-video/720p", "tbc/mischief-1/image-to-video"]
MODOS = ["pov_unboxing", "pov_review", "demonstracao", "cinematico"]
# 1 voz feminina e 1 masculina para a narração, mais 6 prévias para ouvir o contraste (mesma frase em pt-BR)
VOZES = ["julia", "sara", "gui", "bruno", "rogerio", "raquel", "aline", "daniel"]
VOZ_DO_ANUNCIO = "julia"
ANUNCIO_S = 10
MIN_GERADO_S = 10
# Fase 2 (só se a fase 1 aprovar algum modelo): 1 clipe curto de cada candidato 1080p NATIVO, com o mesmo primeiro
# quadro, para comparar com 720p ampliado. Não passa pela produção do cliente (é um teste isolado no laboratório).
CANDIDATOS_1080P = [("fal-ai/ltx-2.3/image-to-video/fast", 6), ("runware/prunaai:p-video@1080p", 5)]
# A conta do fundador no fal pede recarga mínima de US$ 10 (painel de cobrança, informado em 2026-12-15). O guia geral
# do fal citava US$ 1; vale o que o painel da conta pede.
DEPOSITO_MINIMO_USD = D("10")
DEPOSITO_FONTE = ("painel de cobrança da conta do fundador no fal (recarga mínima de US$ 10, informada em 2026-12-15); "
                  "o guia geral do fal citava US$ 1, que não vale para esta conta.")
ALVO_USD = D("3.50")                # o piloto útil deve caber em cerca de US$ 3,50 (sobra saldo da recarga mínima)
ORCAMENTO_BRL = (D("15"), D("25"))


def plano_de_teste() -> dict:
    """Um plano de 10 s, todo gerado, em 720p nativo, para comparar os modelos em igualdade (não é oferta)."""
    base = dict(planos.PADRAO["essencial"])
    base.update(id="essencial", video_modelos=list(MODELOS), orcamento_video_usd="0.40", resolucao_alvo="720p",
                quadro_pov_modelo=planos.QUADRO_POV_PADRAO)       # o piloto mede se o quadro POV compensa
    return planos._validar(base)


def estimativa() -> dict:
    """Custo previsto do piloto inteiro, item a item. Fase 1: por modo, uma narração (copiada para os dois modelos) e,
    por modelo, as cenas com 1 cena refeita; nos 2 modos POV, o quadro POV preparado em um dos anúncios. Mais as
    prévias de voz e a fase 2 (1080p). Texto só em modelo gratuito (US$ 0)."""
    p = plano_de_teste()
    itens = []
    total = D(0)
    narr = registro.custo_voz(registro.VOZ_PADRAO, planos.caracteres_previstos(p))
    for modo in MODOS:
        silencioso = modo == "cinematico"              # um anúncio sem narração: confere a produção muda
        if not silencioso:
            itens.append({"fase": 1, "tipo": "narração", "modelo": "Eleven v4 Turbo", "id": f"{modo}:{VOZ_DO_ANUNCIO}",
                          "usd": str(narr), "detalhe": f"{modo}: uma vez, usada nos dois modelos"})
            total += narr
        for mid in MODELOS:
            c = planos.custo_previsto(p, mid, narracao=False)
            cena = registro.custo_clipe(mid, ANUNCIO_S / planos.cenas(p) + 0.6)["usd"]
            usd = c["video_usd"] + cena
            itens.append({"fase": 1, "tipo": "anúncio", "modelo": registro.VIDEO[mid]["nome"], "id": f"{modo}:{mid}",
                          "usd": str(usd.quantize(D("0.0001"))),
                          "detalhe": f"{modo}, {ANUNCIO_S} s, {planos.cenas(p)} cenas de IA + 1 refeita"
                                     + (" (sem narração)" if silencioso else "")})
            total += usd
        if modo in ("pov_unboxing", "pov_review"):
            q = registro.custo_quadro(planos.QUADRO_POV_PADRAO, 3) * planos.cenas(p)
            itens.append({"fase": 1, "tipo": "quadro POV", "modelo": registro.QUADRO[planos.QUADRO_POV_PADRAO]["nome"],
                          "id": f"{modo}:quadro", "usd": str(q), "detalhe": f"{modo}: mãos preparadas (pipeline B) "
                          f"em um dos anúncios, {planos.cenas(p)} quadros"})
            total += q
    for v in VOZES:
        usd = registro.custo_voz(registro.VOZ_PADRAO, 80)
        itens.append({"fase": 1, "tipo": "prévia de voz", "modelo": "Eleven v4 Turbo", "id": v, "usd": str(usd),
                      "detalhe": "frase padrão"})
        total += usd
    for mid, seg in CANDIDATOS_1080P:
        usd = registro.custo_clipe(mid, seg)["usd"]
        itens.append({"fase": 2, "tipo": "clipe 1080p", "modelo": registro.VIDEO[mid]["nome"], "id": mid,
                      "usd": str(usd), "detalhe": f"1 clipe de {seg} s com o mesmo primeiro quadro (só se a fase 1 "
                      "aprovar)"})
        total += usd
    usd_teto = total * D("1.25")                   # folga para preço arredondado e uma falha cobrada
    brl = (usd_teto * COTACAO_REF * (1 + SPREAD_CARTAO)).quantize(D("0.01"), rounding=ROUND_CEILING)
    deposito_brl = (DEPOSITO_MINIMO_USD * COTACAO_REF * (1 + SPREAD_CARTAO)).quantize(D("0.01"), rounding=ROUND_CEILING)
    fase1 = sum(D(x["usd"]) for x in itens if x["fase"] == 1)
    return {"itens": itens, "total_usd": str(total.quantize(D("0.0001"))), "teto_usd": str(usd_teto.quantize(D("0.0001"))),
            "fase1_usd": str(fase1.quantize(D("0.0001"))), "teto_brl": str(brl),
            "faixa_autorizavel_brl": [str(x) for x in ORCAMENTO_BRL],
            "cabe_na_faixa": brl <= ORCAMENTO_BRL[1], "alvo_usd": str(ALVO_USD), "cabe_no_alvo": usd_teto <= ALVO_USD,
            "deposito_minimo_usd": str(DEPOSITO_MINIMO_USD), "deposito_minimo_brl": str(deposito_brl),
            "deposito_fonte": DEPOSITO_FONTE, "cotacao": str(COTACAO_REF), "iof": str(SPREAD_CARTAO)}


SEQUENCIA = [
    "Revogar a chave do fal que foi exposta na conversa e gerar uma nova (inferência apenas; sem cartão salvo e sem "
    "recarga automática). Colocar a nova FAL_KEY só no .env.",
    "Depositar a recarga mínima que o painel pede (US$ 10); o piloto usa cerca de US$ 3 e o resto fica como saldo.",
    "No laboratório: conferir a chave e ler o saldo (consultas gratuitas) e conferir os preços de novo (precos_fal.py).",
    "Escolher uma foto de produto real e comercialmente utilizável, com foto da embalagem (para o POV Unboxing).",
    "Definir o teto mensal de gasto real igual ao orçamento do piloto e PILOTO_AUTORIZADO=1.",
    "Gerar as 8 prévias de voz (mesma frase) e ouvir no laboratório; aprovar só as naturais em pt-BR.",
    "Fase 1: para cada modo (POV Unboxing, POV Review, Demonstração, Cinemático), 1 anúncio de 10 s por modelo 720p "
    "(LongCat e Mischief), com o mesmo roteiro e a mesma voz; o Cinemático sem narração (produção muda).",
    "Nos dois modos POV, repetir um anúncio com o quadro POV preparado (pipeline B) para medir se as mãos melhoram.",
    "Comparar no laboratório a ampliação local (lanczos + nitidez leve) contra o 720p cru, sem custo.",
    "Fase 2 (só se algum 720p for aprovado): 1 clipe de cada candidato 1080p nativo com o mesmo primeiro quadro.",
    "Avaliar lado a lado: fidelidade do produto, mãos, física, continuidade, realismo, nitidez, narração e apelo.",
    "Registrar o custo real de cada anúncio (o razão mostra por chamada) e recalcular o simulador com a refação medida.",
]


def travas(teto_mensal_micro: int, saldo_fal: dict | None, tem_chave: bool) -> list[dict]:
    est = estimativa()
    teto = financeiro.usd_micro(est["teto_usd"], para_cima=True)
    saldo_ok = bool(saldo_fal) and financeiro.usd_micro(str(saldo_fal.get("valor") or 0)) >= teto
    return [
        {"trava": "Chave do fal no servidor", "ok": tem_chave},
        {"trava": "Saldo lido da conta fal cobre o piloto", "ok": saldo_ok,
         "detalhe": f"saldo lido: US$ {saldo_fal['valor']}" if saldo_fal else "saldo ainda não lido"},
        {"trava": "Teto mensal de gasto real cobre o piloto", "ok": teto_mensal_micro >= teto,
         "detalhe": f"teto: US$ {financeiro.micro_em_usd(teto_mensal_micro)}; piloto: US$ {est['teto_usd']}"},
        {"trava": "PILOTO_AUTORIZADO=1 no servidor", "ok": os.environ.get("PILOTO_AUTORIZADO") == "1"},
    ]


def resumo(teto_mensal_micro: int, saldo_fal: dict | None, tem_chave: bool) -> dict:
    t = travas(teto_mensal_micro, saldo_fal, tem_chave)
    return {"estimativa": estimativa(), "sequencia": SEQUENCIA, "travas": t, "liberado": all(x["ok"] for x in t),
            "modelos": [registro.resumo_video(m) for m in MODELOS], "vozes": VOZES,
            "perguntas": ["Qual modelo dá movimento natural?", "Qual preserva melhor o produto?",
                          "O vídeo barato é aceitável para vender?", "Qual voz ElevenLabs soa mais natural em pt-BR?",
                          "Quanto custa de verdade um anúncio utilizável?",
                          "O Essencial cabe em R$ 0,75 por anúncio aproveitável?",
                          "O quadro POV preparado vale o custo extra?",
                          "Algum 1080p nativo justifica o Premium?"],
            "modos": MODOS, "candidatos_1080p": [registro.resumo_video(m) for m, _ in CANDIDATOS_1080P],
            "criterios": CRITERIOS}


CRITERIOS = {
    "qualidade": ["Produto reconhecível em todas as cenas: forma, cor, logotipo e texto impresso iguais à foto",
                  "Mãos com 5 dedos e pegada plausível em pelo menos 80% das cenas POV",
                  "Sem cintilação, sem quadro preto ou congelado (portões automáticos) e sem objeto surgindo do nada",
                  "Nota média de 3,5/5 ou mais na avaliação lado a lado (realismo, movimento, apelo)",
                  "Narração sem erro de pronúncia em pt-BR que mude o sentido"],
    "financeiro": ["Custo real por anúncio aproveitável ≤ meta do plano (R$ 0,75 Essencial; R$ 1,14 Pro)",
                   "Refação medida ≤ 30% (a premissa do simulador)",
                   "Custo real até 15% acima da estimativa da tabela (senão, recalcular os tetos)"],
    "rejeicao": ["Produto trocado ou deformado em mais de 1 de 4 anúncios do modelo",
                 "Mãos deformadas na maioria das cenas POV",
                 "Custo real por anúncio aproveitável acima da meta mesmo sem o quadro POV",
                 "Falha técnica (fila, erro ou tempo) em mais de 25% dos pedidos"],
}

