"""Mensagens de erro claras, em português, para quem cria o vídeo.

Os provedores (e o pacote providers, compartilhado com outros apps) respondem em inglês ou com termos técnicos. Aqui
cada erro vira uma de poucas situações que a pessoa entende e sabe resolver. Mensagens que já estão em português
(escritas pelo próprio app) passam sem mudança. A mensagem original continua nos registros técnicos.
"""
from __future__ import annotations

import re

MENSAGENS = {
    "saldo": "Saldo insuficiente na conta do provedor para esta etapa. Nada foi gerado. Confira o saldo ou escolha "
             "outro modo de qualidade.",
    "limite": "O provedor atingiu o limite de uso agora (cota gratuita ou de pedidos por minuto). Espere alguns "
              "minutos e tente de novo.",
    "chave": "O provedor não aceitou a chave de acesso. Confira a chave em Inteligências artificiais.",
    "conexao": "Não foi possível falar com o provedor (internet ou demora na resposta). Tente de novo: uma cena que "
               "já tinha sido enviada é retomada, sem novo envio.",
    "indisponivel": "O provedor está indisponível agora. Tente mais tarde ou escolha outro modo de qualidade.",
    "imagem": "Este provedor não aceitou a imagem (formato, tamanho ou filtro de segurança). Tente outra foto do "
              "produto ou ajuste o recorte.",
    "geracao": "A geração falhou no provedor. Tente de novo; se repetir, escolha outro modo de qualidade.",
    "arquivo": "Não foi possível ler um dos arquivos (foto, áudio ou vídeo): ele pode estar corrompido ou num formato "
               "não suportado. Envie a foto de novo em JPG ou PNG.",
    "processamento": "O app não conseguiu montar este trecho no computador. Tente de novo; se repetir, reinicie o app.",
}
REGRAS = (  # (padrão no texto, situação) — a primeira que casar vale
    (r"^ffmpeg:.*(invalid data|could not find codec|error opening input|no such file|decod|unsupported)", "arquivo"),
    (r"^ffmpeg:", "processamento"),
    (r"insufficient|balance|not enough credit|out of credit|payment required|top.?up|billing", "saldo"),
    (r"rate.?limit|quota|too many requests|usage limit|resource.?exhausted", "limite"),
    (r"api key|unauthori[sz]ed|forbidden|did not accept this key|refused this key|invalid key|add your api key", "chave"),
    (r"could not reach|timed? ?out|took too long|connection|connect error|network|dns", "conexao"),
    (r"unavailable|overloaded|maintenance|bad gateway|service error|internal server error", "indisponivel"),
    (r"image|picture|reference file|safety filter|blocked|nsfw|moderation|unsupported (file|format)", "imagem"),
    (r"failed|error|no (video|image|audio) was returned|did not (create|return)|returned no", "geracao"),
)
POR_STATUS = {402: "saldo", 429: "limite", 401: "chave", 403: "chave", 502: "indisponivel", 503: "indisponivel",
              504: "conexao"}
# o app escreve em português; os provedores, em inglês. Acento basta; sem acento, palavras que não existem em inglês
# (nunca "no", "do", "a": "No video was returned" é do provedor)
_PORTUGUES = re.compile(r"[ãõçáéíóúâêôà]|\b(nada|tente|cenas?|fotos?|produtos?|saldo|roteiros?|espere|faltam?|gere|"
                        r"envie|escolha|aprove|uma|sem|para|pela|pelo|das|dos|esta|este|seu|sua|voce|montagem|demorou|demais|pedido|"
                        r"servidor|provedor)\b", re.I)
_INGLES = re.compile(r"\b(the|was|is|are|not|could|did|does|failed|error|request|returned|invalid|unknown|please|"
                     r"with|for|this|your|no)\b", re.I)


def situacao(mensagem: str, status: int = 0) -> str:
    """A situação do erro ("saldo", "limite", ...) ou "" se a mensagem já é do app (em português)."""
    texto = str(mensagem or "")
    if _PORTUGUES.search(texto):
        return ""
    for padrao, chave in REGRAS:
        if re.search(padrao, texto, re.I | re.S):      # o stderr do ffmpeg tem várias linhas
            return chave
    # texto desconhecido: só vira "a geração falhou" se for do provedor (em inglês); o resto passa como veio
    return POR_STATUS.get(int(status or 0), "geracao" if _INGLES.search(texto) else "")


ENVIADA = ("O pedido desta cena já tinha sido aceito pelo provedor, então o consumo desse envio pode já ter "
           "acontecido (fica no Consumo quando confirmado). Ao gerar de novo, ela é retomada sem novo envio.")


def amigavel(mensagem: str, status: int = 0) -> str:
    chave = situacao(mensagem, status)
    return MENSAGENS[chave] if chave else str(mensagem or "")


def da_cena(mensagem: str, status: int = 0, enviada: bool = False) -> str:
    """Erro de uma cena de vídeo dizendo o estado real da cobrança: se o provedor já tinha aceitado o pedido, nunca
    sugere que nada foi cobrado."""
    texto = amigavel(mensagem, status)
    return f"{texto} {ENVIADA}" if enviada else texto
