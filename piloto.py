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
ORCAMENTO_BRL = (D("10"), D("15"))
MODELOS = ["fal-ai/longcat-video/distilled/image-to-video/480p", "fal-ai/longcat-video/distilled/image-to-video/720p",
           "tbc/mischief-1/image-to-video", "fal-ai/minimax/hailuo-02-fast/image-to-video"]
VOZES = ["julia", "gui", "sara", "bruno"]           # 4 vozes ElevenLabs para comparar com a mesma frase
ANUNCIO_S = 15
MIN_GERADO_S = 10
DEPOSITO_MINIMO_USD = D("5")        # informado por terceiros; o fal não publica o mínimo: confirmar no painel


def plano_de_teste() -> dict:
    """Um plano de 15 s com 10 s gerados para comparar os modelos em igualdade (não é oferta ao cliente)."""
    base = dict(planos.PADRAO["essencial"])
    base.update(id="essencial", video_modelos=list(MODELOS), orcamento_video_usd="0.40")
    return planos._validar(base)


def estimativa() -> dict:
    """Custo previsto do piloto inteiro, item a item, com refação de 1 cena por anúncio."""
    p = plano_de_teste()
    itens = []
    total = D(0)
    for mid in MODELOS:
        c = planos.custo_previsto(p, mid)
        cena = registro.custo_clipe(mid, ANUNCIO_S / planos.cenas(p) + 0.6)["usd"]
        usd = c["total_usd"] + cena                # um anúncio completo + uma cena refeita
        itens.append({"tipo": "anúncio", "modelo": registro.VIDEO[mid]["nome"], "id": mid, "usd": str(usd.quantize(D("0.0001"))),
                      "detalhe": f"{planos.cenas(p)} cenas de IA, voz Eleven v4 Turbo, 1 cena refeita"})
        total += usd
    for v in VOZES:
        usd = registro.custo_voz(registro.VOZ_PADRAO, 80)
        itens.append({"tipo": "prévia de voz", "modelo": "Eleven v4 Turbo", "id": v, "usd": str(usd), "detalhe": "frase padrão"})
        total += usd
    usd_teto = total * D("1.25")                   # folga para preço arredondado e uma falha cobrada
    brl = (usd_teto * COTACAO_REF * (1 + SPREAD_CARTAO)).quantize(D("0.01"), rounding=ROUND_CEILING)
    deposito_brl = (DEPOSITO_MINIMO_USD * COTACAO_REF * (1 + SPREAD_CARTAO)).quantize(D("0.01"), rounding=ROUND_CEILING)
    return {"itens": itens, "total_usd": str(total.quantize(D("0.0001"))), "teto_usd": str(usd_teto.quantize(D("0.0001"))),
            "teto_brl": str(brl), "faixa_autorizavel_brl": [str(x) for x in ORCAMENTO_BRL],
            "cabe_na_faixa": brl <= ORCAMENTO_BRL[1],
            "deposito_minimo_usd": str(DEPOSITO_MINIMO_USD), "deposito_minimo_brl": str(deposito_brl),
            "deposito_fonte": "valor citado por terceiros; o fal não publica o mínimo de recarga. Confirme no painel "
                              "de cobrança antes de depositar.",
            "cotacao": str(COTACAO_REF), "iof": str(SPREAD_CARTAO)}


SEQUENCIA = [
    "Criar a conta no fal.ai e gerar uma chave com permissão de inferência (sem cartão salvo, sem recarga automática).",
    "Depositar o mínimo que o painel pedir (estimativa: US$ 5, cerca de R$ 28 com IOF) e colocar FAL_KEY no .env.",
    "No laboratório: ler o saldo da conta (consulta gratuita) e conferir os preços de novo (precos_fal.py).",
    "Escolher uma foto de produto real e comercialmente utilizável (ex.: o módulo de memória do anúncio aprovado).",
    "Definir o teto mensal de gasto real igual ao orçamento do piloto (R$ 10–15) e PILOTO_AUTORIZADO=1.",
    "Gerar as 4 prévias de voz (mesma frase) e ouvir no laboratório; aprovar as que soarem naturais.",
    "Executar 1 anúncio de 15 s por modelo (mesma foto, mesmo roteiro, mesma voz), todos com 10 s gerados.",
    "Avaliar lado a lado no laboratório: realismo, fidelidade, movimento, nitidez, apelo e preferência.",
    "Registrar o custo real de cada anúncio (o razão mostra por chamada) e comparar com a estimativa.",
    "Aprovar para produção só o que passou; recalcular o simulador com o custo real e a taxa de refação medida.",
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
                          "Dá para oferecer 60 anúncios por R$ 59,90?", "Que configuração serve aos planos maiores?"]}
