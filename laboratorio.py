"""Laboratório de produção comercial (/laboratorio): a área do dono, separada da área do cliente.

Tudo o que é técnico mora aqui: provedores e chaves (sem mostrar segredos), modelos e preços, vozes e prévias,
estratégias e custos, simulador de planos, clientes simulados e o piloto. O estúdio técnico antigo (edição cena a
cena, escolha de modelos) também fica aqui, em /laboratorio/estudio.

Acesso: até existir login de verdade, só do próprio computador. A verificação é no servidor (não basta esconder o
menu): o pedido precisa vir do endereço local, sem cabeçalhos de proxy, e o modo de site público (TSS_WEB=1) não
abre o laboratório. As rotas técnicas antigas (/api/v) seguem a mesma regra no app local."""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse

import comercial
import criador
import direcao
import financeiro
import hospedagem
import ias
import moda
import piloto
import planos
import registro
import simulador
import vozes
from common import error, json_body
from providers import ProviderError

router = APIRouter()
API = "/api/lab"
WEB = Path(__file__).resolve().parent / "web"
FAL_SALDO = "https://api.fal.ai/v1/account/billing"
_LOCAIS = {"127.0.0.1", "::1", "localhost"}
_PROXY = ("x-forwarded-for", "forwarded", "x-real-ip", "x-forwarded-host")


def permitido(request: Request) -> bool:
    """O laboratório só abre no app local, para quem está no próprio computador e sem passar por proxy."""
    if hospedagem.ATIVO:
        return False
    host = request.client.host if request.client else ""
    return host in _LOCAIS and not any(h in request.headers for h in _PROXY)


def _exigir(request: Request) -> None:
    if not permitido(request):
        raise financeiro.Recusa(403, "O laboratório só abre no computador do dono.")


def _pagina(nome: str) -> FileResponse:
    return FileResponse(WEB / nome, headers={"Cache-Control": "no-store"})


@router.get("/laboratorio")
async def pagina(request: Request):
    if not permitido(request):
        return error(403, "O laboratório só abre no computador do dono.")
    return _pagina("laboratorio/index.html")


@router.get("/laboratorio/estudio")
@router.get("/laboratorio/estudio/{resto:path}")
async def estudio(request: Request, resto: str = ""):
    """O estúdio técnico de antes (criar e editar cena a cena, IAs, configurações), agora dentro do laboratório."""
    if not permitido(request):
        return error(403, "O laboratório só abre no computador do dono.")
    return _pagina("app/index.html")


# ── painel ────────────────────────────────────────────────────────────────────────────────
def _testados() -> set:
    lidos = ias._lidos()
    reais = {mid for mid in registro.VIDEO if (lidos.get(f"fal:{registro.endpoint(mid)}") or {}).get("ok")}
    return reais | comercial.testados()


def _provedores(cookies: dict) -> list[dict]:
    out = []
    for pid, nome, uso, papel in (
            ("fal", "fal.ai", "vídeo e narração ElevenLabs", "pago principal (conta única, pré-paga)"),
            ("openrouter", "OpenRouter", "leitura do produto e roteiro (modelos gratuitos)", "gratuito"),
            ("gemini", "Google Gemini", "texto gratuito de reserva e voz de desenvolvimento", "gratuito (cota)"),
            ("runware", "Runware", "vídeo (alternativa administrativa)", "alternativa"),
            ("wavespeed", "WaveSpeedAI", "vídeo (alternativa administrativa)", "alternativa"),
            ("magichour", "Magic Hour", "vídeo (só teste pessoal: licença gratuita não comercial)", "alternativa pessoal")):
        k = ias.chave(cookies, pid)
        saldo = financeiro.ultimo_saldo(pid)
        out.append({"id": pid, "nome": nome, "uso": uso, "papel": papel, "chave": k["estado"],
                    "saldo": {"valor": saldo["valor"], "unidade": saldo["unidade"], "lido": saldo["lido"],
                              "fonte": saldo["fonte"]} if saldo else None,
                    "obrigatorio": pid == "fal"})
    return out


def prontidao_provedores(cookies: dict, modelos: list[dict]) -> list[dict]:
    """Os provedores de vídeo em estados separados, do mais fraco ao mais forte: implementado (há código que chama),
    configurado (há chave, sem mostrar o valor), autenticado (a chave foi aceita sem inferência), com saldo (saldo lido
    e positivo), testado (algum modelo gerou de verdade) e aprovado (algum modelo aprovado pelo dono para clientes).
    Um estado não implica o seguinte: chave presente não é conta com saldo, e saldo não é modelo aprovado."""
    out = []
    for pid, (nome, var) in registro.PROVEDORES.items():
        k = ias.chave(cookies, pid)
        saldo = financeiro.ultimo_saldo(pid)
        dele = [m for m in modelos if registro.provedor(m["id"]) == pid]
        estados = {
            "implementado": True,
            "configurado": bool(ias.chave_de(cookies, pid)),
            "autenticado": k["estado"] == "validada",
            "com_saldo": bool(saldo and float(saldo["valor"] or 0) > 0),
            "testado": any(m["estado"]["testado"]["ok"] for m in dele),
            "aprovado": any(m["estado"]["aprovado"]["ok"] for m in dele),
        }
        out.append({"id": pid, "nome": nome, "variavel": var, "estados": estados, "chave": k["estado"],
                    "modelos": len(dele), "em_planos": sum(1 for m in dele if m["planos"]),
                    "papel": "principal" if pid == "fal" else "complementar (preços conferidos; só candidatos do Premium, em validação)"})
    return out


