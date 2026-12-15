"""Análise do perfil do criador (Missão 7, fase 4): estatística determinística e recomendações explicáveis.

Fonte real prevista: TikTok Display API com OAuth oficial (escopos user.info.basic, user.info.stats e video.list:
vídeos PÚBLICOS do próprio usuário, com view_count, like_count, comment_count e share_count). Ela está BLOQUEADA: o
app não está registrado nem aprovado no TikTok for Developers. Nunca pedimos senha, cookie ou credencial privada, e
nada é raspado.

Até lá só existe a DEMONSTRAÇÃO: vídeos fictícios gerados aqui (semente fixa), sempre rotulados, e só para a conta de
demonstração. Cliente real recebe "indisponível" com o motivo — nunca números inventados.
"""
from __future__ import annotations

import random
import statistics
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Request

BRT = timezone(timedelta(hours=-3))
MIN_POR_GRUPO = 3                     # menos que isto num grupo: "dados insuficientes", sem recomendação
FONTE_REAL = {"nome": "TikTok Display API (OAuth oficial)", "disponivel": False,
              "motivo": "o app ainda não está registrado nem aprovado no TikTok for Developers "
                        "(escopos user.info.stats e video.list)"}
SEGUIDORES_DEMO = 12_480              # fictício, só na demonstração (a fonte real seria user.info.stats)
JANELA = 30 * 86400
router = APIRouter()


def demonstracao(n: int = 36, semente: int = 7, agora: datetime | None = None) -> list[dict]:
    """Vídeos FICTÍCIOS para a demonstração (mesmos números sempre)."""
    rnd = random.Random(semente)
    base = (agora or datetime(2026, 12, 15, 12, tzinfo=BRT)).astimezone(BRT)
    out = []
    for i in range(n):
        dia = base - timedelta(days=int(i * 1.7) + 1)
        hora = rnd.choice([8, 12, 12, 13, 18, 19, 19, 20, 21, 21, 22])
        publicado = dia.replace(hour=hora, minute=rnd.randint(0, 59))
        dur = rnd.choice([9, 10, 12, 15, 15, 18, 22, 30, 45])
        noite = 1.6 if 18 <= hora <= 21 else 1.0
        curto = 1.35 if dur <= 15 else 0.8
        views = int(rnd.lognormvariate(7.4, 0.7) * noite * curto)
        likes = int(views * rnd.uniform(0.03, 0.09))
        out.append({"id": f"demo-{i + 1:02d}", "titulo": f"Vídeo de demonstração {i + 1}",
                    "publicado": int(publicado.timestamp()), "duracao_s": dur, "views": views, "likes": likes,
                    "comments": int(likes * rnd.uniform(0.02, 0.1)), "shares": int(likes * rnd.uniform(0.05, 0.2))})
    return out


def _engajamento(v: dict) -> float:
    return (v["likes"] + v["comments"] + v["shares"]) / v["views"] if v["views"] else 0.0


def _faixa_hora(ts: int) -> str:
    h = datetime.fromtimestamp(ts, BRT).hour
    return "manhã (6–11 h)" if 6 <= h < 12 else "tarde (12–17 h)" if 12 <= h < 18 else \
        "noite (18–21 h)" if 18 <= h < 22 else "madrugada (22–5 h)"


def _grupos(videos: list[dict], chave) -> dict[str, dict]:
    g: dict[str, list[dict]] = {}
    for v in videos:
        g.setdefault(chave(v), []).append(v)
    return {k: {"videos": len(x), "mediana_views": int(statistics.median(y["views"] for y in x)),
                "engajamento_mediano_pct": round(statistics.median(_engajamento(y) for y in x) * 100, 2),
                "suficiente": len(x) >= MIN_POR_GRUPO} for k, x in g.items()}


