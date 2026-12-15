"""Registro dos modelos de vídeo e de voz que o serviço pode usar, com o que foi conferido de cada um.

Cada modelo tem dados de pesquisa (fonte pública, com data) e um estado em oito etapas que nunca se confundem:
  configurado → chave autenticada → modelo disponível → preço conferido → uso comercial permitido →
  conta com saldo → testado de verdade → aprovado pelo dono para produção comercial.
Só um modelo "aprovado" entra na produção automática dos planos. Aparecer no catálogo do provedor não basta.

Preços: os valores abaixo vieram da página pública de cada modelo no fal (campo publicEndpointBilling) e da API
pública de modelos (estado, licença e esquema), conferidos em CONFERIDO com docs/pesquisa/precos_fal.py. São preços
de tabela; nenhum é promocional. Um preço com mais de VALIDADE_PRECO_DIAS dias deixa de valer para produção até
ser conferido de novo (falha fechada).

Custo de um clipe: calculado pela regra de cobrança de cada modelo (por segundo gerado, por vídeo, por clipe de
duração fixa, base + segundo extra, megapixel), sempre com as durações que o modelo aceita de fato. O que o modelo
gera a mais do que a cena usa é descartado, mas é cobrado, e entra na conta.
"""
from __future__ import annotations

import json
import os
import time
from decimal import ROUND_CEILING, Decimal
from typing import Optional

CONFERIDO = "2026-12-14"
VALIDADE_PRECO_DIAS = 30
FONTE = "página pública do modelo no fal.ai (publicEndpointBilling) e API pública de modelos; sem chave e sem geração"

D = Decimal

