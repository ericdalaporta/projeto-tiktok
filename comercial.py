"""A área do cliente (/api/c): plano, vozes, criar anúncio e meus vídeos — e a produção automática por plano.

O cliente compra anúncios prontos; o servidor cuida da IA. Nada do que sai daqui mostra provedor, modelo, custo
interno, saldo de conta externa, nota técnica de qualidade nem mensagem crua de provedor (para_cliente_* e os
testes de separação garantem isso).

Fluxo de um anúncio:
  1. o cliente envia a foto (ou o print da loja) e, se quiser, nome, preço e características;
  2. escolhe uma voz ouvindo a prévia (nunca é trocada depois);
  3. vê um resumo (duração, voz, qualidade do plano, vídeos restantes) e confirma UMA vez;
  4. o servidor monta a produção do plano (modelo de vídeo aprovado, voz, texto), reserva um vídeo da franquia e o
     orçamento de produção numa só transação (financeiro.py) e produz tudo sozinho, sem telas de aprovação:
     análise → roteiro → narração → cenas de IA → legendas → montagem;
  5. entregue com o mínimo de segundos gerados do plano: o vídeo é descontado. Falhou (ou não deu para cobrir o
     mínimo gerado): o vídeo volta para a franquia, o projeto fica guardado e dá para tentar de novo; o gasto real
     com provedores fica registrado no laboratório.

Produção simulada (ligada no laboratório): o vídeo e a voz vêm de simulacao.py (local, marcado, sem custo real) e
o custo de tabela do modelo que seria usado é lançado como "simulado". A identidade do cliente é um cliente
SIMULADO (cookie tss_cliente), até existir login de verdade."""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Callable, Optional

from fastapi import APIRouter, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse

import criador
import direcao
import financeiro
import ias
import library
import limites
import moda
import planos
import rascunhos
import registro
import simulacao
import vozes
from common import error, json_body
from providers import ProviderError

router = APIRouter()
API = "/api/c"
COOKIE = "tss_cliente"
log = logging.getLogger("open-higgsfield")

# estilos antigos (anúncios criados antes dos formatos): só para mostrar o que o cliente escolheu na época
ESTILOS = {"auto": ("Automático", "auto", "O app escolhe o melhor jeito de mostrar o produto."),
           "demonstracao": ("Demonstração", "maos", "Mãos mostrando o produto de perto."),
           "pov": ("POV", "pov_casa", "Como se quem assiste estivesse com o produto na mão."),
           "elegante": ("Elegante", "cinematico", "Movimentos lentos e luz bonita."),
           "animado": ("Vendedor animado", "ugc", "Apresentação animada, no estilo de quem indica.")}
ETAPAS = (("analise", "Analisando seu produto"), ("roteiro", "Criando seu roteiro"),
          ("narracao", "Preparando a narração"), ("quadros", "Preparando as cenas em primeira pessoa"),
          ("quadro_moda", "Preparando o look com a sua peça"),
          ("cenas", "Gerando o vídeo"), ("legendas", "Adicionando as legendas"), ("montagem", "Finalizando seu anúncio"))
OPCOES_PADRAO = {"formato": "auto", "narracao": True, "legendas": True, "ambiente": "auto", "audio": "ambiente",
                 "embalagem": "", "referencia": "", "pipeline": "", "idioma": "pt-BR", "estilo_legenda": "padrao",
                 "pessoa": "", "texto_tela": "", "estilo_moda": "", "pessoa_moda": ""}
SEM_UNBOXING = ("Para o POV Unboxing agora, envie uma foto da embalagem ou escolha POV Review.")
SEM_QUADRO = {"cinematico", "demonstracao"}      # modos sem o quadro POV preparado (sem custo de imagem)


def etapas_de(v: dict) -> list[tuple[str, str]]:
    """As etapas que este anúncio realmente tem: sem narração não há voz nem legenda por fala; sem quadro POV
    preparado, não há a etapa de quadros."""
    o = v.get("opcoes") or {}
    fora = set()
    if not criador.com_narracao(v):
        fora |= {"narracao", "legendas"}
    elif not criador.com_legendas(v):
        fora.add("legendas")
    modo = (v.get("formato") or {}).get("chave") or direcao.chave_formato(o.get("formato") or "auto")
    if not (v.get("producao") or {}).get("quadro_modelo") or modo in SEM_QUADRO:
        fora.add("quadros")
    if modo == "moda":                       # o mesmo passo, com o nome do que acontece na Moda
        fora = (fora - {"quadros"}) | ({"quadro_moda"} if "quadros" in fora else set()) | {"quadros"}
    else:
        fora.add("quadro_moda")
    return [(e, t) for e, t in ETAPAS if e not in fora]
AVISO_IA = ("Este anúncio foi criado com inteligência artificial. Ao publicar no TikTok, ative o rótulo "
            "“Conteúdo gerado por IA” nas configurações da publicação.")
LINHA_IA = "Vídeo criado com IA."
INDISPONIVEL = ("Não conseguimos criar vídeos com a qualidade do seu plano agora. Nada foi descontado; tente de "
                "novo mais tarde.")
REFAZER_DEFEITO = 1             # cenas refeitas por defeito fatal em cada pedido (reservadas no orçamento do pedido)
# ── fila de produção (missão 7) ─────────────────────────────────────────────────────────────
# Antes, todo pedido aceito começava na hora: 10 pedidos = 10 produções disputando CPU (ffmpeg, visão, fala) e o
# reconhecimento de fala em série (uma vaga) — os últimos esperavam minutos "produzindo". Agora há um número fixo de
# produções ATIVAS; as outras ficam "na fila" (estado próprio, com posição) e nunca são tratadas como falhas por
# demorar. A entrada recusa antes de reservar quando a fila está cheia (nada é descontado), e cada cliente tem um
# limite de pedidos em andamento ao mesmo tempo.
MAX_PRODUCOES = max(1, int(os.environ.get("MAX_PRODUCOES_SIMULTANEAS", "3")))
MAX_FILA = max(1, int(os.environ.get("MAX_FILA_PRODUCAO", "40")))
MAX_POR_CLIENTE = max(1, int(os.environ.get("MAX_PRODUCOES_POR_CLIENTE", "3")))
_VAGAS_PRODUCAO = asyncio.Semaphore(MAX_PRODUCOES)
_fila: dict[str, float] = {}          # vídeo → quando entrou na fila (só os que ainda esperam vaga)
_ativas: dict[str, float] = {}        # vídeo → quando começou a produzir de verdade
FILA_CHEIA = ("Muitos vídeos estão sendo criados agora. Nada foi descontado do seu plano; tente de novo em alguns "
              "minutos.")
LIMITE_CLIENTE = "Você já tem {n} vídeos sendo criados. Espere um deles terminar para pedir outro."


def posicao_na_fila(vid: str) -> Optional[int]:
    if vid not in _fila:
        return None
    return 1 + sum(1 for t in _fila.values() if t < _fila[vid])


def estado_da_fila() -> dict:
    return {"ativas": len(_ativas), "na_fila": len(_fila), "max_ativas": MAX_PRODUCOES, "max_fila": MAX_FILA,
            "max_por_cliente": MAX_POR_CLIENTE}


def recusa_por_carga(cid: str) -> Optional[tuple[int, str]]:
    """(status, mensagem) quando o pedido não deve nem reservar: fila cheia ou cliente no limite. None = pode."""
    if len(_fila) >= MAX_FILA:
        return 503, FILA_CHEIA
    n = financeiro.pedidos_em_andamento(cid)
    if n >= MAX_POR_CLIENTE:
        return 429, LIMITE_CLIENTE.format(n=n)
    return None
FALHOU = ("Não conseguimos terminar este vídeo agora. Ele foi guardado e não foi descontado do seu plano. "
          "Tente de novo em alguns minutos.")


# ── configuração do laboratório ───────────────────────────────────────────────────────────
def simulado() -> bool:
    return financeiro.config("producao_simulada", "0") == "1"


def vozes_dev() -> bool:
    return financeiro.config("vozes_desenvolvimento", "0") == "1"


# o "Automático" pode virar qualquer um destes (direcao.formato_efetivo): o modelo precisa estar aprovado em todos
AUTO_POSSIVEIS = frozenset({"cinematico", "pov_unboxing", "pov_review"})


def aprovacoes() -> dict[str, dict]:
    """{modelo: {"modos": [...]}}. A aprovação vale por modo criativo (um modelo bom em Cinematográfico não fica
    aprovado para mãos em POV). Formato antigo (lista simples) = aprovado em todos os modos ("*"), como era antes."""
    try:
        bruto = json.loads(financeiro.config("modelos_aprovados", "[]"))
    except ValueError:
        return {}
    if isinstance(bruto, list):
        return {str(m): {"modos": ["*"]} for m in bruto}
    if isinstance(bruto, dict):
        return {str(m): {**x, "modos": [str(k) for k in x.get("modos") or []]}
                for m, x in bruto.items() if isinstance(x, dict) and x.get("modos")}
    return {}


