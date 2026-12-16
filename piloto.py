"""O piloto pago, preparado e TRAVADO: nada aqui gasta sem autorização explícita do dono.

O que o piloto responde: qual modelo econômico dá movimento natural e preserva o produto, se o quadro POV preparado
vale o custo, se o vídeo barato é aceitável comercialmente, qual voz ElevenLabs soa mais natural em pt-BR, se algum
1080p nativo justifica o Premium e quanto custa de verdade um anúncio utilizável (com refação). Compara anúncios
TERMINADOS (com narração e legendas), não clipes soltos.

Execução só quando TODAS as travas abrem:
  1. FAL_KEY no servidor e saldo lido da conta fal (consulta gratuita) que cobre a parte do fal no piloto;
  2. teto mensal de gasto real (laboratório) maior ou igual ao orçamento do piloto;
  3. PILOTO_AUTORIZADO=1 no ambiente do servidor (decisão do dono fora da página);
  4. o dono digita o valor do orçamento na confirmação.
Cada anúncio do piloto passa pelo mesmo caminho de produção dos clientes (reserva, autorização antes de cada
chamada, gasto registrado por chamada, pendências), com um cliente interno de laboratório e um plano de teste.

Correções da missão 7 (defeitos confirmados no código anterior):
  - franquia: o cliente do piloto recebia 4 vídeos por MÊS (chave idempotente "piloto-AAAAMM"); a terceira rodada de
    modo do mês era recusada. Agora cada rodada recebe exatamente os vídeos que pede (financeiro.conceder_videos);
  - orçamento: o anúncio repetido com o quadro POV (pipeline B) só contava o quadro, não o vídeo dele. Agora cada
    anúncio de cada rodada é contado (10 anúncios na fase 1, não 8);
  - quadro POV: exigia o modelo de imagem "aprovado", que nunca está aprovado antes do piloto: a pipeline B nunca
    rodava. Agora o piloto força o modelo de quadro só no anúncio B (como já forçava o de vídeo);
  - embalagem e referência: não chegavam ao anúncio (o POV Unboxing do piloto era recusado sem embalagem);
  - fase 2 (1080p): não havia como executar. Agora é uma rodada de verdade, um anúncio de 10 s em UMA tomada contínua
    (o LTX cobra no mínimo 6 s por clipe: 3 cenas custariam 18 s). O candidato da Runware saiu do piloto executável:
    a Runware não está ligada à produção (catálogo e saldo) e exige compra mínima à parte (docs/MISSAO_7_RELATORIO.md).
"""
from __future__ import annotations

import os
from decimal import ROUND_CEILING, Decimal

import financeiro
import planos
import registro

D = Decimal
COTACAO_REF = D(os.environ.get("COTACAO_USD_BRL", "5.40"))
IOF_CARTAO = D("0.035")             # IOF de compra internacional no cartão (3,5%), SEM o spread do banco
SPREAD_CARTAO = IOF_CARTAO          # nome antigo (enganoso: não inclui spread); mantido para compatibilidade
# economia.CAMBIO_EXTRA (6% = IOF + spread hipotético) é a conversão das projeções comerciais. A divergência é
# conhecida e documentada em docs/FINANCAS_PILOTO.md; unificar é decisão do fundador (nenhum valor muda aqui).
# Fase 1 (720p nativo): os 2 modelos 720p dos planos, os 4 modos visuais, anúncios de 10 s (Essencial).
MODELOS = ["fal-ai/longcat-video/distilled/image-to-video/720p", "tbc/mischief-1/image-to-video"]
MODOS = ["pov_unboxing", "pov_review", "demonstracao", "cinematico"]
POV_COM_QUADRO = ("pov_unboxing", "pov_review")     # nesses, um anúncio a mais com o quadro POV preparado (pipeline B)
MODELO_DO_QUADRO = MODELOS[0]                        # o anúncio B usa o modelo de vídeo mais barato por quadro
# 1 voz feminina e 1 masculina para a narração, mais 6 prévias para ouvir o contraste (mesma frase em pt-BR)
VOZES = ["julia", "sara", "gui", "bruno", "rogerio", "raquel", "aline", "daniel"]
VOZ_DO_ANUNCIO = "julia"
ANUNCIO_S = 10
MIN_GERADO_S = 10
# Fase 2 (só depois que algum 720p for aprovado em algum modo): 1080p NATIVO, um anúncio de 10 s em uma tomada
# contínua, com a mesma preparação (foto, roteiro, voz) de uma rodada da fase 1.
CANDIDATOS_1080P = [("fal-ai/ltx-2.3/image-to-video/fast", 1)]           # (modelo, cenas)
# fora do piloto executável (precisa de integração e de compra mínima na Runware), só documentado
CANDIDATOS_1080P_BLOQUEADOS = [("runware/prunaai:p-video@1080p", "a Runware não está ligada à produção do app e exige "
                                "compra mínima de US$ 5 para liberar vídeo")]