def analisar(videos: list[dict]) -> dict:
    """Números e recomendações. Cada recomendação diz o porquê, com os números que a sustentam, e a confiança
    (baixa quando a diferença é pequena ou há poucos vídeos). Correlação, não causa: isso é dito."""
    vs = [v for v in videos if v.get("views", 0) >= 0]
    if len(vs) < 5:
        return {"suficiente": False, "motivo": "São precisos pelo menos 5 vídeos públicos para analisar."}
    views = [v["views"] for v in vs]
    datas = sorted(v["publicado"] for v in vs)
    semanas = max(1.0, (datas[-1] - datas[0]) / (7 * 86400))
    horas = _grupos(vs, lambda v: _faixa_hora(v["publicado"]))
    # totais do último mês e a variação contra o mês anterior (soma simples do que o próprio perfil publicou)
    fim = datas[-1]
    atual = [v for v in vs if v["publicado"] > fim - JANELA]
    antes = [v for v in vs if fim - 2 * JANELA < v["publicado"] <= fim - JANELA]
    totais = {k: sum(v[k] for v in atual) for k in ("views", "likes", "comments", "shares")}
    v_antes = sum(v["views"] for v in antes)
    variacao = round((totais["views"] - v_antes) / v_antes * 100) if antes and v_antes else None
    mediana = int(statistics.median(views))
    recs = []

    def recomendar(grupos: dict, assunto: str, verbo: str):
        ok = {k: x for k, x in grupos.items() if x["suficiente"]}
        if len(ok) < 2:
            recs.append({"titulo": f"Ainda não dá para comparar {assunto}", "confianca": "—",
                         "porque": f"menos de {MIN_POR_GRUPO} vídeos em pelo menos duas faixas."})
            return
        melhor = max(ok, key=lambda k: ok[k]["mediana_views"])
        pior = min(ok, key=lambda k: ok[k]["mediana_views"])
        razao = ok[melhor]["mediana_views"] / max(1, ok[pior]["mediana_views"])
        conf = "média" if razao >= 1.5 and ok[melhor]["videos"] >= 5 else "baixa"
        recs.append({"titulo": f"{verbo} {melhor}", "confianca": conf,
                     "porque": f"mediana de {ok[melhor]['mediana_views']} visualizações em {ok[melhor]['videos']} vídeos, "
                               f"contra {ok[pior]['mediana_views']} em {pior} ({razao:.1f}×). É correlação: horário "
                               "e tema também mudam entre os vídeos."})

    recomendar(horas, "horários", "Publique mais à")
    freq = len(vs) / semanas
    if freq < 3:
        recs.append({"titulo": "Publique com mais regularidade", "confianca": "baixa",
                     "porque": f"{freq:.1f} vídeos por semana no período; perfis de venda costumam testar vários "
                               "criativos por semana. Não é garantia de alcance."})
    top = sorted(vs, key=lambda v: v["views"], reverse=True)[:3]
    return {"suficiente": True, "videos": len(vs), "periodo_dias": round((datas[-1] - datas[0]) / 86400),
            "mediana_views": mediana, "media_views": int(statistics.mean(views)),
            "engajamento_mediano_pct": round(statistics.median(_engajamento(v) for v in vs) * 100, 2),
            "por_semana": round(freq, 1), "por_horario": horas,
            "ultimos_30_dias": {**totais, "videos": len(atual), "variacao_views_pct": variacao},
            "destaques": [{"id": v["id"], "titulo": v["titulo"], "views": v["views"],
                           "vezes_a_mediana": round(v["views"] / max(1, mediana), 1)} for v in top],
            "recomendacoes": recs,
            "metodo": "medianas por faixa (robustas a um vídeo viral); grupos com menos de "
                      f"{MIN_POR_GRUPO} vídeos não geram recomendação"}


@router.get("/api/c/perfil/analise")
async def analise(request: Request):
    import comercial                                   # evita import circular
    c = comercial._cliente(request)
    if not c or not c.get("simulado"):
        return {"disponivel": False, "demonstracao": False, "fonte": FONTE_REAL,
                "motivo": "A análise do seu perfil precisa da conexão oficial com o TikTok, que ainda não está "
                          "disponível. Nenhum número é mostrado até lá."}
    return {"disponivel": True, "demonstracao": True, "fonte": FONTE_REAL,
            "aviso": "Demonstração: perfil e números fictícios, gerados para mostrar como a análise funciona.",
            "seguidores": SEGUIDORES_DEMO, "analise": analisar(demonstracao())}