def avaliacoes_clientes() -> dict:
    """Notas que os clientes deram aos próprios anúncios, por modo e por modelo de vídeo. Serve para o dono decidir;
    não treina nenhum modelo."""
    por_modo: dict[str, dict] = {}
    por_modelo: dict[str, dict] = {}
    total = 0
    for v in criador._meus():
        a = v.get("avaliacao") or {}
        if not v.get("cliente") or not a.get("estrelas"):
            continue
        total += 1
        modo = (v.get("formato") or {}).get("chave") or direcao.chave_formato((v.get("opcoes") or {}).get("formato") or "auto")
        mods = {(c.get("clipe") or {}).get("modelo") for c in (v.get("roteiro") or {}).get("cenas") or []} - {None}
        for chave, grupo in [(modo, por_modo)] + [(m, por_modelo) for m in mods]:
            g = grupo.setdefault(chave, {"n": 0, "soma": 0, "problemas": {}})
            g["n"] += 1
            g["soma"] += int(a["estrelas"])
            for pr in a.get("problemas") or []:
                g["problemas"][pr] = g["problemas"].get(pr, 0) + 1
    def fechar(grupo):
        return [{"chave": k, "n": g["n"], "media": round(g["soma"] / g["n"], 2), "problemas": g["problemas"]}
                for k, g in sorted(grupo.items(), key=lambda x: -x[1]["n"])]
    return {"total": total, "por_modo": fechar(por_modo), "por_modelo": fechar(por_modelo)}


@router.get(API + "/painel")
async def painel(request: Request):
    _exigir(request)
    cookies = dict(request.cookies)
    pesq = comercial.pesquisa()
    aprov, test = comercial.aprovados(), _testados()
    saldo = financeiro.ultimo_saldo("fal")
    chave_fal = ias.chave(cookies, "fal")
    chave_ok = True if chave_fal["estado"] == "validada" else False if chave_fal["estado"] == "recusada" else None
    modelos = []
    for mid in registro.VIDEO:
        modelos.append({**registro.resumo_video(mid), "estado": registro.estado(mid, pesq, aprov, test, saldo, chave_ok),
                        "planos": [p["nome"] for p in planos.todos().values() if mid in p["video_modelos"]]})
    planos_ = []
    for p in planos.todos().values():
        escolhido, motivo = planos.escolher_modelo(p, aprov, {m["id"] for m in modelos if m["estado"]["pronto_para_producao"]})
        custos = {m: {k: str(x) for k, x in planos.custo_previsto(p, m).items() if k != "total_micro"}
                  for m in p["video_modelos"]}
        try:
            sim = simulador.simular(simulador.plano_para_entrada(p, p["video_modelos"][0]))
        except (ValueError, ArithmeticError) as exc:
            sim = {"erro": str(exc)}
        planos_.append({**p, "modelo_agora": escolhido, "motivo": motivo, "custos": custos, "simulacao": sim})
    return {"provedores": _provedores(cookies), "modelos": modelos, "etapas": registro.ETAPAS,
            "rotulos": registro.ROTULOS, "vozes": vozes.catalogo(), "frase": vozes.FRASE,
            "modelos_voz": registro.VOZ, "planos": planos_, "financeiro": financeiro.painel(),
            "config": {"producao_simulada": comercial.simulado(), "vozes_desenvolvimento": comercial.vozes_dev(),
                       "teto_mensal_usd": financeiro.micro_em_usd(financeiro.teto_mensal_micro())},
            "piloto": piloto.resumo(financeiro.teto_mensal_micro(), saldo, bool(ias.chave_de(cookies, "fal"))),
            "anuncios": _anuncios(), "conferido": registro.CONFERIDO, "simulador_padrao": simulador.PADRAO,
            "medicoes_piloto": medicoes_piloto(), "proposta": simulador.proposta(),
            "evidencia_piloto": {m: sorted(x) for m, x in evidencia_piloto().items()},
            "aprovacoes": {m: x["modos"] for m, x in comercial.aprovacoes().items()},
            "prontidao_provedores": prontidao_provedores(cookies, modelos), "avaliacoes": avaliacoes_clientes(),
            "modos": [{"id": k, "nome": n, "explicacao": e, "primeira_pessoa": k in direcao.POV,
                       "sem_maos": k in direcao.SEM_MAOS_FORMATO, "exige_narracao": k in direcao.PRECISA_NARRACAO,
                       "no_piloto": k in piloto.MODOS} for k, (n, e) in direcao.FORMATOS.items()]}