# A conta do fundador no fal pede recarga mínima de US$ 10 (painel de cobrança, informado em 2026-12-15).
DEPOSITO_MINIMO_USD = D("10")
DEPOSITO_FONTE = ("painel de cobrança da conta do fundador no fal (recarga mínima de US$ 10, informada em 2026-12-15); "
                  "o guia geral do fal citava US$ 1, que não vale para esta conta.")
ALVO_USD = D("3.50")                # o piloto útil deve caber em cerca de US$ 3,50 (sobra saldo da recarga mínima)
ORCAMENTO_BRL = (D("15"), D("25"))
FOLGA = D("1.25")                   # preço arredondado e uma falha cobrada


def plano_de_teste(resolucao: str = "720p", cenas: int = 0) -> dict:
    """Um plano de 10 s, todo gerado, para comparar os modelos em igualdade (não é oferta). 720p: os modelos da fase 1
    e o quadro POV; 1080p: os candidatos nativos, com o número de cenas da rodada."""
    base = dict(planos.PADRAO["essencial"])
    if resolucao == "1080p":
        base.update(id="essencial", video_modelos=[m for m, _ in CANDIDATOS_1080P], orcamento_video_usd="1.40",
                    resolucao_alvo="1080p", quadro_pov_modelo="", voz_modelo=registro.VOZ_PADRAO)
    else:
        base.update(id="essencial", video_modelos=list(MODELOS), orcamento_video_usd="0.40", resolucao_alvo="720p",
                    quadro_pov_modelo=planos.QUADRO_POV_PADRAO)       # o piloto mede se o quadro POV compensa
    if cenas:
        base["cenas"] = cenas
    return planos._validar(base)


def anuncios_da_rodada(modo: str, fase: int = 1) -> list[dict]:
    """O que UMA rodada pede: na fase 1, um anúncio por modelo 720p (pipeline A) e, nos POV, um a mais com o quadro
    preparado (pipeline B); na fase 2, um anúncio por candidato 1080p nativo, em tomada contínua."""
    if fase == 2:
        return [{"modelo": m, "pipeline": "A", "cenas": n, "resolucao": "1080p"} for m, n in CANDIDATOS_1080P]
    out = [{"modelo": m, "pipeline": "A", "cenas": 0, "resolucao": "720p"} for m in MODELOS]
    if modo in POV_COM_QUADRO:
        out.append({"modelo": MODELO_DO_QUADRO, "pipeline": "B", "cenas": 0, "resolucao": "720p"})
    return out


def narrado(modo: str) -> bool:
    return modo != "cinematico"                        # o Cinematográfico confere a produção sem narração