# ── vídeo ─────────────────────────────────────────────────────────────────────────────────
# cobranca.tipo:
#   segundo     preço × segundos gerados (duração escolhida entre as aceitas);
#   quadros     preço × (quadros ÷ fps de cobrança): a duração é livre em quadros (LongCat);
#   video       preço fixo por vídeo de duração fixa ("segundos");
#   clipes      preço por clipe de cada duração aceita;
#   base_extra  preço da duração-base + preço por segundo além dela;
#   megapixel   preço × megapixels gerados (largura × altura × quadros), arredondado para cima.
VIDEO: dict[str, dict] = {
    "fal-ai/longcat-video/distilled/image-to-video/480p": {
        "nome": "LongCat Video Distilled 480p", "criador": "Meituan",
        "cobranca": {"tipo": "quadros", "preco": "0.005", "fps": 15, "min_quadros": 17, "max_quadros": 961},
        "unidade": "segundo gerado (contado a 15 quadros/s)", "resolucao": "480p", "max_s": 64.0,
        "vertical": "segue a imagem de entrada (o app envia 720×1280)", "referencia": "imagem inicial",
        "notas": "Duração livre em quadros: cobra só o que a cena usa. Modelo de vídeos longos, destilado (rápido).",
        "limites": "Fidelidade do produto, mãos e logotipo não testadas. 480p nativo: a exportação 1080×1920 é ampliada."},
    "fal-ai/longcat-video/distilled/image-to-video/720p": {
        "nome": "LongCat Video Distilled 720p", "criador": "Meituan",
        "cobranca": {"tipo": "quadros", "preco": "0.01", "fps": 30, "min_quadros": 17, "max_quadros": 961},
        "unidade": "segundo gerado (contado a 30 quadros/s)", "resolucao": "720p", "max_s": 32.0,
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "A mesma família em 720p/30 qps: dobra o preço, metade da duração máxima por pedido.",
        "limites": "Fidelidade não testada."},
    "tbc/mischief-1/image-to-video": {
        "nome": "Mischief 1 (720p)", "criador": "TBC",
        "cobranca": {"tipo": "segundo", "preco": "0.01", "duracoes": [3, 5]},
        "unidade": "segundo gerado (720p)", "resolucao": "720p", "max_s": 5.0,
        "parametros": {"resolution": "720p"},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "US$ 0,005/s em 480p e US$ 0,01/s em 720p. Só clipes de 3 ou 5 s: cena de 4 s paga 5 s.",
        "limites": "Modelo novo (anunciado como 5× mais rápido); sem histórico de qualidade com produtos."},
    "tbc/mischief-1/image-to-video@480p": {
        "nome": "Mischief 1 (480p)", "criador": "TBC", "endpoint": "tbc/mischief-1/image-to-video",
        "cobranca": {"tipo": "segundo", "preco": "0.005", "duracoes": [3, 5]},
        "unidade": "segundo gerado (480p)", "resolucao": "480p", "max_s": 5.0, "parametros": {"resolution": "480p"},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "O mesmo endpoint, pedido em 480p.", "limites": "Como o de 720p, com metade da resolução."},
    "fal-ai/wan/v2.2-a14b/image-to-video/turbo": {
        "nome": "Wan 2.2 A14B Turbo (720p)", "criador": "Alibaba",
        "cobranca": {"tipo": "video", "preco": "0.10", "segundos": 5.0},
        "unidade": "vídeo (720p, duração fixa)", "resolucao": "720p", "max_s": 5.0,
        "parametros": {"resolution": "720p", "aspect_ratio": "9:16"},
        "vertical": "sim (aspect_ratio 9:16)", "referencia": "imagem inicial e, opcional, imagem final",
        "notas": "Preço por vídeo (US$ 0,05 em 480p, 0,075 em 580p, 0,10 em 720p). O esquema não expõe duração "
                 "nem quadros: o app não consegue montar o pedido (fora dos planos). O fal marca aposentadoria em "
                 "2027-01-04.",
        "limites": "Incompatível com o app (sem duração no esquema); aposentadoria anunciada."},
    "fal-ai/minimax/hailuo-02-fast/image-to-video": {
        "nome": "Hailuo 02 Fast (512p)", "criador": "MiniMax",
        "cobranca": {"tipo": "segundo", "preco": "0.017", "duracoes": [6, 10]},
        "unidade": "segundo gerado (512p, estimado pelo fal)", "resolucao": "512p", "max_s": 10.0,
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "O fal diz “estimated pricing”. Só 6 ou 10 s: cena de 5 s paga 6 s.",
        "limites": "512p nativo; preço marcado como estimado pelo próprio provedor."},
    "fal-ai/ltx-2.3-22b/distilled/image-to-video": {
        "nome": "LTX 2.3 22B Distilled", "criador": "Lightricks",
        "cobranca": {"tipo": "megapixel", "preco": "0.001205", "largura": 720, "altura": 1280, "fps": 24,
                     "min_quadros": 9, "max_quadros": 481},
        "unidade": "megapixel gerado (largura × altura × quadros)", "resolucao": "720p", "max_s": 20.0,
        "parametros": {"generate_audio": False},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial e final",
        "notas": "Em 720×1280 a 24 qps: cerca de US$ 0,027 por segundo. Gera áudio por padrão (o app desliga).",
        "limites": "Acima da faixa econômica; qualidade com produto não testada."},
    "wan/v2.6/image-to-video/flash": {
        "nome": "Wan 2.6 Flash (720p)", "criador": "Alibaba",
        "cobranca": {"tipo": "segundo", "preco": "0.05", "duracoes": [5, 10, 15]},
        "unidade": "segundo gerado (720p)", "resolucao": "720p", "max_s": 15.0,
        "parametros": {"resolution": "720p", "generate_audio": False},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "Intermediário: 5× o preço do LongCat 720p.", "limites": "Durações 5, 10 ou 15 s."},
    "fal-ai/kling-video/v2.5-turbo/standard/image-to-video": {
        "nome": "Kling 2.5 Turbo Standard", "criador": "Kuaishou",
        "cobranca": {"tipo": "base_extra", "preco": "0.21", "base_s": 5, "extra": "0.042", "duracoes": [5, 10]},
        "unidade": "US$ 0,21 por 5 s + US$ 0,042 por segundo extra", "resolucao": "720p", "max_s": 10.0,
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "Movimento costuma ser o ponto forte da família Kling.", "limites": "Só 5 ou 10 s."},
    "minimax/h3/image-to-video": {
        "nome": "MiniMax H3 (480p)", "criador": "MiniMax",
        "cobranca": {"tipo": "segundo", "preco": "0.05", "duracoes": list(range(5, 16))},
        "unidade": "segundo gerado (480p)", "resolucao": "480p", "max_s": 15.0, "parametros": {"resolution": "480P"},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial e final",
        "notas": "O mesmo modelo do experimento A/B (lá pela Magic Hour, licença pessoal). No fal: licença comercial.",
        "limites": "Mínimo de 5 s por clipe; no A/B quase não houve movimento e o logotipo mudou de tom."},
    "kling/v4/flash/image-to-video": {
        "nome": "Kling 4.0 Flash (720p)", "criador": "Kuaishou",
        "cobranca": {"tipo": "segundo", "preco": "0.094", "duracoes": list(range(3, 21))},
        "unidade": "segundo gerado (720p)", "resolucao": "720p", "max_s": 20.0,
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "Premium de referência.", "limites": "Quase 10× o LongCat 720p."},
    # ── candidatos 1080p nativos e complementares (pesquisa de 2026-12-15; nenhum testado, nenhum aprovado) ──
    "fal-ai/ltx-2.3/image-to-video/fast": {
        "nome": "LTX 2.3 Fast (1080p)", "criador": "Lightricks",
        "cobranca": {"tipo": "segundo", "preco": "0.06", "duracoes": [6, 8, 10, 12, 14, 16, 18, 20]},
        "unidade": "segundo gerado (1080p)", "resolucao": "1080p", "max_s": 20.0,
        "parametros": {"resolution": "1080p", "generate_audio": False},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "O 1080p nativo mais barato do fal na pesquisa (US$ 0,06/s; 1440p 0,12; 2160p 0,24). Mínimo de 6 s "
                 "por clipe.", "limites": "Quase 5× a meta do Premium por segundo; fidelidade não testada."},
    "runware/prunaai:p-video@720p": {
        "nome": "Pruna P-Video (720p, Runware)", "criador": "Pruna AI", "provedor": "runware",
        "endpoint": "prunaai:p-video@0",
        "cobranca": {"tipo": "segundo", "preco": "0.02", "duracoes": list(range(1, 11))},
        "unidade": "segundo gerado (720p, modo padrão)", "resolucao": "720p", "max_s": 10.0,
        "parametros": {"resolution": "720p", "fps": 24},
        "vertical": "segue a imagem de entrada (720×1280)", "referencia": "imagem inicial (frameImages)",
        "notas": "Runware: US$ 0,02/s (padrão) e 0,005/s (rascunho). Duração livre de 1 a 10 s inteiros.",
        "limites": "Integração de vídeo da Runware não ligada à produção; a Runware exige fatura paga para vídeo."},
    "runware/prunaai:p-video@1080p": {
        "nome": "Pruna P-Video (1080p, Runware)", "criador": "Pruna AI", "provedor": "runware",
        "endpoint": "prunaai:p-video@0",
        "cobranca": {"tipo": "segundo", "preco": "0.04", "duracoes": list(range(1, 11))},
        "unidade": "segundo gerado (1080p, modo padrão)", "resolucao": "1080p", "max_s": 10.0,
        "parametros": {"resolution": "1080p", "fps": 24},
        "vertical": "segue a imagem de entrada (1080×1920)", "referencia": "imagem inicial (frameImages)",
        "notas": "1080p nativo mais barato da pesquisa em modo padrão (US$ 0,04/s).",
        "limites": "Ainda 2× a meta por segundo do Premium; qualidade não testada."},
    "runware/prunaai:p-video@1080p-rascunho": {
        "nome": "Pruna P-Video (1080p rascunho, Runware)", "criador": "Pruna AI", "provedor": "runware",
        "endpoint": "prunaai:p-video@0", "rascunho": True,
        "cobranca": {"tipo": "segundo", "preco": "0.01", "duracoes": list(range(1, 11))},
        "unidade": "segundo gerado (modo rascunho)", "resolucao": "1080p", "max_s": 10.0,
        "parametros": {"resolution": "1080p", "fps": 24, "settings": {"draft": True}},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial (frameImages)",
        "notas": "O único 1080p dentro da meta do Premium (US$ 0,01/s), mas o próprio esquema descreve o rascunho como "
                 "“prévia em resolução menor”: não conta como 1080p nativo.",
        "limites": "Rascunho: fora dos planos (nunca vendido como Full HD nativo)."},
    "runware/alibaba:wan@2.6-flash@1080p": {
        "nome": "Wan 2.6 Flash (1080p sem áudio, Runware)", "criador": "Alibaba", "provedor": "runware",
        "endpoint": "alibaba:wan@2.6-flash",
        "cobranca": {"tipo": "segundo", "preco": "0.0375", "duracoes": [5, 10, 15]},
        "unidade": "segundo gerado (1080p, sem áudio)", "resolucao": "1080p", "max_s": 15.0,
        "parametros": {"resolution": "1080p"},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "Metade do preço do mesmo modelo no fal (US$ 0,075/s) porque a Runware cobra sem áudio à parte. "
                 "Durações supostas iguais às do fal (5/10/15 s): conferir.",
        "limites": "2× a meta por segundo do Premium; qualidade não testada."},
    "runware/minimax:4@2@1080p": {
        "nome": "Hailuo 2.3 Fast (1080p, Runware)", "criador": "MiniMax", "provedor": "runware",
        "endpoint": "minimax:4@2",
        "cobranca": {"tipo": "segundo", "preco": "0.055", "duracoes": [6, 10]},
        "unidade": "segundo gerado (1080p)", "resolucao": "1080p", "max_s": 10.0,
        "parametros": {"resolution": "1080p"},
        "vertical": "segue a imagem de entrada", "referencia": "imagem inicial",
        "notas": "768p a US$ 0,0317/s; 1080p a 0,055/s. Só 6 ou 10 s.", "limites": "Acima da meta do Premium."},
}
# Modelos vistos só na pesquisa (catálogo público), fora da produção: o app ainda não monta o pedido de vídeo da
# Runware. Ficam no catálogo do laboratório para comparar preço e para o piloto.
PROVEDORES = {"fal": ("fal.ai", "FAL_KEY"), "runware": ("Runware", "RUNWARE_API_KEY")}

