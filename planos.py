"""Planos experimentais (hipóteses de negócio, NÃO ofertas finais) e a escolha automática da produção de cada plano.

O cliente escolhe um plano; o servidor decide o resto. Cada plano define a franquia de vídeos, a duração do anúncio,
quantos segundos dele são vídeo gerado de verdade por IA (mínimo de 10 s em qualquer plano), a qualidade e o teto
de custo de produção por vídeo. A lista de modelos de cada plano é uma ordem de preferência: entra o primeiro que
está APROVADO para produção (registro.py), com preço conferido e custo previsto dentro do teto do plano.

Nenhuma escolha cai para um modelo mais caro sozinha: se nenhum modelo aprovado couber no teto, o pedido é recusado
antes de qualquer gasto, com uma mensagem simples, e o projeto do cliente fica guardado.

Os valores podem ser editados no laboratório (ficam no banco financeiro, chave "planos")."""
from __future__ import annotations

import copy
import json
from decimal import Decimal
from typing import Optional

import financeiro
import registro

D = Decimal
MIN_GENERATIVO_S = 10                     # nenhum plano entrega menos que isto de vídeo gerado por IA

PADRAO: dict[str, dict] = {
    "essencial": {
        "id": "essencial", "nome": "Essencial", "preco_centavos": 5990, "videos_mes": 60, "duracao_s": 15,
        "min_generativo_s": 10, "qualidade": "Boa", "resolucao_alvo": "480p",
        "video_modelos": ["fal-ai/longcat-video/distilled/image-to-video/480p", "tbc/mischief-1/image-to-video@480p"],
        "voz_modelo": "elevenlabs/tts/eleven-v4-turbo", "orcamento_video_usd": "0.25",
        "descricao": "Anúncios de 15 segundos com pelo menos 10 segundos de vídeo criado por IA."},
    "pro": {
        "id": "pro", "nome": "Pro", "preco_centavos": 9990, "videos_mes": 60, "duracao_s": 20,
        "min_generativo_s": 15, "qualidade": "Aprimorada", "resolucao_alvo": "720p",
        "video_modelos": ["fal-ai/longcat-video/distilled/image-to-video/720p", "tbc/mischief-1/image-to-video"],
        "voz_modelo": "elevenlabs/tts/eleven-v4-turbo", "orcamento_video_usd": "0.45",
        "descricao": "Anúncios de 20 segundos, 15 segundos de vídeo de IA em 720p nativo."},
    "premium": {
        "id": "premium", "nome": "Premium", "preco_centavos": 14990, "videos_mes": 60, "duracao_s": 25,
        "min_generativo_s": 20, "qualidade": "Superior", "resolucao_alvo": "720p",
        "video_modelos": ["fal-ai/longcat-video/distilled/image-to-video/720p",
                          "fal-ai/wan/v2.2-a14b/image-to-video/turbo", "tbc/mischief-1/image-to-video"],
        "voz_modelo": "elevenlabs/tts/eleven-v4", "orcamento_video_usd": "0.80",
        "descricao": "Anúncios de 25 segundos, 20 segundos de vídeo de IA em 720p e voz mais expressiva."},
}
INCLUI = ["Narração natural em português", "Biblioteca de vozes com prévia", "Legendas automáticas",
          "Vídeo vertical Full HD (1080×1920)", "Legenda do post e hashtags prontas"]
CENAS_POR_DURACAO = {15: 3, 20: 4, 25: 5, 30: 5, 45: 7}


def _validar(p: dict) -> dict:
    """Plano coerente ou ValueError: mínimo de 10 s gerados, duração que comporta o mínimo, modelos conhecidos."""
    p = copy.deepcopy(p)
    for campo in ("preco_centavos", "videos_mes", "duracao_s", "min_generativo_s"):
        p[campo] = int(p[campo])
        if p[campo] < 0:
            raise ValueError(f"{campo} negativo")
    if p["min_generativo_s"] < MIN_GENERATIVO_S:
        raise ValueError(f"todo plano precisa de pelo menos {MIN_GENERATIVO_S} s de vídeo gerado por IA")
    if p["duracao_s"] not in CENAS_POR_DURACAO or p["min_generativo_s"] > p["duracao_s"]:
        raise ValueError("duração do anúncio inválida para o mínimo gerado")
    if not p["video_modelos"] or any(m not in registro.VIDEO for m in p["video_modelos"]):
        raise ValueError("modelo de vídeo desconhecido")
    if p["voz_modelo"] not in registro.VOZ:
        raise ValueError("modelo de voz desconhecido")
    p["orcamento_video_usd"] = str(D(str(p["orcamento_video_usd"])))
    p["orcamento_video_micro"] = financeiro.usd_micro(p["orcamento_video_usd"])
    return p