def custo_do_anuncio(item: dict) -> dict:
    """Custo previsto de UM anúncio da rodada (pior caso das cenas + 1 cena refeita, + quadros na pipeline B), e o
    que a produção reserva para ele no razão (o teto que nunca passa)."""
    p = plano_de_teste(item["resolucao"], item.get("cenas") or 0)
    qm = planos.QUADRO_POV_PADRAO if item["pipeline"] == "B" else ""
    c = planos.custo_previsto(p, item["modelo"], narracao=False, quadro_modelo=qm)
    usd = c["video_usd"] + c["uma_cena_usd"] + c["quadros_usd"]
    n = planos.cenas(p)                       # esperado: cada cena com a duração nominal, sem refação
    esperado = registro.custo_clipe(item["modelo"], p["duracao_s"] / n)["usd"] * n + c["quadros_usd"]
    return {"usd": usd, "esperado_usd": esperado, "video_usd": c["video_usd"] + c["uma_cena_usd"],
            "quadros_usd": c["quadros_usd"],
            "reserva_micro": planos.orcamento_do_pedido(p, planos.custo_previsto(p, item["modelo"], narracao=True,
                                                                                 quadro_modelo=qm), 1)}


def estimativa() -> dict:
    """Custo previsto do piloto inteiro, item a item e por provedor. Fase 1: por modo, uma narração (copiada para
    todos os anúncios da rodada) e cada anúncio da rodada; mais as prévias de voz. Fase 2: um anúncio 1080p de 10 s
    em tomada contínua, reaproveitando a narração de uma rodada da fase 1. Texto só em modelo gratuito (US$ 0)."""
    p = plano_de_teste()
    itens = []
    narr = registro.custo_voz(registro.VOZ_PADRAO, planos.caracteres_previstos(p))
    narr_nominal = registro.custo_voz(registro.VOZ_PADRAO, p["duracao_s"] * 16)
    for modo in MODOS:
        if narrado(modo):
            itens.append({"fase": 1, "tipo": "narração", "provedor": "fal", "modelo": "Eleven v4 Turbo",
                          "id": f"{modo}:{VOZ_DO_ANUNCIO}", "usd": narr, "esperado_usd": narr_nominal,
                          "detalhe": f"{modo}: uma vez, copiada para todos os anúncios da rodada"})
        for item in anuncios_da_rodada(modo):
            c = custo_do_anuncio(item)
            itens.append({"fase": 1, "tipo": "anúncio" if item["pipeline"] == "A" else "anúncio com quadro POV",
                          "provedor": registro.provedor(item["modelo"]), "modelo": registro.VIDEO[item["modelo"]]["nome"],
                          "id": f"{modo}:{item['modelo']}:{item['pipeline']}", "usd": c["usd"],
                          "esperado_usd": c["esperado_usd"],
                          "detalhe": f"{modo}, {ANUNCIO_S} s, {planos.cenas(p)} cenas de IA + 1 refeita"
                                     + (f" + {planos.cenas(p)} quadros POV (US$ {c['quadros_usd']})"
                                        if item["pipeline"] == "B" else "")
                                     + ("" if narrado(modo) else " (sem narração)")})
    for v in VOZES:
        itens.append({"fase": 1, "tipo": "prévia de voz", "provedor": "fal", "modelo": "Eleven v4 Turbo", "id": v,
                      "usd": registro.custo_voz(registro.VOZ_PADRAO, 80),
                      "esperado_usd": registro.custo_voz(registro.VOZ_PADRAO, 80), "detalhe": "frase padrão"})
    for item in anuncios_da_rodada("pov_review", fase=2):
        c = custo_do_anuncio(item)
        itens.append({"fase": 2, "tipo": "anúncio 1080p", "provedor": registro.provedor(item["modelo"]),
                      "modelo": registro.VIDEO[item["modelo"]]["nome"], "id": item["modelo"], "usd": c["usd"],
                      "esperado_usd": c["esperado_usd"],
                      "detalhe": f"{ANUNCIO_S} s em {item['cenas']} tomada contínua + 1 refeita; mesma narração de "
                                 "uma rodada da fase 1 (só se algum 720p for aprovado)"})
    total = sum((i["usd"] for i in itens), D(0))
    esperado = sum((i["esperado_usd"] for i in itens), D(0))
    por_provedor: dict[str, Decimal] = {}
    for i in itens:
        por_provedor[i["provedor"]] = por_provedor.get(i["provedor"], D(0)) + i["usd"]
    usd_teto = total * FOLGA
    brl = (usd_teto * COTACAO_REF * (1 + IOF_CARTAO)).quantize(D("0.01"), rounding=ROUND_CEILING)
    deposito_brl = (DEPOSITO_MINIMO_USD * COTACAO_REF * (1 + IOF_CARTAO)).quantize(D("0.01"), rounding=ROUND_CEILING)
    fase1 = sum((i["usd"] for i in itens if i["fase"] == 1), D(0))
    for i in itens:
        i["usd"] = str(D(i["usd"]).quantize(D("0.0001")))
        i["esperado_usd"] = str(D(i["esperado_usd"]).quantize(D("0.0001")))
    return {"itens": itens, "total_usd": str(total.quantize(D("0.0001"))), "teto_usd": str(usd_teto.quantize(D("0.0001"))),
            "fase1_usd": str(fase1.quantize(D("0.0001"))), "teto_brl": str(brl),
            "esperado_usd": str(esperado.quantize(D("0.0001"))),
            "esperado_brl": str((esperado * COTACAO_REF * (1 + IOF_CARTAO)).quantize(D("0.01"), rounding=ROUND_CEILING)),
            "anuncios": sum(1 for i in itens if i["tipo"].startswith("anúncio")),
            "por_provedor_usd": {k: str((x * FOLGA).quantize(D("0.0001"))) for k, x in por_provedor.items()},
            "faixa_autorizavel_brl": [str(x) for x in ORCAMENTO_BRL],
            "cabe_na_faixa": brl <= ORCAMENTO_BRL[1], "alvo_usd": str(ALVO_USD), "cabe_no_alvo": usd_teto <= ALVO_USD,
            "deposito_minimo_usd": str(DEPOSITO_MINIMO_USD), "deposito_minimo_brl": str(deposito_brl),
            "deposito_fonte": DEPOSITO_FONTE, "cotacao": str(COTACAO_REF), "iof": str(IOF_CARTAO),
            "fora_do_piloto": [{"modelo": registro.VIDEO[m]["nome"], "motivo": mot} for m, mot in CANDIDATOS_1080P_BLOQUEADOS]}