# ── voz (ElevenLabs pelo fal) ─────────────────────────────────────────────────────────────
# primeiro quadro POV (pipeline B, docs/POV.md): edição de imagem com várias referências. Preço da página pública do fal,
# conferido em 2026-12-14 (docs/pesquisa/imagens_fal.json). "megapixel": US$ por MP de entrada E de saída; a entrada é
# reduzida a 1 MP por imagem e a saída 720×1280 (0,92 MP) conta como 1 MP inteiro (estimativa pelo teto).
QUADRO: dict[str, dict] = {
    "fal-ai/flux-2/flash/edit": {
        "nome": "FLUX.2 Flash Edit", "criador": "Black Forest Labs", "endpoint": "fal-ai/flux-2/flash/edit",
        "cobranca": {"tipo": "megapixel", "preco": "0.005"}, "referencias_max": 4, "licenca": "commercial",
        "notas": "Mais barato com várias referências (image_urls): ~US$ 0,010 com 1 referência, ~US$ 0,020 com 3."},
    "bytedance/seedream/v5/flash/edit": {
        "nome": "Seedream 5 Flash Edit", "criador": "ByteDance", "endpoint": "bytedance/seedream/v5/flash/edit",
        "cobranca": {"tipo": "imagem", "preco": "0.027"}, "referencias_max": 4, "licenca": "commercial",
        "notas": "Preço fixo por imagem; alternativa se o FLUX.2 Flash mudar o produto no piloto."},
}