def todos() -> dict[str, dict]:
    try:
        salvos = json.loads(financeiro.config("planos", "{}"))
    except ValueError:
        salvos = {}
    out = {}
    for pid, base in PADRAO.items():
        try:
            out[pid] = _validar({**base, **(salvos.get(pid) or {}), "id": pid})
        except (ValueError, TypeError, KeyError, ArithmeticError):
            out[pid] = _validar(base)
    return out


def plano(pid: str) -> Optional[dict]:
    return todos().get(pid)


def salvar(pid: str, mudancas: dict) -> dict:
    if pid not in PADRAO:
        raise ValueError("plano desconhecido")
    permitidos = {"nome", "preco_centavos", "videos_mes", "duracao_s", "min_generativo_s", "qualidade",
                  "resolucao_alvo", "video_modelos", "voz_modelo", "orcamento_video_usd", "descricao"}
    atual = todos()[pid]
    novo = _validar({**atual, **{k: v for k, v in mudancas.items() if k in permitidos}})
    try:
        salvos = json.loads(financeiro.config("planos", "{}"))
    except ValueError:
        salvos = {}
    salvos[pid] = {k: novo[k] for k in permitidos}
    financeiro.definir("planos", json.dumps(salvos, ensure_ascii=False))
    return novo


def para_cliente(p: dict) -> dict:
    """O que o cliente vê de um plano: nada de modelo, provedor, custo interno nem teto de produção."""
    return {"id": p["id"], "nome": p["nome"], "preco": financeiro.centavos_em_brl(p["preco_centavos"]),
            "videos_mes": p["videos_mes"], "duracao_s": p["duracao_s"], "min_generativo_s": p["min_generativo_s"],
            "qualidade": p["qualidade"], "descricao": p["descricao"], "inclui": INCLUI, "experimental": True}


# ── produção: quantas cenas, quanto de IA, qual modelo ────────────────────────────────────
def cenas(p: dict) -> int:
    return CENAS_POR_DURACAO[p["duracao_s"]]


def caracteres_previstos(p: dict) -> int:
    """Fala de um anúncio (≈16 caracteres por segundo, com folga) mais as marcações de ritmo."""
    return int(p["duracao_s"] * 16 * 1.15) + 20


def custo_previsto(p: dict, modelo_video: str, modelo_voz: Optional[str] = None,
                   texto_usd: str = "0") -> dict:
    """Teto do custo de UM anúncio deste plano com este modelo: todas as cenas em IA, cada uma cobrindo a cena
    inteira (é o pior caso antes de saber as pausas da narração), mais a voz e o texto."""
    n = cenas(p)
    por_cena = p["duracao_s"] / n + 0.6                  # cenas reais variam; folga para a maior
    video = registro.custo_clipe(modelo_video, por_cena)["usd"] * n
    if registro.cobertura(modelo_video, por_cena - 1.2) * n < p["min_generativo_s"]:
        video = D("Infinity")                            # o modelo não consegue cobrir o mínimo gerado do plano
    voz = registro.custo_voz(modelo_voz or p["voz_modelo"], caracteres_previstos(p))
    total = video + voz + D(str(texto_usd))
    micro = financeiro.usd_micro(total, para_cima=True) if total.is_finite() else 10 ** 15
    return {"video_usd": video, "voz_usd": voz, "texto_usd": D(str(texto_usd)), "total_usd": total,
            "total_micro": micro}


def escolher_modelo(p: dict, aprovados: set, prontos: Optional[set] = None) -> tuple[Optional[str], str]:
    """(modelo, motivo): o primeiro da lista do plano que está aprovado (e pronto, se informado) e cujo teto de custo
    cabe no orçamento por vídeo. Nunca troca por um modelo fora da lista nem mais caro que o teto."""
    motivos = []
    for mid in p["video_modelos"]:
        if mid not in aprovados:
            motivos.append(f"{registro.VIDEO[mid]['nome']}: não aprovado")
            continue
        if prontos is not None and mid not in prontos:
            motivos.append(f"{registro.VIDEO[mid]['nome']}: não está pronto (chave, preço, saldo ou licença)")
            continue
        custo = custo_previsto(p, mid)
        if custo["total_micro"] > p["orcamento_video_micro"]:
            motivos.append(f"{registro.VIDEO[mid]['nome']}: custo previsto US$ {custo['total_usd']:.4f} acima do teto "
                           f"do plano (US$ {p['orcamento_video_usd']})")
            continue
        return mid, ""
    return None, "; ".join(motivos) or "nenhum modelo na lista do plano"