# ── Etapa B: Moda (só depois que algum 720p for aprovado na fase 1) ─────────────────────────
# Um anúncio de 10 s por estilo, em UMA tomada contínua do LongCat (o Mischief não gera 10 s num pedido), com o
# quadro de referência (a peça vestida por uma pessoa adulta fictícia). Sem narração, sem voz, sem reconhecimento.
MODA_MODELO = MODELOS[0]
MODA_ESTILOS = ("espelho", "celular", "pose", "apresentacao", "lookbook", "demonstracao")


def anuncio_moda() -> dict:
    return {"modelo": MODA_MODELO, "pipeline": "B", "cenas": 1, "resolucao": "720p"}


def custo_moda() -> dict:
    """UM anúncio de Moda do piloto: pior caso da tomada (+1 refeita) e o quadro de referência; e o esperado."""
    import moda
    p = plano_de_teste("720p", 1)
    c = planos.custo_previsto(p, MODA_MODELO, narracao=False, quadro_modelo=moda.QUADRO_MODELO)
    esperado = registro.custo_clipe(MODA_MODELO, p["duracao_s"])["usd"] + registro.custo_quadro(moda.QUADRO_MODELO, 2)
    return {"usd": c["video_usd"] + c["uma_cena_usd"] + c["quadros_usd"], "esperado_usd": esperado,
            "quadros_usd": c["quadros_usd"]}