def custo_quadro(mid: str, referencias: int = 1) -> Decimal:
    """Teto do custo de UM primeiro quadro com `referencias` imagens de entrada."""
    c = QUADRO[mid]["cobranca"]
    if c["tipo"] == "imagem":
        return D(c["preco"])
    return (D(c["preco"]) * (max(1, int(referencias)) + 1)).quantize(D("0.000001"))


VOZ: dict[str, dict] = {
    "elevenlabs/tts/eleven-v4-turbo": {"nome": "Eleven v4 Turbo", "preco": "0.04", "unidade": "mil caracteres",
                                       "notas": "Mais barato da família; marcas de áudio ([excited]) e IPA."},
    "fal-ai/elevenlabs/tts/turbo-v2.5": {"nome": "Turbo v2.5", "preco": "0.05", "unidade": "mil caracteres",
                                         "notas": "Aceita velocidade (0,7–1,2) e texto anterior/seguinte."},
    "elevenlabs/tts/eleven-v4": {"nome": "Eleven v4", "preco": "0.08", "unidade": "mil caracteres",
                                 "notas": "Mais expressivo que o Turbo."},
    "fal-ai/elevenlabs/tts/multilingual-v2": {"nome": "Multilingual v2", "preco": "0.10", "unidade": "mil caracteres",
                                              "notas": "O mais antigo; referência de pronúncia em português."},
    "fal-ai/elevenlabs/tts/eleven-v3": {"nome": "Eleven v3", "preco": "0.10", "unidade": "mil caracteres",
                                        "notas": "A página do fal diz “Commercial use rights included”."},
}
VOZ_PADRAO = "elevenlabs/tts/eleven-v4-turbo"


