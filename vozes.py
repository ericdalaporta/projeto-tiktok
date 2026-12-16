"""Biblioteca de vozes do cliente: nomes amigáveis, descrição de estilo e uma prévia guardada de cada voz.

- As vozes comerciais são vozes prontas (premade) da ElevenLabs, chamadas pelo fal (o parâmetro "voice" aceita estes
  nomes; conferido no esquema público em registro.CONFERIDO). São vozes de origem inglesa que falam português pelos
  modelos multilíngues: a pronúncia em português do Brasil NÃO foi validada. Cada uma começa "pendente de validação".
- As vozes Gemini ficam como alternativa de desenvolvimento (cota gratuita declarada), só com autorização explícita
  no laboratório.
- Prévia: a mesma frase para todas, gerada uma única vez e guardada em DATA_DIR/vozes. Tocar a prévia nunca chama
  provedor nenhum. Gerar uma prévia paga só acontece com confirmação e orçamento real definido pelo dono (teto mensal
  zero = recusado). Prévias de teste (arquivos locais de demonstração) são marcadas como tal em todo lugar.
- O cliente só vê vozes que o dono deixou visíveis E que têm prévia. A produção real só usa voz aprovada (prévia
  real ouvida e aprovada no laboratório). Escolhida a voz, ela nunca é trocada por outra sem aviso.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Optional

import financeiro
import library
import registro

FRASE = "Olha só esse detalhe! É o tipo de produto que chama atenção logo de primeira."
ORIGEM_META = ("nomes das vozes prontas listados no esquema público do fal para os endpoints ElevenLabs; estilos pela "
               "descrição pública da ElevenLabs (sotaque original em inglês)")

# id → nome para o cliente, descrição, gênero, estilo; provedor, nome da voz no provedor, modelo
VOZES: dict[str, dict] = {
    "julia": {"nome": "Júlia", "descricao": "Jovem e descontraída, como quem grava no celular.", "genero": "feminina",
              "estilo": "jovem e casual", "provedor": "elevenlabs", "voz": "Jessica"},
    "lara": {"nome": "Lara", "descricao": "Animada e cheia de energia.", "genero": "feminina", "estilo": "enérgica",
             "provedor": "elevenlabs", "voz": "Laura"},
    "sara": {"nome": "Sara", "descricao": "Suave e natural, sem exagero.", "genero": "feminina",
             "estilo": "suave e natural", "provedor": "elevenlabs", "voz": "Sarah"},
    "mariana": {"nome": "Mariana", "descricao": "Conversa amigável, tom acolhedor.", "genero": "feminina",
                "estilo": "conversa", "provedor": "elevenlabs", "voz": "Matilda"},
    "alice": {"nome": "Alice", "descricao": "Profissional e confiante.", "genero": "feminina", "estilo": "profissional",
              "provedor": "elevenlabs", "voz": "Alice"},
    "aline": {"nome": "Aline", "descricao": "Expressiva e persuasiva.", "genero": "feminina", "estilo": "persuasiva",
              "provedor": "elevenlabs", "voz": "Aria"},
    "gui": {"nome": "Gui", "descricao": "Jeito de influenciador, próximo de quem assiste.", "genero": "masculina",
            "estilo": "influenciador", "provedor": "elevenlabs", "voz": "Will"},
    "cris": {"nome": "Cris", "descricao": "Casual, como uma conversa entre amigos.", "genero": "masculina",
             "estilo": "conversa", "provedor": "elevenlabs", "voz": "Chris"},
    "leo": {"nome": "Léo", "descricao": "Jovem e enérgico.", "genero": "masculina", "estilo": "enérgica",
            "provedor": "elevenlabs", "voz": "Liam"},
    "bruno": {"nome": "Bruno", "descricao": "Grave e envolvente.", "genero": "masculina", "estilo": "grave e envolvente",
              "provedor": "elevenlabs", "voz": "Brian"},
    "eduardo": {"nome": "Eduardo", "descricao": "Suave e persuasivo.", "genero": "masculina", "estilo": "persuasiva",
                "provedor": "elevenlabs", "voz": "Eric"},
    "daniel": {"nome": "Daniel", "descricao": "Profissional, de quem explica com clareza.", "genero": "masculina",
               "estilo": "profissional", "provedor": "elevenlabs", "voz": "Daniel"},
    # as outras vozes prontas que o esquema público do fal lista para os endpoints ElevenLabs (2026-12-15)
    "rogerio": {"nome": "Rogério", "descricao": "Confiante e direto, bom para oferta.", "genero": "masculina",
                "estilo": "confiante", "provedor": "elevenlabs", "voz": "Roger"},
    "carlos": {"nome": "Carlos", "descricao": "Leve e natural, como quem conversa.", "genero": "masculina",
               "estilo": "conversa", "provedor": "elevenlabs", "voz": "Charlie"},
    "jorge": {"nome": "Jorge", "descricao": "Caloroso e maduro, de narrador.", "genero": "masculina",
              "estilo": "narrador", "provedor": "elevenlabs", "voz": "George"},
    "caio": {"nome": "Caio", "descricao": "Intenso e marcante.", "genero": "masculina", "estilo": "intensa",
             "provedor": "elevenlabs", "voz": "Callum"},
    "rio": {"nome": "Rio", "descricao": "Calmo e neutro, informativo.", "genero": "neutra", "estilo": "informativa",
            "provedor": "elevenlabs", "voz": "River"},
    "carla": {"nome": "Carla", "descricao": "Calma e sofisticada.", "genero": "feminina", "estilo": "sofisticada",
              "provedor": "elevenlabs", "voz": "Charlotte"},
    "lilian": {"nome": "Lilian", "descricao": "Acolhedora e clara.", "genero": "feminina", "estilo": "acolhedora",
               "provedor": "elevenlabs", "voz": "Lily"},
    "vitor": {"nome": "Vítor", "descricao": "Grave e confiável, tom de documentário.", "genero": "masculina",
              "estilo": "grave", "provedor": "elevenlabs", "voz": "Bill"},
    "raquel": {"nome": "Raquel", "descricao": "Serena, boa para explicar com calma.", "genero": "feminina",
               "estilo": "serena", "provedor": "elevenlabs", "voz": "Rachel"},
    # alternativa de desenvolvimento (cota gratuita do Google), só com autorização no laboratório
    "clara": {"nome": "Clara", "descricao": "Natural e próxima (voz de desenvolvimento).", "genero": "feminina",
              "estilo": "conversa", "provedor": "gemini", "voz": "Aoede", "desenvolvimento": True},
    "pedro": {"nome": "Pedro", "descricao": "Leve e descontraído (voz de desenvolvimento).", "genero": "masculina",
              "estilo": "jovem e casual", "provedor": "gemini", "voz": "Puck", "desenvolvimento": True},
}


# categorias que o cliente usa para filtrar (pela descrição pública de cada voz; nenhuma ouvida em português ainda)
CATEGORIAS = ("natural", "jovem", "grave", "elegante", "vendedor", "descontraido", "energetico")
CATEGORIAS_DA_VOZ = {
    "julia": ("jovem", "descontraido"), "lara": ("energetico", "jovem"), "sara": ("natural", "elegante"),
    "mariana": ("natural", "descontraido"), "alice": ("elegante", "natural"), "aline": ("vendedor", "energetico"),
    "gui": ("jovem", "descontraido"), "cris": ("descontraido", "natural"), "leo": ("energetico", "jovem"),
    "bruno": ("grave", "natural"), "eduardo": ("vendedor", "elegante"), "daniel": ("grave", "elegante"),
    "rogerio": ("vendedor", "natural"), "carlos": ("descontraido", "natural"), "jorge": ("grave", "elegante"),
    "caio": ("grave", "energetico"), "rio": ("natural",), "carla": ("elegante",), "lilian": ("natural", "elegante"),
    "vitor": ("grave",), "raquel": ("natural", "elegante"), "clara": ("natural", "descontraido"),
    "pedro": ("jovem", "descontraido"),
}


# vozes principais (Missão 9): curadoria EDITORIAL pela descrição pública de cada voz, não ranking de qualidade
# (nenhuma foi ouvida em português ainda). Aparecem primeiro; as outras ficam em "Todas as vozes".
PRINCIPAIS = ("julia", "sara", "lara", "aline", "raquel", "gui", "bruno", "rogerio", "leo", "daniel")

# rubrica da avaliação futura (NÃO executada; a prévia real é paga): 0–5 cada, ouvida no laboratório antes de
# aprovar uma voz. "pronuncia" = pronúncia em pt-BR; "precos_e_nomes" = preços ("R$ 49,90") e nomes de produto;
# "cabe_em_10s" = o roteiro típico cabe em 10 s sem pressa. As três primeiras chaves antigas continuam valendo.
RUBRICA = ("pronuncia", "naturalidade", "emocao", "persuasao", "precos_e_nomes", "inteligibilidade", "cabe_em_10s")


def _pasta() -> Path:
    p = library.data_dir() / "vozes"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _estado() -> dict:
    try:
        return json.loads(financeiro.config("vozes", "{}"))
    except ValueError:
        return {}


def _gravar_estado(e: dict) -> None:
    financeiro.definir("vozes", json.dumps(e, ensure_ascii=False))


def modelo_de(vid: str, plano_modelo: str = "") -> str:
    v = VOZES[vid]
    if v["provedor"] == "gemini":
        return "gemini-tts"
    return plano_modelo if plano_modelo in registro.VOZ else registro.VOZ_PADRAO


def assinatura(vid: str, frase: str = FRASE) -> str:
    v = VOZES[vid]
    return hashlib.sha1(json.dumps([frase, v["provedor"], v["voz"], modelo_de(vid)]).encode()).hexdigest()[:12]


def previa(vid: str) -> Optional[dict]:
    """{arquivo, origem: real | teste, ...} da prévia guardada, se existe e o arquivo está no disco."""
    if vid not in VOZES:
        return None
    try:
        meta = json.loads((_pasta() / f"{vid}.json").read_text("utf-8"))
    except (OSError, ValueError):
        return None
    caminho = _pasta() / str(meta.get("arquivo") or "")
    if not meta.get("arquivo") or "/" in meta["arquivo"] or "\\" in meta["arquivo"] or not caminho.is_file():
        return None
    return {**meta, "caminho": caminho}


def guardar_previa(vid: str, dados: bytes, extensao: str, origem: str, custo_usd: str = "0",
                   modelo: str = "") -> dict:
    """Guarda a prévia (uma vez). `origem`: real (gerada pela própria voz) ou teste (arquivo de demonstração)."""
    if vid not in VOZES or origem not in ("real", "teste") or extensao not in ("mp3", "wav"):
        raise ValueError("prévia inválida")
    nome = f"{vid}-{assinatura(vid)}-{origem}.{extensao}"
    (_pasta() / nome).write_bytes(dados)
    meta = {"arquivo": nome, "origem": origem, "frase": FRASE, "modelo": modelo or modelo_de(vid),
            "custo_usd": str(custo_usd), "gerado_em": int(time.time())}
    (_pasta() / f"{vid}.json").write_text(json.dumps(meta, ensure_ascii=False), "utf-8")
    if origem == "teste":                       # trocar a prévia por um arquivo de teste tira a aprovação
        e = _estado()
        e.setdefault(vid, {})["aprovada"] = False
        _gravar_estado(e)
    return meta


def definir(vid: str, visivel: Optional[bool] = None, aprovada: Optional[bool] = None,
            notas: Optional[dict] = None) -> dict:
    """Laboratório: mostrar ao cliente (precisa de prévia), aprovar para produção real (precisa de prévia REAL) e
    as notas do dono pela RUBRICA (0–5)."""
    if vid not in VOZES:
        raise ValueError("voz desconhecida")
    p = previa(vid)
    e = _estado()
    atual = e.setdefault(vid, {})
    if visivel is not None:
        if visivel and not p:
            raise ValueError("a voz precisa de uma prévia antes de aparecer para o cliente")
        atual["visivel"] = bool(visivel)
    if aprovada is not None:
        if aprovada and (not p or p["origem"] != "real"):
            raise ValueError("só uma voz com prévia real, ouvida no laboratório, pode ser aprovada")
        atual["aprovada"] = bool(aprovada)
    if notas is not None:
        atual["notas"] = {k: max(0, min(5, int(v))) for k, v in notas.items()
                          if k in RUBRICA and str(v).lstrip("-").isdigit()}
        atual["notas_em"] = int(time.time())
    _gravar_estado(e)
    return item(vid)


def item(vid: str) -> dict:
    v = VOZES[vid]
    e = _estado().get(vid, {})
    p = previa(vid)
    mid = modelo_de(vid)
    preco = registro.VOZ.get(mid, {}).get("preco")
    return {"id": vid, **{k: v[k] for k in ("nome", "descricao", "genero", "estilo", "provedor", "voz")},
            "desenvolvimento": bool(v.get("desenvolvimento")), "modelo": mid,
            "previa": {"origem": p["origem"], "gerado_em": p["gerado_em"], "custo_usd": p["custo_usd"]} if p else None,
            "visivel": bool(e.get("visivel")) and bool(p), "aprovada": bool(e.get("aprovada")) and bool(p)
            and p["origem"] == "real", "notas": e.get("notas") or {},
            "custo_previa_usd": str(registro.custo_voz(mid, len(FRASE))) if preco else "0",
            "estado": ("aprovada" if e.get("aprovada") and p and p["origem"] == "real" else
                       "prévia de teste" if p and p["origem"] == "teste" else
                       "prévia real, aguardando aprovação" if p else "pendente de validação"),
            "uso_comercial": "permitido pelo fal (licença comercial do endpoint)" if v["provedor"] == "elevenlabs" else
                             "cota gratuita do Google: só desenvolvimento"}


def catalogo() -> list[dict]:
    return [item(v) for v in VOZES]


# idiomas que cada provedor aceita pelos modelos multilíngues (pela documentação pública; nenhuma pronúncia foi
# validada por ouvido ainda: o laboratório registra a validação). A prévia é sempre a frase em português.
IDIOMAS_DO_PROVEDOR = {"elevenlabs": ("pt-BR", "en", "es"), "gemini": ("pt-BR", "en", "es")}


def idiomas(vid: str) -> tuple:
    v = VOZES.get(vid) or {}
    return IDIOMAS_DO_PROVEDOR.get(v.get("provedor") or "", ())


def para_cliente(desenvolvimento_autorizado: bool = False) -> list[dict]:
    """Só as vozes visíveis com prévia; nada de provedor, modelo ou nome técnico."""
    out = []
    for vid in VOZES:
        i = item(vid)
        if not i["visivel"] or (i["desenvolvimento"] and not desenvolvimento_autorizado):
            continue
        out.append({"id": vid, "nome": i["nome"], "descricao": i["descricao"], "genero": i["genero"],
                    "estilo": i["estilo"], "categorias": list(CATEGORIAS_DA_VOZ.get(vid, ())), "previa": f"/api/c/vozes/{vid}/previa",
                    "previa_teste": i["previa"]["origem"] == "teste", "idiomas": list(idiomas(vid)),
                    "destaque": vid in PRINCIPAIS})
    return out


def pode_produzir(vid: str, simulado: bool, desenvolvimento_autorizado: bool = False) -> str:
    """"" se a voz pode narrar agora; senão, o motivo (para o laboratório)."""
    if vid not in VOZES:
        return "voz desconhecida"
    i = item(vid)
    if i["desenvolvimento"] and not desenvolvimento_autorizado:
        return "voz de desenvolvimento sem autorização"
    if not i["visivel"]:
        return "voz não está disponível para clientes"
    if not simulado and not i["aprovada"]:
        return "voz ainda não aprovada para produção real"
    return ""