def estimativa_moda(estilos=MODA_ESTILOS) -> dict:
    """O orçamento da Etapa B, separado do piloto principal (tem confirmação própria no laboratório)."""
    c = custo_moda()
    n = len(estilos)
    total, esperado = c["usd"] * n, c["esperado_usd"] * n
    teto = total * FOLGA
    brl = (teto * COTACAO_REF * (1 + IOF_CARTAO)).quantize(D("0.01"), rounding=ROUND_CEILING)
    return {"estilos": list(estilos), "anuncios": n, "por_anuncio_usd": str(c["usd"].quantize(D("0.0001"))),
            "quadro_usd": str(c["quadros_usd"].quantize(D("0.0001"))),
            "total_usd": str(total.quantize(D("0.0001"))), "esperado_usd": str(esperado.quantize(D("0.0001"))),
            "teto_usd": str(teto.quantize(D("0.0001"))), "teto_brl": str(brl), "modelo": MODA_MODELO,
            "detalhe": "1 anúncio de 10 s por estilo, uma tomada contínua 720p + 1 refeita, quadro de referência "
                       "(até 3 imagens); sem narração"}


# ── três orçamentos para o fundador escolher (nenhum executado) ─────────────────────────
def orcamentos() -> list[dict]:
    """Mínimo, equilibrado (núcleo + Moda) e ampliado. Cada um separa o DEPÓSITO (recarga mínima do fal, que fica como
    saldo) do CONSUMO previsto (esperado e teto com folga), e diz quantos anúncios, quadros e falas entram."""
    est = estimativa()
    itens = est["itens"]
    um = lambda i: D(i["usd"])                                       # noqa: E731
    esp = lambda i: D(i["esperado_usd"])                             # noqa: E731
    moda_c = custo_moda()

    def montar(nome, filtro, estilos_moda, repeticoes, perguntas, incerteza):
        sel = [i for i in itens if filtro(i)]
        anuncios = [i for i in sel if i["tipo"].startswith("anúncio")]
        teto = sum((um(i) for i in sel), D(0)) + moda_c["usd"] * len(estilos_moda)
        esperado = sum((esp(i) for i in sel), D(0)) + moda_c["esperado_usd"] * len(estilos_moda)
        # regeneração: anúncios inteiros repetidos (além da cena refeita que já está no teto de cada um)
        media = (sum((um(i) for i in anuncios), D(0)) / len(anuncios)) if anuncios else D(0)
        teto += media * repeticoes
        esperado += media * repeticoes / 2
        teto_folga = teto * FOLGA
        conv = COTACAO_REF * (1 + IOF_CARTAO)
        quadros = sum((D(i["usd"]) for i in sel if i["tipo"] == "anúncio com quadro POV"), D(0))
        return {"nome": nome, "anuncios": len(anuncios) + len(estilos_moda) + repeticoes,
                "anuncios_moda": len(estilos_moda), "repeticoes": repeticoes,
                "narracoes": sum(1 for i in sel if i["tipo"] == "narração"),
                "previas_voz": sum(1 for i in sel if i["tipo"] == "prévia de voz"),
                "voz_usd": str(sum((um(i) for i in sel if i["tipo"] in ("narração", "prévia de voz")), D(0))
                               .quantize(D("0.0001"))),
                "anuncios_com_quadro_usd": str((quadros + moda_c["usd"] * len(estilos_moda)).quantize(D("0.0001"))),
                "tem_1080p": any(i["fase"] == 2 for i in sel),
                "esperado_usd": str(esperado.quantize(D("0.0001"))),
                "esperado_brl": str((esperado * conv).quantize(D("0.01"), rounding=ROUND_CEILING)),
                "teto_usd": str(teto_folga.quantize(D("0.0001"))),
                "teto_brl": str((teto_folga * conv).quantize(D("0.01"), rounding=ROUND_CEILING)),
                "deposito_usd": str(DEPOSITO_MINIMO_USD),
                "deposito_brl": str((DEPOSITO_MINIMO_USD * conv).quantize(D("0.01"), rounding=ROUND_CEILING)),
                "deposito_cobre": teto_folga <= DEPOSITO_MINIMO_USD, "provedor": "fal (todos os itens)",
                "perguntas": perguntas, "incerteza": incerteza}

    nucleo = lambda i: i["fase"] == 1 and i["tipo"] != "prévia de voz"   # noqa: E731
    return [
        montar("Mínimo",
               lambda i: i["fase"] == 1 and (i["id"].startswith(("pov_review:", "cinematico:")) and
                                             i["tipo"] in ("anúncio", "narração")
                                             or i["tipo"] == "prévia de voz" and i["id"] in ("julia", "gui")),
               (), 0,
               ["LongCat ou Mischief dão movimento natural em 720p?", "O produto continua igual?",
                "A narração Eleven v4 Turbo soa natural em pt-BR?"],
               "alta: 4 anúncios em 2 modos não aprovam os outros modos, nem o quadro POV, nem a Moda"),
        montar("Equilibrado (núcleo + Moda)",
               lambda i: nucleo(i) or i["tipo"] == "prévia de voz", ("espelho", "celular", "pose", "lookbook"), 1,
               ["Tudo do mínimo, nos 4 modos", "O quadro POV preparado vale o custo?",
                "A Moda preserva cor, estampa e forma da peça?", "A pessoa fictícia parece real e coerente?",
                "Qual voz das 8 é a mais natural?"],
               "média: 1 anúncio por combinação; refação real medida em ~15 anúncios"),
        montar("Ampliado",
               lambda i: True, MODA_ESTILOS, 3,
               ["Tudo do equilibrado", "1080p nativo (LTX) justifica um Premium?", "Os 6 estilos de Moda",
                "Repetição de 3 anúncios para medir a variação entre tentativas"],
               "média-baixa para 720p; o 1080p continua com 1 amostra só"),
    ]