# ── custo ─────────────────────────────────────────────────────────────────────────────────
def _ceil(x: Decimal) -> int:
    return int(x.to_integral_value(rounding=ROUND_CEILING))


def endpoint(mid: str) -> str:
    return VIDEO[mid].get("endpoint") or mid


def provedor(mid: str) -> str:
    return VIDEO[mid].get("provedor") or "fal"


def nativo(mid: str) -> bool:
    """Gera de verdade na resolução anunciada (o modo rascunho é uma prévia em resolução menor)."""
    return not VIDEO[mid].get("rascunho")


def custo_clipe(mid: str, segundos: float) -> dict:
    """UM clipe para uma cena de `segundos`: {cobrado_s, entregue_s, usd (Decimal)}. A montagem usa um clipe por cena
    (até 15% mais lento); se a cena passa da duração máxima do modelo, o resto dela é foto e não conta como vídeo
    gerado. O que o modelo entrega a mais do que a cena usa é descartado, mas é cobrado."""
    m = VIDEO[mid]
    c = m["cobranca"]
    por = min(D(str(max(0.5, float(segundos)))), D(str(m["max_s"])))
    tipo = c["tipo"]
    if tipo == "quadros":
        quadros = min(c["max_quadros"], max(c["min_quadros"], _ceil(por * c["fps"])))
        entregue = D(quadros) / c["fps"]
        usd = D(c["preco"]) * entregue
    elif tipo == "megapixel":
        quadros = min(c["max_quadros"], max(c["min_quadros"], _ceil(por * c["fps"])))
        entregue = D(quadros) / c["fps"]
        usd = D(c["preco"]) * _ceil(D(c["largura"] * c["altura"] * quadros) / D(1_000_000))
    elif tipo == "video":
        entregue = D(str(c["segundos"]))
        usd = D(c["preco"])
    else:
        ds = sorted(c["duracoes"])
        escolhida = next((d for d in ds if D(d) >= por - D("0.25")), ds[-1])
        entregue = D(escolhida)
        if tipo == "segundo":
            usd = D(c["preco"]) * entregue
        elif tipo == "base_extra":
            usd = D(c["preco"]) + D(c["extra"]) * max(D(0), entregue - c["base_s"])
        elif tipo == "clipes":
            usd = D(c["precos"][str(escolhida)])
        else:
            raise ValueError(f"cobrança desconhecida: {tipo}")
    return {"entregue_s": float(entregue), "cobrado_s": float(entregue), "usd": usd.quantize(D("0.000001"))}


def cobertura(mid: str, cena_s: float) -> float:
    """Segundos da cena cobertos por vídeo gerado: o clipe entregue, até 15% mais lento, nunca mais que a cena."""
    return min(float(cena_s), custo_clipe(mid, cena_s)["entregue_s"] * 1.15)


def custo_voz(mid: str, caracteres: int) -> Decimal:
    return (D(VOZ[mid]["preco"]) * D(max(1, int(caracteres))) / 1000).quantize(D("0.000001"))


def custo_por_segundo(mid: str) -> Decimal:
    """Preço efetivo por segundo de um clipe de 5 s (para comparar modelos de regras diferentes)."""
    r = custo_clipe(mid, 5)
    return (r["usd"] / D(str(r["entregue_s"]))).quantize(D("0.0001"))


# ── estado de cada modelo (as oito etapas) ────────────────────────────────────────────────
ETAPAS = ("configurado", "autenticado", "disponivel", "preco_conferido", "uso_comercial", "com_saldo", "testado",
          "aprovado")
ROTULOS = {"configurado": "Configurado", "autenticado": "Chave autenticada", "disponivel": "Modelo disponível",
           "preco_conferido": "Preço conferido", "uso_comercial": "Uso comercial permitido",
           "com_saldo": "Conta com saldo", "testado": "Testado de verdade", "aprovado": "Aprovado para produção"}