def _anuncios() -> list[dict]:
    """Anúncios dos clientes (e do piloto) para comparar lado a lado, com custo real, segundos gerados e as medidas
    locais de cada cena (evidência de apoio; a decisão é do dono)."""
    out = []
    for v in criador._meus()[:60]:
        if not v.get("cliente"):
            continue
        ped = financeiro.pedido(v.get("pedido") or "") or {}
        cenas = []
        for c in (v.get("roteiro") or {}).get("cenas") or []:
            qc = c.get("qc") or {}
            cenas.append({"tipo": c.get("tipo"), "modelo": (c.get("clipe") or {}).get("modelo"),
                          "simulado": bool((c.get("clipe") or {}).get("simulado")),
                          "local": (qc.get("local") or {}).get("resumo") or (qc.get("local") or {}).get("estado"),
                          "nota_ia": qc.get("nota")})
        render = v.get("render") or {}
        out.append({"id": v["id"], "nome": (v.get("produto") or {}).get("nome") or "", "cliente": v.get("cliente"),
                    "video": render.get("url"), "capa": render.get("capa"), "dur": render.get("dur"),
                    "gerado_s": render.get("gerado_s"), "gerado_simulado_s": render.get("gerado_simulado_s"),
                    "producao": v.get("producao"), "pedido": ped.get("estado"),
                    "gasto_micro": financeiro.gasto_do_pedido(ped["id"]) if ped else 0,
                    "erro_interno": (v.get("job") or {}).get("erro_interno") or "", "cenas": cenas,
                    "avaliacao": v.get("avaliacao_dono")})
    return out