def reserva_da_rodada(modo: str, fase: int = 1) -> int:
    """O que uma rodada reserva no razão ao mesmo tempo (todos os anúncios dela entram na fila juntos)."""
    return sum(custo_do_anuncio(i)["reserva_micro"] for i in anuncios_da_rodada(modo, fase))


SEQUENCIA = [
    "Revogar a chave do fal que foi exposta na conversa e gerar uma nova (inferência apenas; sem cartão salvo e sem "
    "recarga automática). Colocar a nova FAL_KEY só no .env.",
    "Depositar a recarga mínima que o painel pede (US$ 10); o piloto usa cerca de US$ 3 e o resto fica como saldo.",
    "No laboratório: conferir a chave e ler o saldo (consultas gratuitas) e conferir os preços de novo (precos_fal.py).",
    "Escolher uma foto de produto real e comercialmente utilizável, com foto da embalagem (para o POV Unboxing).",
    "Definir o teto mensal de gasto real igual ao orçamento do piloto e PILOTO_AUTORIZADO=1.",
    "Gerar as 8 prévias de voz (mesma frase) e ouvir no laboratório; aprovar só as naturais em pt-BR.",
    "Fase 1, uma rodada por modo (POV Review, Cinematográfico, Demonstração, POV Unboxing com a embalagem): cada rodada "
    "faz 1 anúncio de 10 s por modelo 720p (LongCat e Mischief) e, nos POV, 1 a mais com o quadro POV preparado; mesmo "
    "roteiro e mesma voz em todos; o Cinematográfico sem narração (produção muda).",
    "Comparar no laboratório a ampliação local (lanczos + nitidez leve) contra o 720p cru, sem custo.",
    "Aprovar modelo por modo (só os modos em que ele entregou um anúncio real e passou na rubrica).",
    "Fase 2 (só se algum 720p for aprovado): 1 anúncio de 10 s em 1080p nativo (LTX 2.3 Fast, tomada contínua), com "
    "a mesma preparação de uma rodada da fase 1.",
    "Registrar o custo real de cada anúncio (o razão mostra por chamada) e recalcular o simulador com a refação medida.",
]