def preco_recente(conferido: str = CONFERIDO, agora: Optional[float] = None) -> bool:
    try:
        quando = time.mktime(time.strptime(conferido, "%Y-%m-%d"))
    except ValueError:
        return False
    return (agora or time.time()) - quando <= VALIDADE_PRECO_DIAS * 86400


def estado(mid: str, ver: dict, aprovados: set, testados: set, saldo: Optional[dict], chave_ok: Optional[bool],
           agora: Optional[float] = None) -> dict:
    """As oito etapas de um modelo de vídeo, cada uma com motivo. `ver` é a verificação ao vivo do catálogo do fal
    (ou {}), `saldo` o último saldo lido da conta (ou None: desconhecido, nunca inventado)."""
    vivo = (ver or {}).get(endpoint(mid)) or {}
    nome_prov, var = PROVEDORES[provedor(mid)]
    tem_chave = bool(os.environ.get(var))
    if provedor(mid) != "fal":                       # a chave do fal não diz nada sobre outra conta
        chave_ok, saldo = None, None
    e = {
        "configurado": (tem_chave, f"{var} no servidor" if tem_chave else f"falta {var} no servidor"),
        "autenticado": (chave_ok is True, "chave aceita pelo fal" if chave_ok else
                        "chave recusada" if chave_ok is False else "chave ainda não testada"),
        "disponivel": (vivo.get("estado") in ("active", "live"),
                       f"estado em {nome_prov}: {vivo.get('estado') or 'não verificado'}"),
        "preco_conferido": (preco_recente(agora=agora), f"tabela pública de {CONFERIDO}" if preco_recente(agora=agora)
                            else f"preço de {CONFERIDO} passou de {VALIDADE_PRECO_DIAS} dias: confira de novo"),
        "uso_comercial": (vivo.get("licenca") == "commercial",
                          f"licença em {nome_prov}: {vivo.get('licenca') or 'não verificada'}"),
        "com_saldo": (bool(saldo) and D(str(saldo.get("valor") or 0)) > 0,
                      f"saldo lido: US$ {saldo['valor']}" if saldo else "saldo desconhecido (não lido)"),
        "testado": (mid in testados, "geração real registrada" if mid in testados else "nunca gerado de verdade"),
        "aprovado": (mid in aprovados, "aprovado pelo dono no laboratório" if mid in aprovados else
                     "não aprovado para produção comercial"),
    }
    out = {k: {"ok": bool(v[0]), "motivo": v[1]} for k, v in e.items()}
    out["pronto_para_producao"] = all(x["ok"] for x in out.values() if isinstance(x, dict))
    return out


def carregar_verificacao(caminho) -> dict:
    """{endpoint: {estado, licenca}} a partir de docs/pesquisa/fal_candidatos.json (pesquisa só de leitura)."""
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: {"estado": v.get("estado"), "licenca": v.get("licenca"), "em": dados.get("conferido_em")}
            for k, v in (dados.get("modelos") or {}).items()}


def resumo_video(mid: str) -> dict:
    m = VIDEO[mid]
    r10 = custo_clipe(mid, min(10, m["max_s"]))
    return {"id": mid, "endpoint": endpoint(mid), "nome": m["nome"], "criador": m["criador"],
            "provedor": PROVEDORES[provedor(mid)][0], "nativo": nativo(mid),
            "unidade": m["unidade"], "preco": m["cobranca"]["preco"], "resolucao": m["resolucao"], "max_s": m["max_s"],
            "duracoes": m["cobranca"].get("duracoes") or ("livre (quadros)" if m["cobranca"]["tipo"] in
                                                           ("quadros", "megapixel") else f"{m['cobranca'].get('segundos')} s fixos"),
            "por_segundo": str(custo_por_segundo(mid)), "custo_clipe": str(r10["usd"]),
            "cobrado_clipe_s": r10["cobrado_s"], "vertical": m["vertical"], "referencia": m["referencia"],
            "notas": m["notas"], "limites": m["limites"], "conferido": CONFERIDO, "fonte": FONTE,
            "marca_dagua": "o fal não anuncia marca d'água nestes endpoints; conferir no piloto",
            "latencia": "não medida (sem geração real)", "faixa_economica": custo_por_segundo(mid) <= D("0.02")}
