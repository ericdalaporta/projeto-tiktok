#!/usr/bin/env python3
"""TikTok Shop Studio: a área do cliente, o laboratório do dono e o estúdio técnico de anúncios.
Rode `python app.py` e abra http://localhost:8787. Baseado no Open Higgsfield (MIT, veja LICENSE); as ferramentas
genéricas dele (troca de rosto, música, estúdios de shorts e marketing, modelos locais...) foram retiradas e
ficam no ramo arquivo/open-higgsfield-legado."""

from __future__ import annotations

import asyncio
import logging
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

import comercial
import criador
import erros
import financeiro
import hosted
import hospedagem
import hub_routes
import laboratorio
import library
import limites
import operacao
import pagamentos
import planos
import perfil
import publicacao
import envio_tiktok
import importar
import planejamento
import radar
import rascunhos
from common import cookie_key, error, key_required
from providers import ProviderError

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8787"))
LOOPBACK = HOST in ("127.0.0.1", "localhost", "::1")
WEB = Path(__file__).parent / "web"
log = logging.getLogger("tiktok-shop-studio")
operacao.instalar_filtro_de_segredos()           # nenhum registro sai com chave, token ou senha

# laboratório, estúdio técnico e as APIs deles: só no computador do dono
AREA_DO_DONO = re.compile(r"^/(laboratorio(/|$)|api/lab/|api/v/)")


@asynccontextmanager
async def lifespan(_: FastAPI):
    library.init()
    library.ensure_tenant(hosted.NO_KEY)
    alinhados = await asyncio.to_thread(planos.alinhar_franquias_simuladas)   # demonstração com a franquia atual
    if alinhados:
        log.info("aligned %s simulated allowance period(s) to the current plan", alinhados)
    apagadas = await asyncio.to_thread(criador.limpar_temporarios)    # sobras de uma execução fechada no meio
    if apagadas:
        log.warning("removed %s stale temporary folders", apagadas)
    limpeza = asyncio.create_task(criador.limpeza()) if hospedagem.ATIVO else None
    # fila de publicação (só o provedor SIMULADO enquanto publicacao.REAL = False)
    fila = asyncio.create_task(publicacao.ciclo(publicacao.video_do_anuncio))
    yield
    fila.cancel()
    if limpeza:
        limpeza.cancel()