def _saldo_cobre(saldo: dict | None, micro: int) -> bool:
    return bool(saldo) and financeiro.usd_micro(str(saldo.get("valor") or 0)) >= micro


def travas(teto_mensal_micro: int, saldo_fal: dict | None, tem_chave: bool) -> list[dict]:
    est = estimativa()
    teto = financeiro.usd_micro(est["teto_usd"], para_cima=True)
    fal = financeiro.usd_micro(est["por_provedor_usd"].get("fal", "0"), para_cima=True)
    return [
        {"trava": "Chave do fal no servidor", "ok": tem_chave},
        {"trava": "Saldo lido da conta fal cobre a parte do fal no piloto", "ok": _saldo_cobre(saldo_fal, fal),
         "detalhe": (f"saldo lido: US$ {saldo_fal['valor']}; parte do fal: US$ {financeiro.micro_em_usd(fal)}"
                     if saldo_fal else "saldo ainda não lido")},
        {"trava": "Teto mensal de gasto real cobre o piloto", "ok": teto_mensal_micro >= teto,
         "detalhe": f"teto: US$ {financeiro.micro_em_usd(teto_mensal_micro)}; piloto: US$ {est['teto_usd']}"},
        {"trava": "PILOTO_AUTORIZADO=1 no servidor", "ok": os.environ.get("PILOTO_AUTORIZADO") == "1"},
    ]


def resumo(teto_mensal_micro: int, saldo_fal: dict | None, tem_chave: bool) -> dict:
    t = travas(teto_mensal_micro, saldo_fal, tem_chave)
    return {"estimativa": estimativa(), "sequencia": SEQUENCIA, "travas": t, "liberado": all(x["ok"] for x in t),
            "modelos": [registro.resumo_video(m) for m in MODELOS], "vozes": VOZES,
            "rodadas": {m: [{**i, "nome": registro.VIDEO[i["modelo"]]["nome"]} for i in anuncios_da_rodada(m)]
                        for m in MODOS},
            "perguntas": ["Qual modelo dá movimento natural?", "Qual preserva melhor o produto?",
                          "O vídeo barato é aceitável para vender?", "Qual voz ElevenLabs soa mais natural em pt-BR?",
                          "Quanto custa de verdade um anúncio utilizável?",
                          "O Essencial cabe em R$ 0,75 por anúncio aproveitável?",
                          "O quadro POV preparado vale o custo extra?",
                          "Algum 1080p nativo justifica o Premium?"],
            "modos": MODOS, "candidatos_1080p": [registro.resumo_video(m) for m, _ in CANDIDATOS_1080P],
            "criterios": CRITERIOS, "moda": estimativa_moda(), "orcamentos": orcamentos()}


def evidencia(ledger_pedidos: list[dict], carregar) -> dict[str, set]:
    """{modelo: modos} em que o modelo ENTREGOU um anúncio real (não simulado) no piloto: a única evidência que
    permite aprovar o modelo para aquele modo. `carregar(vid)` lê o projeto (pode falhar: projeto apagado)."""
    out: dict[str, set] = {}
    for ped in ledger_pedidos:
        if ped["simulado"] or ped["estado"] != "entregue":
            continue
        try:
            v = carregar(ped["video"])
        except Exception:                                  # noqa: BLE001 — projeto apagado: sem evidência
            continue
        mid = (v.get("producao") or {}).get("forcado")
        modo = (v.get("formato") or {}).get("chave") or (v.get("piloto") or {}).get("modo")
        if mid and modo and not (v.get("producao") or {}).get("simulado"):
            out.setdefault(mid, set()).add(modo)
    return out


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