def aprovados(modo: str = "") -> set:
    """Modelos aprovados. Sem `modo`: aprovados em algum modo (prontidão, catálogo). Com `modo`: só os aprovados para
    ele; "auto" exige os três modos que o Automático pode escolher."""
    a = aprovacoes()
    if not modo:
        return set(a)
    modo = direcao.chave_formato(modo)
    precisa = set(AUTO_POSSIVEIS) if modo == "auto" else {modo}
    return {m for m, x in a.items() if "*" in x["modos"] or precisa <= set(x["modos"])}


def testados() -> set:
    try:
        return set(json.loads(financeiro.config("modelos_testados", "[]")))
    except ValueError:
        return set()


def pesquisa() -> dict:
    """Estado e licença de cada endpoint do fal na última conferência só de leitura (docs/pesquisa/precos_fal.py grava
    este retrato em providers/, que vai junto no Docker e no instalador)."""
    pasta = Path(__file__).resolve().parent / "providers"
    return {**registro.carregar_verificacao(pasta / "runware_verificado.json"),
            **registro.carregar_verificacao(pasta / "fal_verificado.json")}


# ── cliente simulado ──────────────────────────────────────────────────────────────────────
def _cliente(request: Request) -> Optional[dict]:
    cid = request.cookies.get(COOKIE, "")
    return financeiro.cliente(cid) if re.fullmatch(r"[0-9a-f]{32}", cid) else None


def _exigir(request: Request) -> dict:
    c = _cliente(request)
    if not c:
        raise financeiro.Recusa(401, "Abra a página inicial para entrar de novo.")
    return c