app = FastAPI(title="TikTok Shop Studio", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    """Other websites open in the same browser must not be able to use your key or read your library."""
    host = request.headers.get("host", "")
    if hospedagem.ATIVO:
        # site: só os domínios de HOSTS_PERMITIDOS (e localhost, para a verificação de saúde), qualquer que seja o bind
        if not hospedagem.host_permitido(host):
            return error(403, "Host não permitido. Inclua este domínio em HOSTS_PERMITIDOS.")
    elif LOOPBACK and not re.fullmatch(r"(127\.0\.0\.1|localhost|\[::1\])(:\d+)?", host):
        return error(403, "Forbidden host")
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD") and origin and urlparse(origin).netloc != host:
        return error(403, "Cross-origin request refused")
    if hospedagem.ATIVO:
        return await _modo_web(request, call_next)
    if AREA_DO_DONO.match(request.url.path) and not laboratorio.permitido(request):
        # laboratório, estúdio técnico e suas APIs: só no computador do dono, sem proxy (a área do cliente é /api/c)
        return error(403, "O laboratório só abre no computador do dono.")
    if hosted.HOSTED:
        # whose library this is; a visitor without a key sees an empty one and cannot save anything
        key = cookie_key(request.cookies)
        owner = hosted.tenant_of(key) if key else hosted.NO_KEY
        library.tenant.set(owner)
        await run_in_threadpool(library.ensure_tenant, owner)
        if (not key and request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path.startswith("/studio/api/")
                and request.url.path != "/studio/api/hub/key"):
            return key_required()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    return response


async def _modo_web(request: Request, call_next):
    """Site público: só o aplicativo novo responde; cada navegador tem uma sessão anônima; as rotas que mexem nas chaves
    do servidor são só do administrador."""
    acesso = hospedagem.permitido(request.method, request.url.path)
    admin = hospedagem.e_admin(request.cookies.get(hospedagem.COOKIE_ADMIN, ""))
    if not acesso:
        return error(404, "Página não encontrada.")
    if acesso == "admin" and not admin:
        return error(403, "Só o administrador do site pode fazer isto.")
    if request.method == "POST" and request.url.path == "/api/v/upload":
        # recusa pelo cabeçalho, antes de o corpo multipart ser lido e gravado em disco
        try:
            tamanho = int(request.headers.get("content-length") or -1)
        except ValueError:
            tamanho = -1
        if tamanho < 0:
            return error(411, "Envio sem tamanho declarado.")
        if tamanho > hospedagem.MAX_UPLOAD + 1024 * 1024:
            return error(413, f"O arquivo pode ter no máximo {hospedagem.MAX_UPLOAD // 2**20} MB.")
    sid = request.cookies.get(hospedagem.COOKIE_SESSAO, "")
    nova = not hospedagem.sessao_valida(sid)
    if nova:
        sid = hospedagem.nova_sessao()
    hospedagem.sessao.set(sid)
    hospedagem.admin.set(admin)
    response = await call_next(request)
    if nova:
        response.set_cookie(hospedagem.COOKIE_SESSAO, sid, max_age=30 * 24 * 3600, httponly=True, samesite="lax",
                            secure=request.url.scheme == "https", path="/")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


app.add_middleware(hosted.PathPrefix)   # added last, so it is the outermost: it sees what the guard sends and gets


@app.exception_handler(ProviderError)
async def provider_error(request: Request, exc: ProviderError):
    # no criador de vídeos (/api/v/), mensagens claras em português; os outros apps seguem como sempre
    msg = erros.amigavel(exc.message, exc.status) if criador.API + "/" in request.url.path else exc.message
    return error(exc.status if 400 <= exc.status < 600 else 502, msg)


@app.exception_handler(limites.Excedido)
async def limite_excedido(_: Request, exc: limites.Excedido):
    resposta = error(429, exc.mensagem)
    resposta.headers["Retry-After"] = str(exc.espera)
    return resposta


@app.exception_handler(financeiro.Recusa)
async def recusa(_: Request, exc: financeiro.Recusa):
    return error(exc.status, exc.mensagem)            # só a frase simples; o motivo interno fica no laboratório


@app.exception_handler(hospedagem.Recusado)
async def recusado(_: Request, exc: hospedagem.Recusado):
    return error(exc.status, exc.mensagem)


@app.get("/saude")
async def saude():
    ffmpeg, ffprobe = criador.ffmpeg_ok(), criador.ffprobe_ok()
    # "app" deixa o iniciar.ps1 reconhecer uma instância já aberta (e não abrir outra nem parar outro programa)
    return {"ok": ffmpeg and ffprobe, "app": "cenara", "ffmpeg": ffmpeg, "ffprobe": ffprobe}


@app.exception_handler(library.LibraryError)
async def library_error(_: Request, exc: library.LibraryError):
    return error(exc.status, exc.message)


@app.get("/files/{name}")
async def files(name: str):
    path = library.file_path(name)
    if not path or not hospedagem.pode_usar(name):        # site: só a sessão dona do arquivo (os outros veem 404)
        return error(404, "Not found")
    cache = "private, max-age=3600" if hospedagem.ATIVO else "private, max-age=31536000"   # o site apaga em TTL_HORAS
    return FileResponse(path, media_type=library.content_type_of(path),
                        headers={"Content-Security-Policy": "sandbox", "Cache-Control": cache})


app.include_router(hub_routes.router)
app.include_router(criador.router)
app.include_router(comercial.router)
app.include_router(publicacao.router)
app.include_router(envio_tiktok.router)
app.include_router(planejamento.router)
app.include_router(importar.router)
app.include_router(pagamentos.router)
app.include_router(perfil.router)
app.include_router(radar.router)
app.include_router(rascunhos.router)
app.include_router(laboratorio.router)


# ── pages ────────────────────────────────────────────────────────────────────────────────
PAINEL = WEB / "painel" / "index.html"       # a área do cliente (React, frontend/ → npm run build)
SEM_PAINEL = ("<!doctype html><meta charset=utf-8><title>Cenara</title><body style=\"font:15px system-ui;"
              "padding:40px\"><h1>Painel não compilado</h1><p>Rode <code>npm ci &amp;&amp; npm run build</code> na pasta "
              "<code>frontend</code> (veja docs/FRONTEND.md) e recarregue.</p>")


def page(name: str) -> FileResponse:
    return FileResponse(WEB / name, headers={"Cache-Control": "no-store"})


def painel():
    if not PAINEL.is_file():
        return HTMLResponse(SEM_PAINEL, status_code=200, headers={"Cache-Control": "no-store"})
    return FileResponse(PAINEL, headers={"Cache-Control": "no-store"})


@app.get("/")
@app.get("/criar")
@app.get("/videos")
@app.get("/video/{vid}")
@app.get("/ias")
async def root(request: Request, vid: str = ""):
    """App local: a área do cliente (criar vídeo, meus vídeos, publicações, configurações); o estúdio técnico de
    antes mora em /laboratorio/estudio (os endereços antigos levam até lá). Site (TSS_WEB=1): o aplicativo de sempre."""
    if hospedagem.ATIVO:
        return page("app/index.html")
    if request.url.path in ("/", "/criar"):
        return painel()
    return RedirectResponse("/laboratorio/estudio" + request.url.path, status_code=307)


@app.get("/meus-videos")
@app.get("/configuracoes")
@app.get("/meu-plano")
@app.get("/minha-conta")
@app.get("/publicacoes")
@app.get("/radar")
@app.get("/anuncio/{vid}")
async def cliente_paginas(vid: str = ""):
    if hospedagem.ATIVO:                       # o site não tem a área do cliente (ela fica só no computador)
        return error(404, "Not found")
    return painel()


@app.get("/{path:path}")
async def static(path: str):
    target = (WEB / path).resolve()
    if WEB.resolve() not in target.parents or not target.is_file():
        return error(404, "Not found")
    if path.startswith("painel/assets/"):     # nomes com hash do conteúdo: podem ficar no cache para sempre
        return FileResponse(target, headers={"Cache-Control": "public, max-age=31536000, immutable"})
    return FileResponse(target, headers={"Cache-Control": "no-cache"})   # always check for a newer copy, so a deploy shows at once


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    print(f"TikTok Shop Studio is running at http://{'localhost' if HOST == '0.0.0.0' else HOST}:{PORT}")
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
