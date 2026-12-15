"""Texto falado: o que vai para a voz (TTS), sem mudar o roteiro, a legenda nem a assinatura da narração aprovada.

Os modelos de voz leem mal o que está escrito para os olhos: "R$ 1.299,90" vira "erre cifrão um ponto dois...",
"500ml" vira "quinhentos eme ele", "16GB" vira letras soltas. Aqui o texto é preparado de forma determinística para
ser dito em português do Brasil: valores em reais por extenso, unidades grudadas no número por extenso, separador de
milhar sem ponto e porcentagem dita. Siglas, marcas e palavras em inglês NÃO são reescritas foneticamente (o modelo
costuma conhecê-las melhor que uma grafia inventada); a pronúncia real só se confirma ouvindo (piloto).
"""
from __future__ import annotations

import re

_UNIDADES = ("", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
             "treze", "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove")
_DEZENAS = ("", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa")
_CENTENAS = ("", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
             "oitocentos", "novecentos")


def _ate_mil(n: int) -> str:
    if n == 100:
        return "cem"
    c, resto = divmod(n, 100)
    partes = [_CENTENAS[c]] if c else []
    if resto:
        if resto < 20:
            partes.append(_UNIDADES[resto])
        else:
            d, u = divmod(resto, 10)
            partes.append(_DEZENAS[d] + (f" e {_UNIDADES[u]}" if u else ""))
    return " e ".join(partes)


def por_extenso(n: int) -> str:
    """Inteiro de 0 a 999.999.999 por extenso (masculino, pt-BR)."""
    if not 0 <= n < 1_000_000_000:
        raise ValueError("fora da faixa")
    if n == 0:
        return "zero"
    milhoes, resto = divmod(n, 1_000_000)
    milhares, unidades = divmod(resto, 1000)
    grupos = []                                          # (valor do grupo, texto)
    if milhoes:
        grupos.append((milhoes, "um milhão" if milhoes == 1 else f"{_ate_mil(milhoes)} milhões"))
    if milhares:
        grupos.append((milhares, "mil" if milhares == 1 else f"{_ate_mil(milhares)} mil"))
    if unidades:
        grupos.append((unidades, _ate_mil(unidades)))
    texto = grupos[0][1]
    for k, (valor, parte) in enumerate(grupos[1:], 1):
        # "mil e cem", "mil e vinte", mas "mil duzentos e noventa e nove": "e" só antes do ÚLTIMO grupo, quando ele
        # é menor que 100 ou uma centena redonda
        ultimo = k == len(grupos) - 1
        texto += " e " if ultimo and (valor < 100 or valor % 100 == 0) else " "
        texto += parte
    return texto


def reais(inteiro: str, centavos: str = "") -> str:
    """'1.299' e '90' → 'mil duzentos e noventa e nove reais e noventa centavos'."""
    r = int(inteiro.replace(".", "") or 0)
    c = int((centavos + "0")[:2]) if centavos else 0
    partes = []
    if r:
        partes.append("um real" if r == 1 else f"{por_extenso(r)}{' de' if r % 1_000_000 == 0 else ''} reais")
    if c:
        partes.append("um centavo" if c == 1 else f"{por_extenso(c)} centavos")
    return " e ".join(partes) or "zero real"


# número grudado (ou não) numa unidade; minúsculas e maiúsculas só onde não há ambiguidade ("5G" é rede, não grama)
_MEDIDAS = {"ml": ("mililitro", "mililitros"), "l": ("litro", "litros"), "L": ("litro", "litros"),
            "kg": ("quilo", "quilos"), "g": ("grama", "gramas"), "cm": ("centímetro", "centímetros"),
            "mm": ("milímetro", "milímetros"), "m": ("metro", "metros"), "GB": ("giga", "gigas"),
            "gb": ("giga", "gigas"), "TB": ("tera", "teras"), "tb": ("tera", "teras"), "MB": ("mega", "megas"),
            "MHz": ("megahertz", "megahertz"), "mhz": ("megahertz", "megahertz"), "GHz": ("gigahertz", "gigahertz"),
            "ghz": ("gigahertz", "gigahertz"), "W": ("watt", "watts"), "w": ("watt", "watts"), "V": ("volt", "volts"),
            "mAh": ("miliampère-hora", "miliampères-hora"), "mah": ("miliampère-hora", "miliampères-hora"),
            "pol": ("polegada", "polegadas")}
_MOEDA = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?(?!\d)")
_MEDIDA = re.compile(r"(?<![\w,.])(\d+(?:,\d+)?)\s?(" + "|".join(sorted(map(re.escape, _MEDIDAS), key=len, reverse=True))
                     + r")(?![\w])")
_PORCENTO = re.compile(r"(\d+(?:,\d+)?)\s?%")
_MILHAR = re.compile(r"(?<![\d,])(\d{1,3}(?:\.\d{3})+)(?![\d,])")
_SIGLA_HIFEN = re.compile(r"\b([A-Z]{2,})-([A-Z0-9])\b")


def _medida(m: re.Match) -> str:
    numero, unidade = m.group(1), m.group(2)
    um, varios = _MEDIDAS[unidade]
    return f"{numero} {um if numero == '1' else varios}"


def preparar(texto: str) -> str:
    """O texto como deve ser DITO. Preserva as quebras de linha (uma por cena: a divisão das cenas depende delas)."""
    linhas = []
    for linha in str(texto or "").split("\n"):
        linha = _MOEDA.sub(lambda m: reais(m.group(1), m.group(2) or ""), linha)
        linha = _MILHAR.sub(lambda m: m.group(1).replace(".", ""), linha)
        linha = _PORCENTO.sub(lambda m: f"{m.group(1)} por cento", linha)
        linha = _MEDIDA.sub(_medida, linha)
        linha = _SIGLA_HIFEN.sub(r"\1 \2", linha)                       # "USB-C" → "USB C"
        linha = re.sub(r"\bn[º°]\s?", "número ", linha)
        linhas.append(re.sub(r"[ \t]+", " ", linha).strip())
    return "\n".join(linhas)