def cookie(resposta: JSONResponse, cid: str, request: Request) -> JSONResponse:
    resposta.set_cookie(COOKIE, cid, max_age=365 * 24 * 3600, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https", path="/")
    return resposta


# ── montar a produção de um plano (sem gastar nada) ───────────────────────────────────────
async def montar_producao(p: dict, voz_id: str, cookies: dict, sim: Optional[bool] = None,
                          forcar: str = "", opcoes: Optional[dict] = None, forcar_quadro: str = "") -> dict:
    """{ok, escolha, config, orcamento_micro, motivo}: o que o servidor usaria para um anúncio deste plano agora.
    `motivo` explica ao laboratório por que não dá; o cliente só recebe uma frase simples. `forcar` (só o piloto do
    laboratório): usa este modelo mesmo sem aprovação, mas ainda exige chave, disponibilidade, licença e preço.
    `forcar_quadro` (só o anúncio B do piloto): o mesmo para o modelo de imagem do quadro POV."""
    sim = simulado() if sim is None else sim
    opc = {**OPCOES_PADRAO, **(opcoes or {})}
    opc["formato"] = direcao.chave_formato(opc["formato"])
    if opc["formato"] == "moda":             # uma tomada contínua (a mesma pessoa do começo ao fim), sem narração
        p = planos._validar({**p, "cenas": moda.CENAS})
    narrada = opc["narracao"] is not False
    out: dict = {"ok": False, "motivo": "", "simulado": sim, "avisos": []}
    if narrada and (motivo := vozes.pode_produzir(voz_id, sim, vozes_dev())):
        out["motivo"] = f"voz: {motivo}"
        return out
    ver = await ias.verificar(cookies)
    texto = next((o for mid in ias.POR_MODO["gratuito"]["texto"] if (o := ias._opcao(ver, mid)) and o["ativo"]
                  and ias.texto_gratis(o) and ias.chave_de(cookies, o["provider_id"])
                  and not ias.gratuidade(o)), None)
    if not texto and sim:
        texto = {"id": "texto-simulado", "provider_id": simulacao.PROVEDOR, "provedor": "Simulação",
                 "rotulo": "Texto simulado", "finalidade": "texto", "ativo": True, "usd": 0.0, "in": 0, "out": 0}
    if not texto:
        out["motivo"] = "texto: nenhum modelo de texto gratuito disponível agora"
        return out
    vinfo = vozes.VOZES.get(voz_id) or {"provedor": "", "genero": ""}
    voz_modelo = vozes.modelo_de(voz_id, p["voz_modelo"]) if narrada else p["voz_modelo"]
    if sim:
        disponiveis = {m for m, x in pesquisa().items() if x.get("estado") == "active" and x.get("licenca") == "commercial"}
        elegiveis = {m for m in p["video_modelos"] if registro.endpoint(m) in disponiveis}
        mid, motivo = planos.escolher_modelo(p, elegiveis)
        video = simulacao.opcao_video(mid) if mid else None
        if not narrada:
            voz = None
        elif vinfo["provedor"] == "gemini":
            voz = ias._opcao(ver, "gemini-tts")
            voz = voz if voz and voz["ativo"] and not ias.gratuidade(voz) and ias.chave_de(cookies, "gemini") else None
        else:
            voz = simulacao.opcao_voz(voz_modelo)
    else:
        prontos = set()
        saldo = financeiro.ultimo_saldo("fal")
        chave_ok = ias.chave(cookies, "fal")["estado"] == "validada" if ias.chave_de(cookies, "fal") else None
        for m in p["video_modelos"]:
            est = registro.estado(m, pesquisa(), aprovados(), testados(), saldo, chave_ok)
            o = ias._opcao(ver, registro.endpoint(m))
            if est["pronto_para_producao"] and o and o["ativo"]:
                prontos.add(m)
        if forcar:
            est = registro.estado(forcar, pesquisa(), {forcar}, {forcar}, saldo, chave_ok)
            o = ias._opcao(ver, registro.endpoint(forcar))
            falta = [k for k in ("configurado", "disponivel", "preco_conferido", "uso_comercial", "com_saldo")
                     if not est[k]["ok"]]
            prontos = {forcar} if not falta and o and o["ativo"] else set()
            mid, motivo = planos.escolher_modelo({**p, "video_modelos": [forcar]}, {forcar}, prontos)
            motivo = motivo or ", ".join(falta)
        else:
            mid, motivo = planos.escolher_modelo(p, aprovados(opc["formato"]), prontos)
        video = None
        if mid:
            o = ias._opcao(ver, registro.endpoint(mid))
            video = {**o, "registro_id": mid, "parametros": registro.VIDEO[mid].get("parametros") or {},
                     "usd": float(registro.custo_por_segundo(mid))}
        voz = ias._opcao(ver, voz_modelo) if narrada else None
        if voz and (not voz["ativo"] or not ias.chave_de(cookies, voz["provider_id"]) or
                    (voz["provider_id"] == "gemini" and ias.gratuidade(voz))):
            voz = None
    if not mid or not video:
        out["motivo"] = f"vídeo: {motivo}"
        return out
    if narrada and not voz:
        out["motivo"] = "voz: o modelo de narração da voz escolhida não está disponível (nenhuma troca automática)"
        return out
    # POV: o primeiro quadro com as mãos já preparadas (pipeline B) quando o plano tem o modelo de imagem pronto;
    # sem ele, as mãos são criadas direto pelo modelo de vídeo (pipeline A), e o cliente é avisado
    quadro_pov, qm = None, p.get("quadro_pov_modelo") or ""
    if opc["formato"] == "moda":             # a Moda sempre prepara o quadro da pessoa vestindo a peça (pipeline B)
        qm = moda.QUADRO_MODELO
    opc["formato"] = direcao.chave_formato(opc["formato"])
    if opc["formato"] not in SEM_QUADRO and qm and opc["pipeline"] != "A":
        if sim:
            quadro_pov = simulacao.opcao_quadro(qm)
        else:
            oq = ias._opcao(ver, registro.QUADRO[qm]["endpoint"])
            liberado = qm in (aprovados("moda") if opc["formato"] == "moda" else aprovados()) or qm == forcar_quadro
            if oq and oq["ativo"] and ias.chave_de(cookies, "fal") and liberado:
                quadro_pov = {**oq, "modelo_real": qm}
    texto_usd = "0" if ias.texto_gratis(texto) or texto["provider_id"] == simulacao.PROVEDOR else \
        str(ias.custo_texto(texto, 3))
    voz_custo = voz_modelo if vinfo["provedor"] == "elevenlabs" else p["voz_modelo"]
    if quadro_pov and planos.custo_previsto(p, mid, voz_custo, texto_usd, narracao=narrada,
                                            quadro_modelo=qm)["total_micro"] > p["orcamento_video_micro"]:
        # o quadro POV preparado não cabe no teto do plano: as mãos continuam pedidas, criadas direto pela IA de
        # vídeo (pipeline A), e o cliente é avisado logo abaixo (nunca vira "só câmera" em silêncio)
        quadro_pov = None
        out["sem_quadro_por_custo"] = True
    if opc["formato"] == "moda" and not quadro_pov:   # Moda sem o quadro da pessoa = sem vídeo (nada de "foto animada")
        out["motivo"] = "moda: o modelo do quadro de referência não está pronto, aprovado ou não cabe no teto"
        return out
    if forcar_quadro and not quadro_pov:              # o anúncio B do piloto nunca vira A em silêncio
        out["motivo"] = "quadro POV: o modelo de imagem pedido não está disponível ou não cabe no teto"
        return out
    if opc["formato"] == "pov_unboxing" and not quadro_pov and not opc["embalagem"]:
        out["motivo"] = "formato: POV Unboxing sem foto da embalagem e sem modelo de quadro POV pronto"
        out["mensagem"] = SEM_UNBOXING
        return out
    if narrada and opc["idioma"] != "pt-BR":
        out["avisos"].append(f"A pronúncia da voz em {direcao.IDIOMAS[opc['idioma']][0]} ainda não foi validada por "
                             "nós; a prévia é em português.")
    if opc["formato"] in direcao.POV | {"auto"} and not quadro_pov:
        out["avisos"].append("As mãos em primeira pessoa são criadas direto pela IA de vídeo (sem quadro preparado): "
                             "podem sair menos naturais.")
    custo = planos.custo_previsto(p, mid, voz_custo, texto_usd, narracao=narrada,
                                  quadro_modelo=qm if quadro_pov else "")
    if custo["total_micro"] > p["orcamento_video_micro"]:
        out["motivo"] = "custo previsto acima do teto por vídeo do plano"
        return out
    clipe_max = float(registro.VIDEO[mid]["max_s"])
    escolha = {"modo": "comercial", "plano": {"ia_max": planos.cenas(p), "clipe": clipe_max, "quadros": 0},
               "texto": texto, "voz": voz, "video": video, "quadro": None, "quadro_pov": quadro_pov,
               "encadear": opc["pipeline"] == "C", "avisos": list(out["avisos"]), "falta": []}
    out.update(ok=True, escolha=escolha, orcamento_micro=planos.orcamento_do_pedido(p, custo, REFAZER_DEFEITO),
               custo=custo,
               config={"plano": p["id"], "modelo_video": mid, "voz_id": voz_id if narrada else "", "cenas": planos.cenas(p),
                       "voz_modelo": voz["id"] if voz else "", "narracao": narrada,
                       "quadro_modelo": qm if quadro_pov else "",
                       "pipeline": ("C" if opc["pipeline"] == "C" else "B") if quadro_pov else "A",
                       "texto_modelo": texto["id"], "simulado": sim, "min_generativo_s": p["min_generativo_s"],
                       "orcamento_usd": financeiro.micro_em_usd(planos.orcamento_do_pedido(p, custo, REFAZER_DEFEITO))})
    return out


def planejar_cobertura(v: dict, minimo_s: float, modelo_registro: str) -> float:
    """Depois da narração ou do cronograma fixo (as cenas já têm duração): escolhe, na ordem de importância das cenas, o MENOR
    conjunto de cenas de IA que cobre o mínimo de segundos gerados do plano, com folga de meio segundo. Devolve a
    cobertura prevista; menor que o mínimo = o plano não cabe nesta narração (a produção para antes de gastar)."""
    cenas = v["roteiro"]["cenas"]
    limites = criador.limites(v)
    escolhidas, cobre = set(), 0.0
    for i, _ in criador.prioridade_das_cenas(cenas):
        if cobre >= minimo_s + 0.5:
            break
        dur = max(0.6, limites[i]["fim"] - limites[i]["ini"]) if i < len(limites) else 0.0
        escolhidas.add(i)
        cobre += registro.cobertura(modelo_registro, dur) if modelo_registro in registro.VIDEO else dur
    for i, c in enumerate(cenas):
        c["tipo"] = "ia" if i in escolhidas else "foto"
        c.pop("so_foto", None)
        if c["tipo"] == "ia":
            c["quadro"] = "produto"
    return round(cobre, 2)


def definir_formato(v: dict, escolha: dict) -> None:
    """Depois da leitura do produto: "automático" vira um formato de verdade, o ambiente pedido é conferido contra o
    produto e o que o formato não vai conseguir fica registrado (o cliente vê)."""
    o = {**OPCOES_PADRAO, **(v.get("opcoes") or {})}
    if v.get("roteiro"):                             # roteiro pronto: o formato já está nele
        return
    risco = criador.entendimento(v)["risco"]
    ef = direcao.formato_efetivo(o["formato"], v.get("produto") or {}, risco, bool(v.get("embalagem_img")))
    if ef["chave"] == "pov_unboxing" and not escolha.get("quadro_pov") and not v.get("embalagem_img"):
        raise financeiro.Recusa(409, SEM_UNBOXING, "POV Unboxing sem embalagem e sem quadro POV")
    v["estilo"] = direcao.ESTILO_DO_FORMATO[ef["chave"]]
    amb = criador.cenario(v)
    v["formato"] = {"pedido": o["formato"], "chave": ef["chave"], "nome": direcao.FORMATOS[ef["chave"]][0],
                    "ambiente": amb["chave"]}
    avisos = [x for x in (ef["aviso"], amb["aviso"]) if x] + list(escolha.get("avisos") or [])
    avisos += direcao.limitacoes(ef["chave"], v.get("produto") or {}, risco, bool(v.get("embalagem_img")),
                                 bool(escolha.get("quadro_pov")))
    if ef["chave"] not in direcao.POV:               # o aviso das mãos em primeira pessoa só vale nos modos POV
        avisos = [a for a in avisos if not a.startswith("As mãos em primeira pessoa")]
    v["avisos"] = list(dict.fromkeys(avisos))


# ── produção automática ───────────────────────────────────────────────────────────────────
def _etapa(v: dict, etapa: str) -> None:
    criador._job(v, rodando=True, etapa=etapa, mensagem=dict(ETAPAS)[etapa], erro="", erro_interno="")


async def produzir(vid: str, pedido_id: str, cookies: dict,
                   preparo: Optional[Callable[[dict], None]] = None) -> None:
    """Espera uma vaga de produção (fica "na fila", com posição) e produz. A espera não conta como falha e não tem
    prazo: o pedido continua reservado e em produção para o cliente."""
    _fila[vid] = time.monotonic()
    try:
        v = criador.carregar(vid)
        criador._job(v, rodando=True, etapa="fila", mensagem="Na fila", erro="", erro_interno="",
                     fila_desde=int(time.time()))
    except Exception:                                    # noqa: BLE001 — o _produzir abaixo registra a falha
        pass
    try:
        async with _VAGAS_PRODUCAO:
            espera = time.monotonic() - _fila.pop(vid, time.monotonic())
            _ativas[vid] = time.monotonic()
            await _produzir(vid, pedido_id, cookies, preparo, round(espera, 1))
    finally:
        _fila.pop(vid, None)
        _ativas.pop(vid, None)


async def _produzir(vid: str, pedido_id: str, cookies: dict, preparo: Optional[Callable[[dict], None]],
                    espera_s: float) -> None:
    """Produz um anúncio pedido. `preparo` (só o piloto) recebe o projeto quando leitura, roteiro e narração estão
    prontos, antes de qualquer cena: os outros anúncios do piloto partem exatamente disso."""
    v = criador.carregar(vid)
    try:
        v["job"] = {**(v.get("job") or {}), "fila_s": espera_s, "inicio": int(time.time())}
        if v["producao"].get("forcado"):
            import piloto                                # (piloto do laboratório: plano de teste, modelo fixo)
            t = v.get("piloto") or {}
            p = piloto.plano_de_teste(t.get("resolucao") or "720p", int(t.get("cenas") or 0))
        else:
            p = planos.plano(v["producao"]["plano"])
        prod = await montar_producao(p, v.get("voz_id") or "", cookies, sim=v["producao"]["simulado"],
                                     forcar=v["producao"].get("forcado") or "", opcoes=v.get("opcoes"),
                                     forcar_quadro=v["producao"].get("forcado_quadro") or "")
        if not prod["ok"] or prod["config"]["modelo_video"] != v["producao"]["modelo_video"]:
            raise financeiro.Recusa(503, INDISPONIVEL, prod.get("motivo") or "a configuração do plano mudou")
        escolha = prod["escolha"]
        if not v.get("analise"):
            _etapa(v, "analise")
            await criador.analisar(v, cookies, escolha)
            criador.salvar(v)
        definir_formato(v, escolha)
        if criador.formato_de(v) == "pov_unboxing":
            await criador.preparar_embalagem(v)
        criador.salvar(v)
        if not v.get("roteiro"):
            _etapa(v, "roteiro")
            if criador.formato_de({"estilo": v.get("estilo")}) == "moda":
                v["roteiro"] = moda.roteiro(v)          # sem modelo de texto: nada inventado sobre a peça
            else:
                await criador.escrever_roteiro(v, cookies, escolha)
            _legenda_do_post(v)
            criador.salvar(v)
        narrada = criador.com_narracao(v)
        if narrada:
            narr = v.get("narracao") or {}
            if not (narr and narr.get("sig") == criador.assinatura_narracao(v)):
                _etapa(v, "narracao")
                await criador.narrar(v, cookies, escolha)
            v["narracao"]["aprovada"] = True          # o cliente aprovou a voz pela prévia; sem tela de aprovação
        criador.salvar(v)
        if preparo:
            preparo(v)
        previsto = planejar_cobertura(v, p["min_generativo_s"], v["producao"]["modelo_video"])
        if previsto < p["min_generativo_s"]:
            raise financeiro.Recusa(503, FALHOU, f"{'a narração ficou curta' if narrada else 'cronograma curto'}: "
                                    f"{previsto} s de cenas para {p['min_generativo_s']} s gerados")
        criador.salvar(v)
        if escolha.get("quadro_pov") and criador.formato_de(v) in direcao.POV | direcao.MODA:
            # os quadros POV antes das cenas e em ordem: a cena 1 primeiro (as outras usam o quadro dela como
            # referência das mesmas mãos e do mesmo lugar). Já feitos e atuais não são pagos de novo.
            _etapa(v, "quadro_moda" if criador.formato_de(v) == "moda" else "quadros")
            ordem = criador._cenas_ia(v)
            for i in (ordem[:1] if escolha.get("encadear") else ordem):
                await criador.quadro_da_cena(v, v["roteiro"]["cenas"][i], cookies, escolha)
                criador.salvar(v)
        refeitas = 0
        for rodada in range(1 + REFAZER_DEFEITO):  # cena com defeito fatal: refeita, no total, até REFAZER_DEFEITO
            faltam = [(i, c) for i, c in enumerate(v["roteiro"]["cenas"])
                      if criador.precisa_clipe(c) and not criador.clipe_utilizavel(v, c, escolha)]
            if not faltam:
                break
            if rodada:
                refeitas += len(faltam)
                if refeitas > REFAZER_DEFEITO:     # refazer só parte não salvaria o vídeo: para antes de gastar
                    break
            _etapa(v, "cenas")
            v["job"]["cenas"] = {c["id"]: "na fila" for _, c in faltam}
            criador.salvar(v)

            async def uma(i: int, c: dict) -> Optional[str]:
                async with criador._VAGAS_CENAS:
                    try:
                        await criador.fazer_cena(v, i, cookies, escolha)
                        return None
                    except ProviderError as exc:
                        c["erro"] = exc.message[:300]
                        criador._estado_cena(v, c, "falhou")
                        return f"cena {i + 1}: {exc.message}"
            if escolha.get("encadear"):            # pipeline C: cada cena parte do último quadro da anterior
                erros_ = []
                for i, c in faltam:
                    if e := await uma(i, c):
                        erros_.append(e)
                        break
            else:
                erros_ = [e for e in await asyncio.gather(*(uma(i, c) for i, c in faltam)) if e]
            if erros_:
                raise ProviderError(erros_[0], 502)
        com_defeito = [f"cena {i + 1}: {', '.join(c['clipe']['defeitos'])}"
                       for i, c in enumerate(v["roteiro"]["cenas"])
                       if criador.precisa_clipe(c) and (c.get("clipe") or {}).get("defeitos")]
        if com_defeito:                            # nunca entrega clipe preto, parado ou quebrado
            raise financeiro.Recusa(503, FALHOU, "defeito fatal depois de refazer: " + "; ".join(com_defeito))
        if narrada and criador.com_legendas(v):     # tempo de cada palavra: só para a legenda da fala
            _etapa(v, "legendas")
            await criador.tempos_da_narracao(v)
            criador.salvar(v)
        _etapa(v, "montagem")
        await criador.montar(v)
        gerado = v["render"].get("gerado_s") or 0.0
        if gerado < p["min_generativo_s"] - 0.05:
            raise financeiro.Recusa(503, FALHOU, f"vídeo gerado no corte final: {gerado} s (mínimo do plano "
                                    f"{p['min_generativo_s']} s)")
        financeiro.concluir_pedido(pedido_id)
        v["entregas"] = (v.get("entregas") or []) + [{"pedido": pedido_id, "em": int(time.time()),
                                                      "gerado_s": gerado, "url": v["render"]["url"]}]
        criador._job(v, rodando=False, etapa="pronto", mensagem="", erro="", erro_interno="")
    except (ProviderError, financeiro.Recusa) as exc:
        interno = getattr(exc, "motivo", "") or getattr(exc, "message", "") or str(exc)
        financeiro.falhar_pedido(pedido_id, interno)
        cliente_msg = exc.mensagem if isinstance(exc, financeiro.Recusa) else FALHOU
        criador._job(v, rodando=False, erro=cliente_msg, erro_interno=interno[:500], mensagem="")
    except Exception:                                    # noqa: BLE001 — nunca deixa o pedido preso
        log.exception("comercial: falha inesperada")
        financeiro.falhar_pedido(pedido_id, "erro inesperado")
        criador._job(v, rodando=False, erro=FALHOU, erro_interno="erro inesperado", mensagem="")
    finally:
        criador._running.pop(vid, None)
        criador._dono.pop(vid, None)
        criador._parar.discard(vid)


# o que a preparação comum do piloto escreve no projeto (foto tratada, leitura, roteiro e narração)
PREPARO_PILOTO = ("print", "caixa", "foto", "produto", "produto_img", "quadro_base", "analise", "roteiro", "narracao")


async def produzir_piloto(itens: list[dict], cookies: dict) -> None:
    """Os anúncios do piloto, um modelo depois do outro (contas novas do fal rodam 2 pedidos por vez). O primeiro lê a
    foto, escreve o roteiro e grava a narração; os outros recebem cópia exata disso e só geram as cenas com o próprio
    modelo. Assim a comparação é justa (mesma foto, mesmo roteiro, mesmas instruções, mesma voz) e a narração é paga
    uma vez. Se a preparação comum falhar, os outros pedidos são encerrados sem gasto."""
    base: dict = {}
    tarefa = asyncio.current_task()
    for item in itens:                     # na fila conta como "em produção": recuperar() não pode dá-lo por falho
        criador._running[item["video"]] = tarefa

    def guardar(v: dict) -> None:
        base.update(copy.deepcopy({k: v.get(k) for k in PREPARO_PILOTO}))
    try:
        for n, item in enumerate(itens):
            if n and not base:
                v = criador.carregar(item["video"])
                financeiro.falhar_pedido(item["pedido"], "a preparação comum do piloto (leitura, roteiro ou narração) "
                                                         "falhou no primeiro anúncio")
                criador._job(v, rodando=False, erro=FALHOU, erro_interno="preparação comum do piloto falhou",
                             mensagem="")
                criador._dono.pop(item["video"], None)
                criador._running.pop(item["video"], None)
                continue
            if n:
                v = criador.carregar(item["video"])
                v.update(copy.deepcopy(base))
                v["preparo_de"] = itens[0]["video"]       # a narração foi paga no primeiro anúncio
                criador.salvar(v)
            await produzir(item["video"], item["pedido"], cookies, preparo=None if n else guardar)
    finally:
        criador._running.pop("piloto", None)
        for item in itens:
            if criador._running.get(item["video"]) is tarefa:
                criador._running.pop(item["video"], None)


# A descrição não promete carrinho, link nem mensagem privada (Missão 10: o carrinho laranja está fora do escopo e o
# vídeo é publicado sem produto vinculado). O detector é o mesmo da narração (direcao.chamada_proibida), que só pega a
# forma de chamada: "carrinho de bebê" como produto fica. No post, qualquer "link" sai também: a descrição do TikTok
# não tem link clicável.
_LINK_NO_POST = re.compile(r"\blinks?\b", re.I)
_TAG = re.compile(r"^#[0-9A-Za-zÀ-ÖØ-öø-ÿ_]{1,30}$")
# hashtag de loja do TikTok: o vídeo não tem produto vinculado (carrinho fora do escopo, Missão 10)
_TAG_DE_LOJA = re.compile(r"^#tiktok_?shop", re.I)
HASHTAGS_MIN, HASHTAGS_MAX = 3, 6


def hashtags_validas(tags, limite: int = HASHTAGS_MAX) -> list[str]:
    """Normaliza: "#" na frente, sem espaço nem pontuação, sem repetidas (maiúscula ou não), até `limite`."""
    out, vistos = [], set()
    for t in tags if isinstance(tags, list) else re.split(r"[\s,]+", str(tags or "")):
        h = "#" + re.sub(r"[^0-9A-Za-zÀ-ÖØ-öø-ÿ_]", "", str(t).strip().lstrip("#"))
        if _TAG.match(h) and h.casefold() not in vistos and not h[1:].isdigit():
            vistos.add(h.casefold())
            out.append(h)
    return out[:limite]


def _sem_chamada_de_carrinho(texto: str) -> str:
    frases = re.split(r"(?<=[.!?…])\s+|\n+", texto)
    return " ".join(f.strip() for f in frases
                    if f.strip() and not (direcao.chamada_proibida(f) or _LINK_NO_POST.search(f)))


def _legenda_do_post(v: dict) -> None:
    """O texto do post no idioma do vídeo (Missão 9): 1–3 frases da própria sugestão do roteiro (nenhuma chamada nova
    paga), sem promessa de carrinho/link, sempre com a linha de IA; 3 a 6 hashtags válidas, as fixas do idioma
    incluídas. A sugestão fica guardada para "Restaurar texto sugerido" (sem custo)."""
    r = v["roteiro"]
    _, _, _, linha_ia, fixas = direcao.IDIOMAS[direcao.idioma(v)]
    nome = ((v.get("produto") or {}).get("nome") or (v.get("fornecido") or {}).get("nome") or "").strip()
    texto = _sem_chamada_de_carrinho((r.get("legenda_post") or "").replace(linha_ia, " ").strip())
    texto = " ".join(texto.split()) or (nome + "." if nome else "")
    r["legenda_post"] = f"{texto}\n\n{linha_ia}".strip()[:2000]
    proprias = [h for h in hashtags_validas(r.get("hashtags") or [], 12) if not _TAG_DE_LOJA.match(h)]
    proprias = proprias[:HASHTAGS_MAX - len(fixas)]
    tags = hashtags_validas(proprias + list(fixas))
    if len(tags) < HASHTAGS_MIN and nome:          # poucas: as palavras principais do nome (relevantes, nada inventado)
        palavras = sorted(dict.fromkeys(w.lower() for w in re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]{4,}", nome)), key=len,
                          reverse=True)
        tags = hashtags_validas(tags + palavras[:HASHTAGS_MIN - len(tags)])
    r["hashtags"] = tags
    r["legenda_sugerida"], r["hashtags_sugeridas"] = r["legenda_post"], list(tags)


def fala_cita_carrinho(v: dict) -> bool:
    """A narração ou o texto na tela chamam para o carrinho, um link ou uma mensagem privada (vídeo feito antes da
    Missão 10, ou texto que o próprio cliente escreveu): o aviso ao compartilhar explica que o convite fica sem destino
    sem um produto vinculado no TikTok. Nada é refeito nem cobrado."""
    r = v.get("roteiro") or {}
    return any(direcao.chamada_proibida(c.get("narracao") or "") or direcao.chamada_proibida(c.get("texto_tela") or "")
               for c in r.get("cenas") or [])


# ── o que o cliente vê ────────────────────────────────────────────────────────────────────
def _estado_cliente(v: dict) -> str:
    job = v.get("job") or {}
    if v["id"] in criador._running:
        return "produzindo"
    if (v.get("render") or {}).get("url") and v.get("entregas") and not job.get("erro"):
        return "pronto"
    if job.get("erro"):
        return "falhou"
    return "rascunho"


def anuncio_para_cliente(v: dict) -> dict:
    estado = _estado_cliente(v)
    job = v.get("job") or {}
    atual = job.get("etapa") if estado == "produzindo" else None
    lista = etapas_de(v)
    ordem = [e for e, _ in lista]
    n_atual = ordem.index(atual) if atual in ordem else -1
    etapas = []
    for k, (e, texto) in enumerate(lista):
        situ = ("feito" if estado == "pronto" or k < n_atual else "atual" if k == n_atual else "pendente")
        etapas.append({"id": e, "texto": texto, "estado": situ})
    r = v.get("roteiro") or {}
    render = v.get("render") or {}
    nome = v.get("nome_cliente") or (v.get("produto") or {}).get("nome") or (v.get("fornecido") or {}).get("nome") \
        or "Seu produto"
    voz = vozes.VOZES.get(v.get("voz_id") or "", {})
    pos = posicao_na_fila(v["id"]) if estado == "produzindo" else None
    return {"id": v["id"], "nome": nome, "criado": v.get("criado"), "estado": estado, "etapas": etapas,
            "fila": {"posicao": pos} if pos else None,
            "erro": job.get("erro") or "" if estado == "falhou" else "", "foto": v.get("print"),
            "video": render.get("url") if estado == "pronto" else None,
            "capa": render.get("capa") if estado == "pronto" else None,
            "duracao_s": render.get("dur") if estado == "pronto" else None,
            "arquivo": re.sub(r"[^\w-]+", "-", direcao.norm(nome))[:40].strip("-") + ".mp4",
            "legenda": r.get("legenda_post") or "", "hashtags": r.get("hashtags") or [],
            # a sugestão original (para "Restaurar texto sugerido" no editor da publicação, sem custo)
            "sugestao": {"legenda": r.get("legenda_sugerida") or r.get("legenda_post") or "",
                         "hashtags": list(r.get("hashtags_sugeridas") or r.get("hashtags") or [])},
            "texto_editado": bool(r.get("legenda_sugerida")) and (r.get("legenda_post") != r.get("legenda_sugerida") or
                                                                 (r.get("hashtags") or []) != r.get("hashtags_sugeridas")),
            "chamada_carrinho": fala_cita_carrinho(v),
            "falas": [c.get("narracao") or "" for c in r.get("cenas") or []],
            "estilo_legenda": criador.edicao(v)["legenda"], "estilos_legenda": criador.LEGENDAS,
            "voz": {"id": v.get("voz_id"), "nome": voz.get("nome", "")}, "estilo": v.get("estilo_cliente") or "auto",
            "formato": (v.get("formato") or {}).get("nome") or
                       direcao.FORMATOS.get(direcao.chave_formato((v.get("opcoes") or {}).get("formato") or ""),
                                            ("",))[0],
            "modo": (v.get("formato") or {}).get("chave") or
                    direcao.chave_formato((v.get("opcoes") or {}).get("formato") or "auto"),
            "modo_pedido": direcao.chave_formato((v.get("opcoes") or {}).get("formato") or "auto"),
            "idioma": direcao.idioma(v),
            "narracao": criador.com_narracao(v), "legendas": criador.com_legendas(v), "sem_som": criador.som(v) == "mudo",
            "ambiente": direcao.AMBIENTES.get(((v.get("formato") or {}).get("ambiente")) or
                                              (v.get("opcoes") or {}).get("ambiente") or "auto", ("",))[0],
            "avisos": v.get("avisos") or [],
            "aviso_ia": AVISO_IA, "demonstracao": bool((v.get("producao") or {}).get("simulado")),
            "falas_mudaram": bool(v.get("entregas")) and criador.com_narracao(v) and
            (v.get("narracao") or {}).get("sig") != criador.assinatura_narracao(v),
            "embalagem": v.get("embalagem_img"), "referencia": v.get("referencia_img"),
            "versoes": [{"n": k + 1, "em": e.get("em"), "url": e.get("url")}
                        for k, e in enumerate(v.get("entregas") or []) if e.get("url")],
            "avaliacao": {k: x for k, x in (v.get("avaliacao") or {}).items()
                          if k in ("estrelas", "problemas", "comentario", "em")} or None}


def recuperar(v: dict) -> dict:
    """Pedido que ficou "em produção" sem tarefa rodando (o app fechou no meio): falha, devolve o vídeo à franquia e
    deixa o projeto pronto para tentar de novo. O gasto real que houve continua registrado."""
    pid = v.get("pedido")
    if pid and v["id"] not in criador._running:
        ped = financeiro.pedido(pid)
        if ped and ped["estado"] == "reservado":
            financeiro.falhar_pedido(pid, "interrompido (o app fechou durante a produção)")
            criador._job(v, rodando=False, erro=FALHOU, erro_interno="interrompido", mensagem="")
    return v


def _meu(request: Request, vid: str) -> dict:
    c = _exigir(request)
    v = criador.carregar(vid)
    if v.get("cliente") != c["id"]:
        raise ProviderError("Vídeo não encontrado.", 404)
    return recuperar(v)


def _resumo(c: dict) -> dict:
    r = financeiro.resumo_cliente(c["id"])
    p = planos.plano(r["plano"]) if r["plano"] else None
    # o id do cliente é o valor do cookie de sessão (httponly): nunca vai ao navegador. `ref` só separa dados locais.
    cli = {"ref": hashlib.sha256(c["id"].encode()).hexdigest()[:16], "nome": r["cliente"]["nome"],
           "simulado": r["cliente"]["simulado"]}
    return {**r, "cliente": cli, "plano": planos.para_cliente(p) if p else None}


# ── rotas do cliente ──────────────────────────────────────────────────────────────────────
@router.get(API + "/conta")
async def conta(request: Request):
    """O cliente simulado deste navegador (criado na primeira visita) e o resumo do plano."""
    c = _cliente(request)
    novo = not c
    if novo:
        limites.conferir("conta", request)          # contas novas por endereço (robô trocando de cookie)
        c = financeiro.criar_cliente("Cliente de demonstração", simulado=True)
    dados = {"conta": _resumo(c), "planos": [planos.para_cliente(p) for p in planos.todos().values()],
             "demonstracao": simulado(), "estilos": {k: {"nome": n, "descricao": d} for k, (n, _, d) in ESTILOS.items()},
             "formatos": {k: {"nome": n, "descricao": d, "precisa_narracao": k in direcao.PRECISA_NARRACAO,
                              "maos": "nenhuma" if k in direcao.SEM_MAOS_FORMATO else "pov" if k in direcao.POV
                              else "pessoa" if k in direcao.MODA
                              else "lateral" if k == "demonstracao" else "automatico"}
                          for k, (n, d) in direcao.FORMATOS.items()},
             "idiomas": {k: x[0] for k, x in direcao.IDIOMAS.items()},
             "estilos_legenda": criador.LEGENDAS, "problemas": PROBLEMAS,
             "ambientes": {k: n for k, (n, _) in direcao.AMBIENTES.items()},
             "aviso_conta": "Conta simulada para demonstração local: não há login nem cobrança de verdade."}
    resposta = JSONResponse(dados)
    return cookie(resposta, c["id"], request) if novo else resposta


@router.post(API + "/assinatura")
async def assinar(request: Request):
    """Pagamento SIMULADO de um plano: concede a franquia do período. Nenhuma cobrança real."""
    c = _exigir(request)
    limites.conferir("assinatura", request, c["id"])
    body = await json_body(request)
    p = planos.plano(str(body.get("plano") or ""))
    if not p:
        return error(400, "Escolha um plano.")
    if p["validacao"] == "pendente":
        return error(409, "Este plano ainda está em validação e não pode ser assinado agora.")
    pag = financeiro.pagar_simulado(c["id"], p, str(body.get("chave") or ""))
    return {"ok": True, "repetido": pag["repetido"], "conta": _resumo(c)}


@router.get(API + "/vozes")
async def lista_vozes(request: Request):
    _exigir(request)
    return {"vozes": vozes.para_cliente(vozes_dev()), "frase": vozes.FRASE}


@router.get(API + "/vozes/{vid}/previa")
async def tocar_previa(vid: str):
    """A prévia guardada: só leitura de arquivo, nunca uma chamada a provedor."""
    i = vozes.VOZES.get(vid)
    p = vozes.previa(vid) if i else None
    item = vozes.item(vid) if i else None
    if not p or not item["visivel"] or (item["desenvolvimento"] and not vozes_dev()):
        return error(404, "Prévia não encontrada.")
    tipo = "audio/wav" if p["arquivo"].endswith(".wav") else "audio/mpeg"
    return FileResponse(p["caminho"], media_type=tipo, headers={"Cache-Control": "private, max-age=86400"})


@router.post(API + "/envio")
async def envio(request: Request, file: UploadFile):
    """A foto do produto ou o print da página do TikTok Shop (o servidor confere o conteúdo do arquivo). Fica
    registrado quem enviou: um rascunho só pode citar fotos do próprio cliente."""
    limites.conferir("envio", request, request.cookies.get(COOKIE, ""))
    r = await criador.enviar(file)
    if isinstance(r, JSONResponse):
        return r
    path = library.file_path(r["url"])
    if not path or not library.content_type_of(path).startswith("image/"):
        return error(415, "Envie uma imagem (PNG, JPG ou WEBP).")
    c = _cliente(request)
    if c:
        rascunhos.registrar_envio(c["id"], r["url"])
    return r


def opcoes_do_pedido(body: dict) -> dict:
    """As escolhas independentes do cliente: formato, narração, legendas, ambiente, som e (opcional) a foto da
    embalagem. Valor desconhecido = recusa (nada é trocado em silêncio)."""
    if not str(body.get("formato") or "").strip():
        raise financeiro.Recusa(400, "Escolha um modo de vídeo.")       # nada vem escolhido de fábrica
    formato = direcao.chave_formato(str(body.get("formato")))
    if formato not in direcao.FORMATOS:
        raise financeiro.Recusa(400, "Modo inválido.")
    lingua = str(body.get("idioma") or "pt-BR")
    if lingua not in direcao.IDIOMAS:
        raise financeiro.Recusa(400, "Idioma do vídeo inválido.")
    estilo_legenda = str(body.get("estilo_legenda") or "padrao")
    if estilo_legenda not in criador.LEGENDAS:
        raise financeiro.Recusa(400, "Estilo de legenda inválido.")
    if formato in direcao.PRECISA_NARRACAO and body.get("narracao") is False:
        raise financeiro.Recusa(400, "O UGC Review precisa de narração: ligue a narração ou escolha outro modo.")
    ambiente = str(body.get("ambiente") or "auto")
    if ambiente not in direcao.AMBIENTES:
        raise financeiro.Recusa(400, "Ambiente inválido.")
    audio = str(body.get("audio") or "ambiente")
    if audio not in ("ambiente", "mudo"):
        raise financeiro.Recusa(400, "Som inválido.")
    embalagem = str(body.get("embalagem") or "")
    if embalagem:
        path = criador._meu_arquivo(embalagem)
        if not path or not library.content_type_of(path).startswith("image/"):
            raise financeiro.Recusa(400, "A foto da embalagem não foi encontrada. Envie de novo.")
    referencia = str(body.get("referencia") or "")
    if referencia:
        path = criador._meu_arquivo(referencia)
        if not path or not library.content_type_of(path).startswith("image/"):
            raise financeiro.Recusa(400, "A outra foto do produto não foi encontrada. Envie de novo.")
    out = {"formato": formato, "narracao": body.get("narracao") is not False,
           "legendas": body.get("legendas") is not False, "ambiente": ambiente, "audio": audio,
           "embalagem": embalagem, "referencia": referencia, "pipeline": "", "idioma": lingua,
           "estilo_legenda": estilo_legenda, "pessoa": "", "texto_tela": "", "estilo_moda": "", "pessoa_moda": ""}
    pessoa = str(body.get("pessoa") or "")
    if formato != "moda":
        if pessoa:
            raise financeiro.Recusa(400, "A foto de uma pessoa só é usada no modo Moda.")
        return out
    if body.get("narracao") is True:
        raise financeiro.Recusa(400, "O modo Moda é sem narração: a pessoa do vídeo não fala.")
    estilo_moda = str(body.get("estilo_moda") or moda.PADRAO)
    if estilo_moda not in moda.ESTILOS:
        raise financeiro.Recusa(400, "Estilo de apresentação inválido.")
    # quem veste é escolha explícita (Missão 8/9): pessoa fictícia (mulher/homem) ou a foto autorizada; nada de padrão
    pessoa_moda = "" if pessoa else str(body.get("pessoa_moda") or "")
    if not pessoa and pessoa_moda not in moda.PESSOAS:
        raise financeiro.Recusa(400, "Escolha quem veste a peça.")
    texto = " ".join(str(body.get("texto_tela") or "").split())
    if len(texto) > 90:
        raise financeiro.Recusa(400, "O texto na tela pode ter até 90 caracteres.")
    if pessoa:
        path = criador._meu_arquivo(pessoa)
        if not path or not library.content_type_of(path).startswith("image/"):
            raise financeiro.Recusa(400, "A foto da pessoa não foi encontrada. Envie de novo.")
        if body.get("autorizacao_pessoa") is not True:
            raise financeiro.Recusa(400, "Confirme que a pessoa da foto é maior de idade e autorizou o uso da imagem.")
    return {**out, "narracao": False, "legendas": bool(texto), "pessoa": pessoa, "texto_tela": texto,
            "estilo_moda": estilo_moda, "pessoa_moda": pessoa_moda}


def _validar_pedido(c: dict, body: dict) -> tuple[dict, dict]:
    foto = str(body.get("foto") or "")
    path = criador._meu_arquivo(foto)
    if not path or not library.content_type_of(path).startswith("image/"):
        raise financeiro.Recusa(400, "Envie a foto do produto.")
    opcoes = opcoes_do_pedido(body)
    voz = str(body.get("voz") or "")
    if opcoes["narracao"] and voz not in {x["id"] for x in vozes.para_cliente(vozes_dev())}:
        raise financeiro.Recusa(400, "Escolha uma voz.")
    if opcoes["narracao"] and opcoes["idioma"] not in vozes.idiomas(voz):
        raise financeiro.Recusa(400, "Esta voz não fala o idioma escolhido para o vídeo. Escolha outra voz.")
    r = financeiro.resumo_cliente(c["id"])
    p = planos.plano(r["plano"]) if r["plano"] else None
    if not p:
        raise financeiro.Recusa(402, "Você ainda não tem um plano ativo. Escolha um plano em Configurações.")
    return p, r


@router.post(API + "/anuncios/resumo")
async def resumo_criacao(request: Request):
    """Passo 3: só o que interessa ao cliente (duração, voz, qualidade, vídeos restantes) e se dá para criar agora."""
    c = _exigir(request)
    body = await json_body(request)
    try:
        p, r = _validar_pedido(c, {**body, "foto": body.get("foto") or ""}) if body.get("foto") else (None, None)
    except financeiro.Recusa as exc:
        return error(exc.status, exc.mensagem)
    if not p:
        r = financeiro.resumo_cliente(c["id"])
        p = planos.plano(r["plano"]) if r["plano"] else None
    if not p:
        return error(402, "Você ainda não tem um plano ativo. Escolha um plano em Configurações.")
    try:
        opcoes = opcoes_do_pedido(body)
    except financeiro.Recusa as exc:
        return error(exc.status, exc.mensagem)
    voz = vozes.VOZES.get(str(body.get("voz") or ""))
    falta_voz = opcoes["narracao"] and not voz
    prod = {"ok": False} if falta_voz else await montar_producao(p, str(body.get("voz") or ""), dict(request.cookies),
                                                                  opcoes=opcoes)
    motivo = "" if prod.get("ok") else "Escolha uma voz." if falta_voz else prod.get("mensagem") or INDISPONIVEL
    return {"duracao_s": p["duracao_s"], "min_generativo_s": p["min_generativo_s"], "qualidade": p["qualidade"],
            "plano": p["nome"], "voz": voz["nome"] if voz and opcoes["narracao"] else "",
            "videos_restantes": r["videos_restantes"], "pode_criar": bool(prod.get("ok")) and r["videos_restantes"] > 0,
            "motivo": motivo, "avisos": prod.get("avisos") or [], "demonstracao": simulado(),
            "formato": direcao.FORMATOS[opcoes["formato"]][0], "modo": opcoes["formato"],
            "idioma": opcoes["idioma"], "estilo_legenda": opcoes["estilo_legenda"], "narracao": opcoes["narracao"],
            "legendas": opcoes["legendas"], "ambiente": direcao.AMBIENTES[opcoes["ambiente"]][0],
            "sem_som": opcoes["audio"] == "mudo"}


def _id_do_video(cid: str, chave: str) -> str:
    """O mesmo clique (mesma chave) sempre aponta para o mesmo vídeo: um duplo clique não cria dois anúncios."""
    return hashlib.sha256(f"tss-anuncio:{cid}:{chave}".encode()).hexdigest()[:32]


def _caracteristicas(x) -> list[str]:
    linhas = x if isinstance(x, list) else re.split(r"[\n;]+", str(x or ""))
    return [" ".join(str(l).split())[:120] for l in linhas if str(l).strip()][:8]


@router.post(API + "/anuncios")
async def criar_anuncio(request: Request):
    """Cria e produz o anúncio. Exige `confirmado: true` (a única confirmação) e uma `chave` por clique."""
    c = _exigir(request)
    limites.conferir("producao", request, c["id"])
    body = await json_body(request)
    chave = str(body.get("chave") or "").strip()
    if not re.fullmatch(r"[\w-]{8,80}", chave):
        return error(400, "Pedido sem identificação. Recarregue a página e tente de novo.")
    vid = _id_do_video(c["id"], chave)
    if (ja := financeiro.pedido_por_chave(chave)) and ja["cliente"] == c["id"]:
        return anuncio_para_cliente(criador.carregar(ja["video"]))
    try:
        p, _ = _validar_pedido(c, body)
    except financeiro.Recusa as exc:
        return error(exc.status, exc.mensagem)
    if body.get("confirmado") is not True:
        return error(402, "Confirme a criação do vídeo para continuar.")
    if carga := recusa_por_carga(c["id"]):
        return error(*carga)
    cookies = dict(request.cookies)
    opcoes = opcoes_do_pedido(body)
    voz_id = str(body.get("voz") or "") if opcoes["narracao"] else ""
    prod = await montar_producao(p, voz_id, cookies, opcoes=opcoes)
    if not prod["ok"]:
        log.warning("comercial: produção indisponível (%s)", prod.get("motivo"))
        return error(409 if prod.get("mensagem") else 503, prod.get("mensagem") or INDISPONIVEL)
    fornecido = {"nome": " ".join(str(body.get("nome") or "").split())[:80],
                 "preco": " ".join(str(body.get("preco") or "").split())[:30],
                 "caracteristicas": _caracteristicas(body.get("caracteristicas"))}
    extra = " ".join(str(body.get("info") or "").split())[:600]
    partes = [f"Nome: {fornecido['nome']}." if fornecido["nome"] else "",
              f"Preço: {fornecido['preco']}." if fornecido["preco"] else "",
              ("Características: " + "; ".join(fornecido["caracteristicas"]) + ".") if fornecido["caracteristicas"] else "",
              extra]
    v = criador.novo(str(body["foto"]))
    vinfo = vozes.VOZES.get(voz_id) or {}
    v.update(id=vid, cliente=c["id"], duracao=p["duracao_s"],
             estilo=direcao.ESTILO_DO_FORMATO.get(opcoes["formato"], "auto"), opcoes=opcoes,
             narracao_ativa=opcoes["narracao"], legendas_ativas=opcoes["legendas"], audio=opcoes["audio"],
             ambiente=opcoes["ambiente"], embalagem_img=opcoes["embalagem"] or None, idioma=opcoes["idioma"],
             referencia_img=opcoes["referencia"] or None, fornecido_info=" ".join(str(body.get("info") or "").split())[:600],
             edicao={**v.get("edicao", {}), "legenda": opcoes["estilo_legenda"]},
             info=" ".join(x for x in partes if x)[:1500], voz=vinfo.get("genero") or v["voz"], voz_id=voz_id,
             voz_provedor=vinfo.get("voz") or "", plano_producao=prod["escolha"]["plano"], producao=prod["config"],
             simulado=prod["simulado"], fornecido={k: x for k, x in fornecido.items() if x},
             avisos=list(prod.get("avisos") or []), n_cenas=prod["config"].get("cenas") or planos.cenas(p),
             pessoa_img=opcoes["pessoa"] or None,
             autorizacao_pessoa=moda.registro_autorizacao() if opcoes["pessoa"] else None)
    caixa = body.get("recorte")
    if isinstance(caixa, list) and len(caixa) == 4 and all(isinstance(x, (int, float)) for x in caixa):
        v["caixa_cliente"] = [max(0, min(1000, int(x))) for x in caixa]
    try:
        ped = financeiro.reservar_pedido(c["id"], vid, chave, prod["orcamento_micro"], prod["simulado"],
                                         json.dumps(prod["config"], ensure_ascii=False))
    except financeiro.Recusa as exc:
        log.warning("comercial: reserva recusada (%s)", exc.motivo)
        return error(exc.status, exc.mensagem)
    if ped["repetido"]:
        return anuncio_para_cliente(criador.carregar(ped["video"]))
    v["pedido"] = ped["id"]
    criador.salvar(v)
    criador._dono[vid] = ""
    criador._iniciar(vid, produzir(vid, ped["id"], cookies))
    return anuncio_para_cliente(v)


@router.post(API + "/anuncios/{vid}/tentar")
async def tentar_de_novo(request: Request, vid: str):
    """Tentar de novo depois de uma falha, ou aplicar a fala editada: uma nova confirmação e um novo vídeo da
    franquia (só descontado se der certo). O que já ficou pronto e não mudou é reaproveitado sem custo."""
    c = _exigir(request)
    limites.conferir("producao", request, c["id"])
    v = _meu(request, vid)
    body = await json_body(request)
    chave = str(body.get("chave") or "").strip()
    if not re.fullmatch(r"[\w-]{8,80}", chave):
        return error(400, "Pedido sem identificação. Recarregue a página e tente de novo.")
    if criador._ocupado(v):
        return error(409, "Este vídeo já está sendo criado. Aguarde terminar.")
    if body.get("confirmado") is not True:
        return error(402, "Confirme para continuar.")
    if carga := recusa_por_carga(c["id"]):
        return error(*carga)
    p = planos.plano(v["producao"]["plano"])
    r = financeiro.resumo_cliente(c["id"])
    if not p or r["plano"] != p["id"]:
        return error(409, "Seu plano mudou. Crie um vídeo novo.")
    cookies = dict(request.cookies)
    prod = await montar_producao(p, v.get("voz_id") or "", cookies, opcoes=v.get("opcoes"))
    if not prod["ok"]:
        return error(409 if prod.get("mensagem") else 503, prod.get("mensagem") or INDISPONIVEL)
    try:
        ped = financeiro.reservar_pedido(c["id"], vid, chave, prod["orcamento_micro"], prod["simulado"],
                                         json.dumps(prod["config"], ensure_ascii=False))
    except financeiro.Recusa as exc:
        return error(exc.status, exc.mensagem)
    if not ped["repetido"]:
        v.update(pedido=ped["id"], producao=prod["config"], simulado=prod["simulado"],
                 plano_producao=prod["escolha"]["plano"])
        v["job"] = {}
        criador.salvar(v)
        criador._dono[vid] = ""
        criador._iniciar(vid, produzir(vid, ped["id"], cookies))
    return anuncio_para_cliente(criador.carregar(vid))


@router.get(API + "/anuncios")
async def meus_anuncios(request: Request):
    c = _exigir(request)
    out = []
    for v in await asyncio.to_thread(criador._meus):
        if v.get("cliente") == c["id"]:
            a = anuncio_para_cliente(recuperar(v))
            out.append({k: a[k] for k in ("id", "nome", "criado", "estado", "capa", "video", "foto", "demonstracao",
                                          "duracao_s", "modo", "idioma")})
    return {"anuncios": out, "conta": _resumo(c)}


@router.get(API + "/anuncios/{vid}")
async def ver_anuncio(request: Request, vid: str):
    v = _meu(request, vid)
    return {**anuncio_para_cliente(v), "conta": _resumo(_exigir(request))}


@router.patch(API + "/anuncios/{vid}")
async def editar_anuncio(request: Request, vid: str):
    """"Editar detalhes": legenda do post, hashtags e estilo da legenda (sem custo; a legenda na tela é refeita no
    computador) e as falas (guardadas; refazer a narração usa um vídeo do plano em "tentar")."""
    v = _meu(request, vid)
    body = await json_body(request)
    if "nome" in body:                              # renomear: só o nome na biblioteca, sem tocar no vídeo
        nome = " ".join(str(body["nome"] or "").split())[:80]
        if not nome:
            return error(400, "Dê um nome ao vídeo.")
        v["nome_cliente"] = nome
        criador.salvar(v)
        if set(body) == {"nome"}:
            return anuncio_para_cliente(criador.carregar(vid))
    if criador._ocupado(v):
        return error(409, "Espere o vídeo terminar.")
    r = v.get("roteiro") or {}
    if not r:
        return error(409, "O roteiro ainda não está pronto.")
    if body.get("restaurar_texto"):                 # volta à sugestão guardada: sem IA, sem custo, sem franquia
        if r.get("legenda_sugerida"):
            r["legenda_post"] = r["legenda_sugerida"]
            r["hashtags"] = list(r.get("hashtags_sugeridas") or r.get("hashtags") or [])
    if "legenda" in body:
        r["legenda_post"] = str(body["legenda"] or "")[:2000]
    if "hashtags" in body:
        r["hashtags"] = hashtags_validas(body["hashtags"], 10)
    if "falas" in body and not criador.com_narracao(v):
        return error(409, "Este vídeo não tem narração.")
    if "falas" in body:
        falas = body["falas"]
        if not isinstance(falas, list) or len(falas) != len(r["cenas"]) or \
                not all(isinstance(f, str) and 0 < len(f.strip()) <= 400 for f in falas):
            return error(400, "Cada cena precisa de uma fala (até 400 caracteres).")
        for c, f in zip(r["cenas"], falas):
            c["narracao"] = " ".join(f.split())
    refazer = False
    if body.get("estilo_legenda") in criador.LEGENDAS and body["estilo_legenda"] != criador.edicao(v)["legenda"]:
        v.setdefault("edicao", {})["legenda"] = body["estilo_legenda"]
        refazer = bool(v.get("render")) and (not criador.com_narracao(v) or
                                             (v.get("narracao") or {}).get("sig") == criador.assinatura_narracao(v))
    criador.salvar(v)
    if refazer:                                     # só a legenda mudou: remonta no computador, sem IA e sem custo
        criador._ocupar(v)
        criador._iniciar(vid, _remontar(vid))
    return anuncio_para_cliente(criador.carregar(vid))


async def _remontar(vid: str) -> None:
    v = criador.carregar(vid)
    try:
        _etapa(v, "montagem")
        await criador.montar(v)
        criador._job(v, rodando=False, etapa="pronto", mensagem="", erro="")
    except ProviderError as exc:
        criador._job(v, rodando=False, erro=FALHOU, erro_interno=exc.message[:300], mensagem="")
    finally:
        criador._running.pop(vid, None)
        criador._dono.pop(vid, None)


@router.delete(API + "/anuncios/{vid}")
async def apagar_anuncio(request: Request, vid: str):
    v = _meu(request, vid)
    if criador._ocupado(v):
        return error(409, "Espere o vídeo terminar.")
    criador._arquivo(vid).unlink(missing_ok=True)
    import planejamento                                  # nada fica órfão no calendário
    return {"ok": True, "planos_cancelados": planejamento.ao_apagar_video(v["cliente"], vid)}


# ── biblioteca: duplicar, avaliar, produtos salvos e preferências ─────────────────────────
PROBLEMAS = {"produto_mudou": "O produto ficou diferente", "maos": "Mãos estranhas", "movimento": "Movimento artificial",
             "tremido": "Imagem tremida ou piscando", "borrado": "Imagem borrada", "embalagem": "Embalagem errada",
             "voz": "Voz ou pronúncia", "legenda": "Legenda", "roteiro": "Texto ou roteiro", "outro": "Outro"}


def _configuracao(v: dict) -> dict:
    """As escolhas de um anúncio, para começar outro igual (nada é produzido nem cobrado aqui)."""
    o = v.get("opcoes") or {}
    forn = v.get("fornecido") or {}
    return {"foto": v.get("print"), "embalagem": v.get("embalagem_img") or "", "referencia": v.get("referencia_img") or "",
            "formato": direcao.chave_formato(o.get("formato") or "auto"), "narracao": criador.com_narracao(v),
            "voz": v.get("voz_id") or "", "legendas": criador.com_legendas(v), "estilo_legenda": criador.edicao(v)["legenda"],
            "idioma": direcao.idioma(v), "nome": forn.get("nome") or "", "preco": forn.get("preco") or "",
            "info": v.get("fornecido_info") or "",
            # Moda: estilo e texto voltam; a foto de pessoa não (a autorização vale para um vídeo e é dada de novo)
            "estilo_moda": o.get("estilo_moda") or "", "texto_tela": o.get("texto_tela") or "",
            "pessoa_moda": o.get("pessoa_moda") or ""}


@router.post(API + "/anuncios/{vid}/duplicar")
async def duplicar_anuncio(request: Request, vid: str):
    """Duplicar = um rascunho com as mesmas escolhas e fotos. Não cria pedido, não gasta e não usa a franquia: o cliente
    revisa e confirma na criação, como em qualquer vídeo novo."""
    v = _meu(request, vid)
    if not v.get("print") or not criador._meu_arquivo(v["print"]):
        return error(409, "A foto do produto deste vídeo não está mais disponível.")
    return {"rascunho": _configuracao(v)}


@router.post(API + "/anuncios/{vid}/avaliacao")
async def avaliar_anuncio(request: Request, vid: str):
    """Nota de 1 a 5 e os problemas vistos. Fica guardada para o laboratório planejar o piloto e escolher modelos; não
    treina nenhum modelo."""
    v = _meu(request, vid)
    body = await json_body(request)
    try:
        nota = int(body.get("estrelas"))
    except (TypeError, ValueError):
        return error(400, "Escolha de 1 a 5 estrelas.")
    if not 1 <= nota <= 5:
        return error(400, "Escolha de 1 a 5 estrelas.")
    problemas = [x for x in (body.get("problemas") or []) if x in PROBLEMAS][:len(PROBLEMAS)]
    v["avaliacao"] = {"estrelas": nota, "problemas": list(dict.fromkeys(problemas)),
                      "comentario": " ".join(str(body.get("comentario") or "").split())[:500], "em": int(time.time()),
                      "modelo": (v.get("producao") or {}).get("modelo_video") or "",
                      "modo": (v.get("formato") or {}).get("chave") or ""}
    criador.salvar(v)
    return anuncio_para_cliente(v)


@router.get(API + "/produtos")
async def produtos_salvos(request: Request):
    """Os produtos que o cliente já enviou (a partir dos vídeos dele), para criar de novo sem reenviar as fotos."""
    c = _exigir(request)
    vistos: dict[str, dict] = {}
    for v in sorted(await asyncio.to_thread(criador._meus), key=lambda x: x.get("criado") or 0, reverse=True):
        if v.get("cliente") != c["id"] or not v.get("print") or not criador._meu_arquivo(v["print"]):
            continue
        if v["print"] in vistos:
            vistos[v["print"]]["videos"] += 1
            continue
        cfg = _configuracao(v)
        vistos[v["print"]] = {"id": hashlib.sha1(v["print"].encode()).hexdigest()[:12], "foto": v["print"],
                              "embalagem": cfg["embalagem"], "referencia": cfg["referencia"],
                              "nome": v.get("nome_cliente") or (v.get("produto") or {}).get("nome") or cfg["nome"],
                              "info": cfg["info"], "preco": cfg["preco"], "videos": 1, "ultimo": v.get("criado")}
    return {"produtos": list(vistos.values())[:60]}


PREFERENCIAS = ("voz", "estilo_legenda", "idioma", "narracao", "legendas")


def _preferencias(cid: str) -> dict:
    try:
        salvas = json.loads(financeiro.config(f"preferencias:{cid}", "{}"))
    except ValueError:
        salvas = {}
    return {k: salvas[k] for k in PREFERENCIAS if k in salvas}


@router.get(API + "/preferencias")
async def ver_preferencias(request: Request):
    return {"preferencias": _preferencias(_exigir(request)["id"])}


@router.put(API + "/preferencias")
async def salvar_preferencias(request: Request):
    """Voz, estilo de legenda, idioma do vídeo e narração/legendas preferidos: só preenchem a próxima criação."""
    c = _exigir(request)
    body = await json_body(request)
    novo = _preferencias(c["id"])
    if "voz" in body:
        voz = str(body["voz"] or "")
        if voz and voz not in vozes.VOZES:
            return error(400, "Voz desconhecida.")
        novo["voz"] = voz
    if "estilo_legenda" in body:
        if body["estilo_legenda"] not in criador.LEGENDAS:
            return error(400, "Estilo de legenda inválido.")
        novo["estilo_legenda"] = body["estilo_legenda"]
    if "idioma" in body:
        if body["idioma"] not in direcao.IDIOMAS:
            return error(400, "Idioma do vídeo inválido.")
        novo["idioma"] = body["idioma"]
    for k in ("narracao", "legendas"):
        if k in body:
            novo[k] = body[k] is not False
    financeiro.definir(f"preferencias:{c['id']}", json.dumps(novo, ensure_ascii=False))
    return {"preferencias": novo}