def medicoes_piloto() -> list[dict]:
    """O que o piloto mediu de verdade, por modelo, já no formato do simulador. Só gastos reais do razão (nunca
    simulados). Refação observada = cenas cobradas ÷ cenas de IA nos anúncios entregues − 1 (inclui pedidos que
    falharam: o que se gastou neles também é desperdício). Custo de uma tentativa = custo médio por cena cobrada ×
    cenas de IA de um anúncio entregue. A narração do piloto é paga uma vez e dividida pelos anúncios da rodada."""
    cid = financeiro.config("piloto_cliente", "")
    if not cid:
        return []
    por: dict[str, dict] = {}
    narracao_micro, pedidos_reais = 0, 0
    for ped in financeiro.pedidos_do_cliente(cid):
        if ped["simulado"]:
            continue
        try:
            v = criador.carregar(ped["video"])
        except Exception:                                  # noqa: BLE001 — projeto apagado: só o razão conta
            v = {}
        mid = (v.get("producao") or {}).get("forcado") or "?"
        reais = [g for g in financeiro.gastos_do_pedido(ped["id"]) if not g["simulado"]]
        pedidos_reais += 1
        narracao_micro += sum(g["usd_micro"] for g in reais if g["etapa"] == "narracao")
        m = por.setdefault(mid, {"cenas_cobradas": 0, "video_micro": 0, "entregues": 0, "falhas": 0, "cenas_ia": 0})
        cenas = [g for g in reais if g["etapa"] == "cena"]
        m["cenas_cobradas"] += len(cenas)
        m["video_micro"] += sum(g["usd_micro"] for g in cenas)
        if ped["estado"] == "entregue":
            m["entregues"] += 1
            m["cenas_ia"] += sum(1 for c in (v.get("roteiro") or {}).get("cenas") or []
                                 if (c.get("clipe") or {}).get("url") and not c["clipe"].get("arquivo")
                                 and not c["clipe"].get("simulado"))
        elif ped["estado"] == "falhou":
            m["falhas"] += 1
    voz_usd = financeiro.micro_em_usd(narracao_micro // max(1, pedidos_reais)) if narracao_micro else ""
    out = []
    for mid, m in por.items():
        pronto = m["entregues"] > 0 and m["cenas_ia"] > 0 and m["cenas_cobradas"] > 0
        por_cena = m["video_micro"] / m["cenas_cobradas"] if m["cenas_cobradas"] else 0
        tentativa = int(round(por_cena * m["cenas_ia"] / m["entregues"])) if pronto else 0
        refacao = max(0.0, m["cenas_cobradas"] / m["cenas_ia"] - 1) if pronto else None
        out.append({"modelo": mid, "nome": (registro.VIDEO.get(mid) or {}).get("nome", mid), **m,
                    "gasto_video_usd": financeiro.micro_em_usd(m["video_micro"]),
                    "suficiente": pronto,
                    "entrada_simulador": {"modelo_video": mid, "video_medido_usd": financeiro.micro_em_usd(tentativa),
                                          "voz_medida_usd": voz_usd, "taxa_refacao": f"{refacao:.2f}"}
                    if pronto and mid in registro.VIDEO else None})
    return out


# ── configuração ──────────────────────────────────────────────────────────────────────────
@router.post(API + "/config")
async def mudar_config(request: Request):
    _exigir(request)
    body = await json_body(request)
    if "producao_simulada" in body:
        financeiro.definir("producao_simulada", "1" if body["producao_simulada"] else "0")
    if "vozes_desenvolvimento" in body:
        financeiro.definir("vozes_desenvolvimento", "1" if body["vozes_desenvolvimento"] else "0")
    if "teto_mensal_usd" in body:
        try:
            micro = financeiro.usd_micro(str(body["teto_mensal_usd"]))
        except ValueError:
            return error(400, "Teto inválido.")
        if micro < 0 or micro > financeiro.usd_micro("1000"):
            return error(400, "Teto entre US$ 0 e US$ 1.000.")
        financeiro.definir("teto_mensal_micro", str(micro))
    return {"ok": True}


def evidencia_piloto() -> dict[str, set]:
    """{modelo: modos} em que o modelo entregou um anúncio REAL no piloto (inclui o modelo de quadro POV, pelo
    anúncio B). É a única base para aprovar: geração real registrada não basta, precisa ser no modo."""
    cid = financeiro.config("piloto_cliente", "")
    if not cid:
        return {}
    pedidos = financeiro.pedidos_do_cliente(cid)
    out = piloto.evidencia(pedidos, criador.carregar)
    for ped in pedidos:                                   # o modelo de imagem do quadro POV, pelo anúncio B entregue
        if ped["simulado"] or ped["estado"] != "entregue":
            continue
        try:
            v = criador.carregar(ped["video"])
        except Exception:                                 # noqa: BLE001
            continue
        qm, modo = (v.get("producao") or {}).get("quadro_modelo"), (v.get("formato") or {}).get("chave")
        if qm and modo:
            out.setdefault(qm, set()).add(modo)
    return out


@router.post(API + "/modelos/{mid:path}/aprovar")
async def aprovar_modelo(request: Request, mid: str):
    """Aprovar para produção automática POR MODO: só os modos em que o modelo entregou um anúncio real do piloto.
    Corpo: {"aprovado": true, "modos": ["pov_review", ...]} ou {"aprovado": false} (retira de todos os modos)."""
    _exigir(request)
    if mid not in registro.VIDEO and mid not in registro.QUADRO:
        return error(404, "Modelo desconhecido.")
    body = await json_body(request)
    todas = comercial.aprovacoes()
    if body.get("aprovado"):
        modos = [direcao.chave_formato(str(m)) for m in body.get("modos") or []]
        if not modos or any(m not in direcao.FORMATOS or m == "auto" for m in modos):
            return error(400, "Diga em quais modos o modelo está aprovado.")
        prova = evidencia_piloto().get(mid, set())
        sem = [m for m in modos if m not in prova]
        if sem:
            return error(409, "Teste o modelo de verdade no piloto, neste modo, antes de aprovar: " + ", ".join(sem) + ".")
        atual = set((todas.get(mid) or {}).get("modos") or []) - {"*"}
        todas[mid] = {"modos": sorted(atual | set(modos)), "em": int(time.time()),
                      "resolucao": (registro.VIDEO.get(mid) or {}).get("resolucao", "")}
    else:
        todas.pop(mid, None)
    financeiro.definir("modelos_aprovados", json.dumps(todas, ensure_ascii=False))
    return {"ok": True, "aprovados": {m: x["modos"] for m, x in todas.items()}}


@router.post(API + "/planos/{pid}")
async def editar_plano(request: Request, pid: str):
    _exigir(request)
    try:
        return planos.salvar(pid, await json_body(request))
    except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
        return error(400, f"Plano inválido: {exc}")


@router.post(API + "/simular")
async def simular(request: Request):
    _exigir(request)
    try:
        return simulador.simular(await json_body(request))
    except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
        return error(400, f"Premissa inválida: {exc}")


# ── vozes ─────────────────────────────────────────────────────────────────────────────────
@router.post(API + "/vozes/{vid}")
async def mudar_voz(request: Request, vid: str):
    _exigir(request)
    body = await json_body(request)
    try:
        return vozes.definir(vid, visivel=body.get("visivel"), aprovada=body.get("aprovada"), notas=body.get("notas"))
    except ValueError as exc:
        return error(409, str(exc))


@router.get(API + "/vozes/{vid}/previa")
async def ouvir(request: Request, vid: str):
    _exigir(request)
    p = vozes.previa(vid)
    if not p:
        return error(404, "Sem prévia.")
    return FileResponse(p["caminho"], media_type="audio/wav" if p["arquivo"].endswith(".wav") else "audio/mpeg")


@router.post(API + "/vozes/{vid}/previa")
async def gerar_previa(request: Request, vid: str):
    """Gera a prévia UMA vez. Gemini: só com a cota gratuita declarada. ElevenLabs (pago): só com confirmação e teto
    mensal de gasto real que cubra o custo; o gasto vai para o razão. Prévia existente nunca é gerada de novo."""
    _exigir(request)
    if vid not in vozes.VOZES:
        return error(404, "Voz desconhecida.")
    if (p := vozes.previa(vid)) and p["origem"] == "real":
        return {"ok": True, "ja_existia": True, "voz": vozes.item(vid)}
    v = vozes.VOZES[vid]
    cookies = dict(request.cookies)
    ver = await ias.verificar(cookies)
    mid = vozes.modelo_de(vid)
    o = ias._opcao(ver, mid)
    if not o or not o["ativo"] or not ias.chave_de(cookies, o["provider_id"]):
        return error(503, f"O modelo de voz {mid} não está disponível (chave ou verificação).")
    body = await json_body(request)
    if v["provedor"] == "gemini":
        if motivo := ias.gratuidade(o):
            return error(402, f"Sem cota gratuita confirmada: {motivo}.")
        usd = 0.0
    else:
        usd = float(registro.custo_voz(mid, len(vozes.FRASE)))
        micro = financeiro.usd_micro(usd, para_cima=True)
        if body.get("confirmado") is not True:
            return error(402, f"Gerar esta prévia custa cerca de US$ {usd:.4f}. Confirme para continuar.")
        with financeiro.transacao() as con:          # cabe no teto mensal de gasto real?
            if financeiro._comprometido_real(con, int(time.time())) + micro > financeiro.teto_mensal_micro():
                raise financeiro.Recusa(402, "O teto mensal de gasto real não cobre esta prévia (defina no laboratório).")
    try:
        import geradores
        saida, custo = await geradores.voz(cookies, o, vozes.FRASE, v["genero"], criador.TOM, lambda: False, nome=v["voz"])
    except ProviderError as exc:
        ias.registrar(f"{o['provider_id']}:{mid}", False, exc.message)
        return error(502, f"A prévia falhou: {exc.message}")
    dados = saida.content
    if dados is None and saida.url:
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.get(saida.url)
            r.raise_for_status()
            dados = r.content
    ext = "wav" if (saida.content_type or "").endswith("wav") or (dados or b"")[:4] == b"RIFF" else "mp3"
    financeiro.registrar_gasto(None, None, "previa_voz", o["provider_id"], mid, financeiro.usd_micro(custo or usd),
                               "tabela", False, obs=f"prévia da voz {vid}")
    ias.registrar(f"{o['provider_id']}:{mid}", True)
    vozes.guardar_previa(vid, dados, ext, "real", str(custo or usd), mid)
    return {"ok": True, "voz": vozes.item(vid)}


@router.post(API + "/vozes/{vid}/previa-teste")
async def previa_de_teste(request: Request, vid: str):
    """Prévia de TESTE (bipes locais com o ritmo da frase, sem custo) para demonstrar o fluxo antes das prévias
    reais. Marcada como teste em todo lugar (o cliente vê "prévia ilustrativa"); nunca substitui uma prévia real."""
    _exigir(request)
    if vid not in vozes.VOZES:
        return error(404, "Voz desconhecida.")
    if (p := vozes.previa(vid)) and p["origem"] == "real":
        return error(409, "Esta voz já tem uma prévia real; a de teste não a substitui.")
    import simulacao
    vozes.guardar_previa(vid, await asyncio.to_thread(simulacao.bipes, vozes.FRASE), "wav", "teste", "0", "local")
    return {"ok": True, "voz": vozes.item(vid)}


# ── saldo do provedor (consulta só de leitura) ────────────────────────────────────────────
@router.post(API + "/saldo/fal")
async def ler_saldo(request: Request):
    """GET /v1/account/billing?expand=credits do fal (só leitura, gratuita). Sem chave ou sem resposta: nada é
    inventado."""
    _exigir(request)
    chave = ias.chave_de(dict(request.cookies), "fal")
    if not chave:
        return error(409, "Sem FAL_KEY no servidor: saldo desconhecido.")
    r = None
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(FAL_SALDO, params={"expand": "credits"}, headers={"Authorization": f"Key {chave}"})
        dados = r.json() if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        dados = {}
    financeiro.definir("fal_billing_status", json.dumps({"status": r.status_code if r is not None else 0,
                                                                  "em": int(time.time())}))
    cred = dados.get("credits") or {}
    valor = cred.get("current_balance")
    if valor is None:
        return error(502, "O fal não informou o saldo agora. Nada foi registrado.")
    financeiro.registrar_saldo("fal", str(valor), str(cred.get("currency") or "USD"), "GET /v1/account/billing")
    return {"ok": True, "saldo": financeiro.ultimo_saldo("fal")}


# ── clientes simulados ────────────────────────────────────────────────────────────────────
@router.post(API + "/clientes")
async def novo_cliente(request: Request):
    _exigir(request)
    body = await json_body(request)
    return financeiro.criar_cliente(str(body.get("nome") or "Cliente simulado"), simulado=True)


@router.post(API + "/clientes/{cid}/pagamento")
async def pagamento(request: Request, cid: str):
    _exigir(request)
    body = await json_body(request)
    p = planos.plano(str(body.get("plano") or ""))
    if not p:
        return error(400, "Plano desconhecido.")
    pag = financeiro.pagar_simulado(cid, p, str(body.get("chave") or uuid.uuid4().hex))
    return {"ok": True, "pagamento": pag, "resumo": financeiro.resumo_cliente(cid)}


@router.post(API + "/clientes/{cid}/entrar")
async def entrar_como(request: Request, cid: str):
    """Abre a área do cliente como este cliente simulado (neste navegador)."""
    _exigir(request)
    if not financeiro.cliente(cid):
        return error(404, "Cliente não encontrado.")
    return comercial.cookie(JSONResponse({"ok": True}), cid, request)


# ── avaliação do dono ─────────────────────────────────────────────────────────────────────
CRITERIOS = ("realismo", "fidelidade", "movimento", "nitidez", "apelo", "preferencia")


@router.post(API + "/anuncios/{vid}/avaliacao")
async def avaliar(request: Request, vid: str):
    """Notas do dono (0 a 5) para comparar modelos; a escolha não sai só das medidas automáticas."""
    _exigir(request)
    v = criador.carregar(vid)
    body = await json_body(request)
    notas = {}
    for k in CRITERIOS:
        try:
            notas[k] = max(0, min(5, int(body.get(k))))
        except (TypeError, ValueError):
            continue
    v["avaliacao_dono"] = {**notas, "obs": str(body.get("obs") or "")[:500], "em": int(time.time())}
    criador.salvar(v)
    return {"ok": True, "avaliacao": v["avaliacao_dono"]}


# ── piloto ────────────────────────────────────────────────────────────────────────────────
_piloto_iniciando = False      # trava síncrona: dois cliques ao mesmo tempo não iniciam duas rodadas


@router.post(API + "/piloto/executar")
async def executar_piloto(request: Request):
    """Uma rodada do piloto: só com todas as travas abertas e o valor do orçamento digitado. Cada anúncio passa pela
    produção normal. Tudo é montado e conferido ANTES de reservar; se uma reserva falhar no meio, as anteriores são
    encerradas na hora (nenhuma reserva órfã). A rodada recebe exatamente os vídeos que vai pedir."""
    global _piloto_iniciando
    _exigir(request)
    if _piloto_iniciando or "piloto" in criador._running:   # conferir e marcar sem await no meio
        return error(409, "O piloto já está rodando.")
    _piloto_iniciando = True
    try:
        return await _executar_piloto(request)
    finally:
        _piloto_iniciando = False


async def _executar_piloto(request: Request):
    body = await json_body(request)
    cookies = dict(request.cookies)
    r = piloto.resumo(financeiro.teto_mensal_micro(), financeiro.ultimo_saldo("fal"), bool(ias.chave_de(cookies, "fal")))
    if not r["liberado"]:
        return error(403, "Piloto travado: " + "; ".join(t["trava"] for t in r["travas"] if not t["ok"]) + ".")
    modo = str(body.get("modo") or "pov_review")
    if modo not in piloto.MODOS and modo != "moda":
        return error(400, "Modo do piloto inválido.")
    # a Etapa B (Moda) tem orçamento e confirmação próprios; o resto confirma o teto do piloto principal
    teto = piloto.estimativa_moda()["teto_brl"] if modo == "moda" else r["estimativa"]["teto_brl"]
    if str(body.get("confirmacao") or "").strip().replace(",", ".") != teto:
        return error(402, f"Digite {teto} para confirmar o orçamento "
                          + ("da Etapa B (Moda)." if modo == "moda" else "do piloto."))
    foto = str(body.get("foto") or "")
    if not criador._meu_arquivo(foto):
        return error(400, "Envie a foto do produto do piloto.")
    fase = 2 if str(body.get("fase") or "1") == "2" and modo != "moda" else 1
    voz = str(body.get("voz") or piloto.VOZ_DO_ANUNCIO)
    if (fase == 2 or modo == "moda") and not comercial.aprovados():
        return error(409, ("A Etapa B (Moda)" if modo == "moda" else "A fase 2 (1080p)")
                     + " só roda depois que algum modelo 720p for aprovado em algum modo.")
    narrado = piloto.narrado(modo) and modo != "moda"
    pedido_extra = {"formato": modo, "embalagem": body.get("embalagem") or "", "referencia": body.get("referencia") or ""}
    if modo == "moda":
        pedido_extra.update(narracao=False, estilo_moda=body.get("estilo_moda") or "",
                            texto_tela=body.get("texto_tela") or "", pessoa_moda=body.get("pessoa_moda") or "")
    try:
        extras = comercial.opcoes_do_pedido(pedido_extra)
    except financeiro.Recusa as exc:
        return error(exc.status, exc.mensagem)
    if modo == "pov_unboxing" and not extras["embalagem"]:
        return error(400, "O POV Unboxing do piloto precisa da foto da embalagem.")
    cid = financeiro.config("piloto_cliente", "")
    if not financeiro.cliente(cid):
        cid = financeiro.criar_cliente("Piloto do laboratório", simulado=False)["id"]
        financeiro.definir("piloto_cliente", cid)
    rodada = uuid.uuid4().hex[:12]
    preparados, recusados = [], []
    rodada_itens = [piloto.anuncio_moda()] if modo == "moda" else piloto.anuncios_da_rodada(modo, fase)
    for item in rodada_itens:                                # 1) monta tudo, sem reservar nada
        plano = piloto.plano_de_teste(item["resolucao"], item["cenas"])
        if modo == "moda":                                   # sem voz; legenda só com o texto na tela
            opcoes = {**extras, "pipeline": item["pipeline"]}
            qm = moda.QUADRO_MODELO
        else:
            opcoes = {**comercial.OPCOES_PADRAO, "formato": modo, "narracao": narrado, "legendas": narrado,
                      "embalagem": extras["embalagem"], "referencia": extras["referencia"],
                      "pipeline": item["pipeline"]}
            qm = planos.QUADRO_POV_PADRAO if item["pipeline"] == "B" else ""
        prod = await comercial.montar_producao(plano, voz if narrado else "", cookies, sim=False, forcar=item["modelo"],
                                               opcoes=opcoes, forcar_quadro=qm)
        if not prod["ok"]:
            recusados.append({"modelo": item["modelo"], "pipeline": item["pipeline"], "erro": prod["motivo"]})
            continue
        preparados.append((item, plano, opcoes, prod, qm))
    if not preparados:
        return {"ok": False, "anuncios": recusados}
    plano_maior = max((x[1] for x in preparados), key=lambda pl: pl["orcamento_video_micro"])
    financeiro.conceder_videos(cid, plano_maior, len(preparados), f"piloto-{rodada}",
                               f"rodada do piloto: {modo}, fase {fase}")
    criados = []
    try:                                                     # 2) reserva; falhou no meio = desfaz as anteriores
        for item, plano, opcoes, prod, qm in preparados:
            chave = f"piloto-{uuid.uuid4().hex}"
            v = criador.novo(foto)
            v.update(id=comercial._id_do_video(cid, chave), cliente=cid, duracao=plano["duracao_s"], voz_id=voz,
                     voz=vozes.VOZES[voz]["genero"], voz_provedor=vozes.VOZES[voz]["voz"], n_cenas=planos.cenas(plano),
                     plano_producao=prod["escolha"]["plano"],
                     producao={**prod["config"], "forcado": item["modelo"], "forcado_quadro": qm},
                     simulado=False, info=str(body.get("info") or "")[:600], opcoes=opcoes, narracao_ativa=narrado,
                     legendas_ativas=opcoes["legendas"], estilo=direcao.ESTILO_DO_FORMATO[modo],
                     embalagem_img=extras["embalagem"] or None, referencia_img=extras["referencia"] or None,
                     piloto={"rodada": rodada, "fase": fase, "modo": modo, "pipeline": item["pipeline"],
                             "resolucao": item["resolucao"], "cenas": item["cenas"],
                             **({"etapa": "B", "estilo_moda": opcoes["estilo_moda"]} if modo == "moda" else {})})
            ped = financeiro.reservar_pedido(cid, v["id"], chave, prod["orcamento_micro"], False,
                                             json.dumps(prod["config"]))
            v["pedido"] = ped["id"]
            v["job"] = {"rodando": True, "etapa": "fila", "mensagem": "Na fila do piloto"}
            criador.salvar(v)
            criador._dono[v["id"]] = ""
            criados.append({"modelo": item["modelo"], "pipeline": item["pipeline"], "video": v["id"],
                            "pedido": ped["id"]})
    except financeiro.Recusa as exc:
        for c in criados:
            financeiro.falhar_pedido(c["pedido"], f"rodada do piloto cancelada antes de começar: {exc.motivo}")
            criador._dono.pop(c["video"], None)
            v = criador.carregar(c["video"])
            criador._job(v, rodando=False, erro=comercial.FALHOU, erro_interno="rodada cancelada", mensagem="")
        return error(exc.status, f"Rodada não iniciada (nada foi gerado): {exc.motivo}")
    criador._iniciar("piloto", comercial.produzir_piloto(criados, cookies))   # um por vez; o 1º prepara para todos
    for c in criados:            # já "em produção" agora (sem esperar a tarefa começar): recuperar() não os derruba
        criador._running[c["video"]] = criador._running["piloto"]
    return {"ok": True, "rodada": rodada, "anuncios": [{k: x for k, x in c.items() if k != "pedido"} for c in criados]
            + recusados}


# ── prontidão do fal (P12): seis estados, cada um com a evidência; nada de inferência para testar ────────────
PUBLICACAO_PRONTIDAO = [  # o que falta para publicar de verdade no TikTok (docs/TIKTOK_INTEGRACAO.md)
    ("App registrado no TikTok for Developers (Login Kit + Content Posting API)", False),
    ("Escopos video.publish e video.upload aprovados", False),
    ("Auditoria do app (sem ela: só SELF_ONLY e até 5 usuários em 24 h)", False),
    ("OAuth oficial e tokens cifrados no servidor", False),
    ("Domínio verificado para PULL_FROM_URL (ou envio por partes FILE_UPLOAD)", False),
    ("API do TikTok Shop (affiliate_creator) para post com produto — escopos no Brasil não confirmados", False),
    ("Fila, consentimento por hash, limites e novas tentativas (simulados e testados)", True),
]


def prontidao(cookies: dict) -> dict:
    """Configurado / Autenticado / Com saldo / Preparado tecnicamente / Testado na prática / Aprovado para produção
    comercial, com a evidência de cada um. Só dados guardados (nenhuma chamada de rede aqui)."""
    tem = bool(ias.chave_de(cookies, "fal"))
    k = ias.chave(cookies, "fal")
    saldo = financeiro.ultimo_saldo("fal")
    try:
        billing = json.loads(financeiro.config("fal_billing_status", "{}"))
    except ValueError:
        billing = {}
    pesq = comercial.pesquisa()
    aprov, test = comercial.aprovados(), _testados()
    chave_ok = True if k["estado"] == "validada" else False if k["estado"] == "recusada" else None
    estados = {mid: registro.estado(mid, pesq, aprov, test, saldo, chave_ok) for mid in registro.VIDEO}
    tecnicos = [m for m, e in estados.items() if all(e[x]["ok"] for x in ("disponivel", "preco_conferido", "uso_comercial"))]
    vozes_fal = {mid: pesq.get(registro.VOZ[mid].get("endpoint", mid)) or {} for mid in registro.VOZ}
    vozes_ativas = [m for m, x in vozes_fal.items() if x.get("estado") == "active"]
    valor = None
    if saldo:
        try:
            valor = float(saldo["valor"])
        except (TypeError, ValueError):
            valor = None
    reais = [p for p in financeiro.painel()["pedidos"] if not p["simulado"] and p["estado"] == "entregue"]
    bs = billing.get("status")

    def item(chave, ok, evidencia, pendente=""):
        return {"chave": chave, "ok": ok, "evidencia": evidencia, "pendente": pendente}

    itens = [
        item("configurado", tem, "FAL_KEY presente no servidor (o valor nunca é mostrado)" if tem else "sem FAL_KEY no servidor",
             "" if tem else "colocar a chave no .env do servidor"),
        item("autenticado", chave_ok is True,
             {"validada": "a chave passou na conferência gratuita (consulta de status de um pedido inexistente)",
              "recusada": "o fal recusou a chave na conferência gratuita",
              "nao_testada": "a chave ainda não foi conferida", "sem_chave": "sem chave"}[k["estado"]],
             "" if chave_ok else "usar “Conferir chave (grátis)” abaixo"),
        item("com_saldo", bool(valor and valor > 0),
             (f"saldo lido em {time.strftime('%d/%m/%Y %H:%M', time.localtime(saldo['lido']))}: {saldo['valor']} "
              f"{saldo['unidade']}" if saldo else "saldo nunca lido (desconhecido, não presumido)")
             + (f"; leitura de cobrança respondeu HTTP {bs}" if bs else ""),
             "" if valor and valor > 0 else "ler o saldo (grátis); permissão de leitura de cobrança pode faltar à chave"
             if bs in (401, 403) else "ler o saldo (grátis) — nenhuma compra autorizada"),
        item("preparado", bool(tecnicos) and tem,
             f"{len(tecnicos)} de {len(estados)} modelos de vídeo ativos, com preço conferido e licença comercial; "
             f"{len(vozes_ativas)} de {len(vozes_fal)} endpoints de voz ativos; preços de {registro.CONFERIDO}"
             + ("" if registro.preco_recente() else " (vencidos: conferir de novo)"),
             "" if tecnicos else "rodar a conferência pública de preços (docs/pesquisa/precos_fal.py)"),
        item("testado", bool(test), f"{len(test)} modelo(s) com chamada real bem-sucedida; {len(reais)} anúncio(s) real(is) "
                                    "entregue(s)", "" if test else "piloto real ainda não executado (gasto autorizado: zero)"),
        item("aprovado", bool(aprov & set(m for m, e in estados.items() if e["pronto_para_producao"])),
             f"{len(aprov)} modelo(s) aprovado(s) pelo dono", "aprovação só depois do piloto e da avaliação dos vídeos"),
    ]
    return {"itens": itens, "conferido": registro.CONFERIDO, "publicacao": [
        {"requisito": r, "ok": ok} for r, ok in PUBLICACAO_PRONTIDAO], "publicacao_real": False}


@router.get(API + "/prontidao")
async def ver_prontidao(request: Request):
    _exigir(request)
    return prontidao(dict(request.cookies))


@router.post(API + "/prontidao/conferir-chave")
async def conferir_chave(request: Request):
    """A conferência gratuita da chave do fal (a mesma da página de conexões): consulta o status de um pedido que não
    existe. Nenhuma geração, nenhum custo. O resultado fica guardado; a chave nunca volta na resposta."""
    _exigir(request)
    import hub_routes
    from providers import PROVIDERS
    key, source = ias.key_source(dict(request.cookies), "fal")
    if not key:
        return error(409, "Sem FAL_KEY no servidor.")
    ok, mensagem = await hub_routes._check(PROVIDERS["fal"], key)
    hub_routes._record(PROVIDERS["fal"], source, ok, mensagem)
    return {"ok": ok, "mensagem": mensagem[:200]}
