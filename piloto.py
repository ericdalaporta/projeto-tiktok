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
ALVO_USD = D("2")                   # o menor piloto útil deve caber em cerca de US$ 2
# os três modelos baratos primeiro (os caros só depois que estes forem avaliados)
MODELOS = ["tbc/mischief-1/image-to-video@480p", "fal-ai/longcat-video/distilled/image-to-video/480p",
           "fal-ai/longcat-video/distilled/image-to-video/720p"]
# 2 femininas e 2 masculinas de estilos opostos, para ouvir o contraste com a mesma frase em pt-BR
VOZES = ["julia", "sara", "gui", "bruno"]
VOZ_DO_ANUNCIO = "julia"            # a narração dos anúncios (paga uma vez e copiada para os três modelos)
ANUNCIO_S = 15
MIN_GERADO_S = 10
# Guia oficial do fal ("How to generate AI videos with an API", atualizado em 18/10/2026): "the minimum top-up is $1".
# É documentação geral, não o que a sua conta pede: o painel de cobrança pode exigir outro valor.
DEPOSITO_MINIMO_USD = D("1")
DEPOSITO_FONTE = ("guia oficial do fal (fal.ai/learn/tools/how-to-generate-ai-videos-with-an-api, atualizado em "
                  "18/10/2026): \"the minimum top-up is $1\". A FAQ de cobrança do fal não cita mínimo. Confirme no "
                  "painel de cobrança da sua conta antes de depositar.")


def plano_de_teste() -> dict:
    """Um plano de 15 s com 10 s gerados para comparar os modelos em igualdade (não é oferta ao cliente)."""
    base = dict(planos.PADRAO["essencial"])
    base.update(id="essencial", video_modelos=list(MODELOS), orcamento_video_usd="0.40")
    return planos._validar(base)


def estimativa() -> dict:
    """Custo previsto do piloto inteiro, item a item: uma narração (copiada para os três anúncios), as cenas de cada
    modelo com 1 cena refeita, e as prévias de voz. Texto só em modelo gratuito (US$ 0)."""
    p = plano_de_teste()
    itens = []
    total = D(0)
    narr = registro.custo_voz(registro.VOZ_PADRAO, planos.caracteres_previstos(p))
    itens.append({"tipo": "narração", "modelo": "Eleven v4 Turbo", "id": VOZ_DO_ANUNCIO, "usd": str(narr),
                  "detalhe": f"uma vez ({planos.caracteres_previstos(p)} caracteres no máximo), usada nos três anúncios"})
    total += narr
    for mid in MODELOS:
        c = planos.custo_previsto(p, mid)
        cena = registro.custo_clipe(mid, ANUNCIO_S / planos.cenas(p) + 0.6)["usd"]
        usd = c["video_usd"] + cena                # as cenas de um anúncio completo + uma cena refeita
        itens.append({"tipo": "anúncio", "modelo": registro.VIDEO[mid]["nome"], "id": mid,
                      "usd": str(usd.quantize(D("0.0001"))),
                      "detalhe": f"{planos.cenas(p)} cenas de IA (pior caso: cada cena inteira), 1 cena refeita"})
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
            "cabe_na_faixa": brl <= ORCAMENTO_BRL[1], "alvo_usd": str(ALVO_USD), "cabe_no_alvo": usd_teto <= ALVO_USD,
            "deposito_minimo_usd": str(DEPOSITO_MINIMO_USD), "deposito_minimo_brl": str(deposito_brl),
            "deposito_fonte": DEPOSITO_FONTE,
            "cotacao": str(COTACAO_REF), "iof": str(SPREAD_CARTAO)}


SEQUENCIA = [
    "Criar a conta no fal.ai e gerar uma chave com permissão de inferência (sem cartão salvo, sem recarga automática).",
    "Depositar o mínimo que o painel pedir e que cubra o piloto (cerca de US$ 2; o guia do fal cita mínimo de US$ 1) "
    "e colocar FAL_KEY no .env.",
    "No laboratório: ler o saldo da conta (consulta gratuita) e conferir os preços de novo (precos_fal.py).",
    "Escolher uma foto de produto real e comercialmente utilizável (ex.: o módulo de memória do anúncio aprovado).",
    "Definir o teto mensal de gasto real igual ao orçamento do piloto (R$ 10–15) e PILOTO_AUTORIZADO=1.",
    "Gerar as 4 prévias de voz (Júlia, Sara, Gui e Bruno, mesma frase) e ouvir no laboratório; aprovar as naturais.",
    "Executar 1 anúncio de 15 s por modelo, um de cada vez: o primeiro lê a foto, escreve o roteiro e grava a narração; "
    "os outros usam exatamente o mesmo (foto, roteiro, instruções e voz). Cada um com pelo menos 10 s gerados.",
    "Se sobrar saldo, repetir uma vez com um segundo produto de outro tipo (ex.: embalagem com texto ou peça com "
    "conectores): a mesma configuração, outro teto de cerca de US$ 0,58. O piloto cabe em duas rodadas por mês.",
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
