#!/usr/bin/env python3
"""Open Higgsfield: a local AI image and video studio. Run `python app.py` and open http://localhost:8787."""

from __future__ import annotations

import asyncio
import logging
import os
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

import audio_routes
import comercial
import financeiro
import hub
import hub_routes
import tiktok_shop
import criador
import erros
import clipping
import vibe
import hosted
import hospedagem
import laboratorio
import library
import localgen
import portrait
from common import (COOKIE, connected, cookie_key, current, error, json_body, key_required, key_source, need_key,
                    public_id, route, seen_keys, seen_name, split_model)
from providers import DEFAULT, PROVIDERS, Provider, ProviderError
import studios_app
from saving import collect_video, keep, publish_local

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8787"))
LOOPBACK = HOST in ("127.0.0.1", "localhost", "::1")
WEB = Path(__file__).parent / "web"
YEAR = 365 * 24 * 3600
MAX_UPLOAD_BYTES = 200 * 1024 * 1024
POLL_SECONDS = float(os.environ.get("POLL_SECONDS", "15"))
log = logging.getLogger("open-higgsfield")

# what calls a model (and costs money): without a key the page is sent to Settings
AREA_DO_DONO = re.compile(r"^/(laboratorio(/|$)|api/lab/|api/v/)")
NEEDS_KEY = re.compile(
    r"^POST /studio/api/(generate/(lipsync|face-swap|face-swap-photo|ai-influencer)|pet-lipsync/(tts|song)|voices|voice-changer/convert|music/generate"
    r"|agent/sessions(/\d+/messages)?|ads/(generate|avatars/generate)|marketing/generate|shorts/(generate|script)"
    r"|faceless/(reference|channels(/\d+/(topics|episodes))?))$"
    r"|^GET /studio/api/shorts/voice-preview$")

# ── videos ───────────────────────────────────────────────────────────────────────────────
async def collector() -> None:
    while True:
        await asyncio.sleep(POLL_SECONDS)
        # hosted: the unfinished videos of every visitor whose key this process has seen, each in their own library
        for owner in ({name.split("/")[0] for name in list(seen_keys)} if hosted.HOSTED else {""}):
            library.tenant.set(owner)
            for creation in library.pending_jobs():
                provider = PROVIDERS.get(creation["provider"])
                key = seen_keys.get(seen_name(creation["provider"])) or (
                    provider and not hosted.HOSTED and key_source({}, provider.id)[0])
                if not provider or not key:
                    continue
                try:
                    await collect_video(provider, key, creation["job_id"])
                except Exception as exc:  # noqa: BLE001 — one job must not stop the others
                    log.warning("could not check a video job: %s", exc)


@asynccontextmanager
async def lifespan(_: FastAPI):
    library.init()
    studios_app.init(f"http://127.0.0.1:{PORT}")
    library.ensure_tenant(hosted.NO_KEY)
    apagadas = await asyncio.to_thread(criador.limpar_temporarios)    # sobras de uma execução fechada no meio
    if apagadas:
        log.warning("removed %s stale temporary folders", apagadas)
    task = asyncio.create_task(collector())
    limpeza = asyncio.create_task(criador.limpeza()) if hospedagem.ATIVO else None
    yield
    task.cancel()
    if limpeza:
        limpeza.cancel()


app = FastAPI(title="Open Higgsfield", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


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
                and request.url.path not in ("/studio/api/key", "/studio/api/hub/key")):
            return key_required()
    if NEEDS_KEY.match(f"{request.method} {request.url.path}") and not connected(request.cookies):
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


@app.exception_handler(financeiro.Recusa)
async def recusa(_: Request, exc: financeiro.Recusa):
    return error(exc.status, exc.mensagem)            # só a frase simples; o motivo interno fica no laboratório


@app.exception_handler(hospedagem.Recusado)
async def recusado(_: Request, exc: hospedagem.Recusado):
    return error(exc.status, exc.mensagem)


@app.get("/saude")
async def saude():
    ffmpeg, ffprobe = criador.ffmpeg_ok(), criador.ffprobe_ok()
    return {"ok": ffmpeg and ffprobe, "ffmpeg": ffmpeg, "ffprobe": ffprobe}


@app.exception_handler(library.LibraryError)
async def library_error(_: Request, exc: library.LibraryError):
    return error(exc.status, exc.message)


# ── key ──────────────────────────────────────────────────────────────────────────────────
@app.get("/studio/api/providers")
async def providers(request: Request):
    provider, key = current(request)
    return {"current": provider.id, "has_key": bool(key), "key_hint": key[-4:] if key else "",
            "connected": [p.id for p, _ in connected(request.cookies)],
            "from_env": bool(key) and not request.cookies.get(f"oh_key_{provider.id}"), "providers": [
        {"id": p.id, "name": p.name, "key_url": p.key_url, "placeholder": p.key_placeholder}
        for p in sorted(PROVIDERS.values(), key=lambda p: (p.id != DEFAULT, p.name))]}


@app.post("/studio/api/key")
async def set_key(request: Request):
    body = await json_body(request)
    provider = PROVIDERS.get(str(body.get("provider") or DEFAULT))
    key = str(body.get("key") or "").strip()
    if not provider or not re.fullmatch(r"[\x21-\x7e]{8,300}", key):
        return error(400, "Paste your API key.")
    await provider.check_key(key)
    response = JSONResponse({"ok": True})
    for name, value in (("oh_provider", provider.id), (f"oh_key_{provider.id}", key)):
        response.set_cookie(name, value, **COOKIE)
    return response


@app.delete("/studio/api/key")
async def forget_key(request: Request):
    provider, _ = current(request)
    seen_keys.pop(seen_name(provider.id), None)
    response = JSONResponse({"ok": True})
    response.delete_cookie(f"oh_key_{provider.id}", path=COOKIE["path"])
    return response


# ── models ───────────────────────────────────────────────────────────────────────────────
@app.get("/studio/api/catalog")
async def catalog(request: Request, kind: str = "video", local: bool = False):
    models = await run_in_threadpool(hub.catalog, dict(request.cookies), kind)
    # only the create page asks for local models: the studios' pickers cannot run them
    return {"models": localgen.add_to_catalog(models, kind) if local and not hosted.HOSTED else models}


@app.get("/studio/api/local/models/{name}")
async def local_model(name: str):
    if hosted.HOSTED or f"local/{name}" not in localgen.MODELS:
        return error(404, "No such local model")
    return localgen.status(f"local/{name}")


@app.post("/studio/api/local/wan2gp")
async def set_wan2gp(request: Request):
    if hosted.HOSTED:
        return error(404, "Wan2GP runs on your own computer: use the desktop app.")
    where = str((await json_body(request)).get("target") or "")
    await localgen.wan2gp.save(where)
    return {"target": localgen.wan2gp.target()}


@app.post("/studio/api/local/engine/install")
async def install_local_engine():
    localgen.start_engine_install()
    return localgen.engine_status()


@app.post("/studio/api/local/models/{name}/download")
async def download_local_model(name: str):
    if hosted.HOSTED:
        return error(404, "No such local model")
    localgen.start_download(f"local/{name}")
    return localgen.status(f"local/{name}")


@app.get("/studio/api/task-pin-caps")
async def task_pin_caps(request: Request):
    return current(request)[0].options()


@app.get("/studio/api/{tool}-video/models")
async def tool_models(request: Request, tool: str):
    return {"models": current(request)[0].tool_models(tool)}


@app.get("/studio/api/act/examples")
async def act_examples():
    return {"examples": []}


@app.get("/studio/api/elements")
async def elements():
    return {"elements": []}


@app.get("/studio/api/estimate")
async def estimate(request: Request):
    if localgen.is_local(request.query_params.get("model")):
        return {"available": False}
    query = dict(request.query_params)
    provider, key, query["model"] = route(request.cookies, query.get("model"))
    if not key:
        return {"available": False}
    try:
        return await provider.estimate(key, query)
    except ProviderError:
        return {"available": False}


# ── generating ───────────────────────────────────────────────────────────────────────────
TOOL_ONLY = ("input_video_url", "input_audio_url", "scale_factor", "character_orientation")


def reuse_params(mode: str, body: dict) -> Optional[dict]:
    """What the "Reuse" button puts back into the composer."""
    if not body.get("model") or any(body.get(k) for k in TOOL_ONLY):
        return None

    def refs(kind: str) -> list:
        return [r[kind]["url"] for r in body.get("input_references") or []
                if isinstance(r, dict) and r.get("type") == kind and r.get(kind, {}).get("url")]

    out = {k: body.get(k) for k in ("model", "aspect_ratio", "resolution", "prompt_extend")}
    out["image_refs"] = refs("image_url")
    if mode == "images":
        return {**out, **{k: body.get(k) for k in ("n", "quality", "size", "output_format", "background")}}
    out.update({k: body.get(k) for k in ("duration_secs", "task_type", "seed", "generate_audio", "start_image_url",
                                         "end_image_url")})
    out.update(auto_upscale=bool(body.get("auto_upscale")), draft=bool(body.get("draft")),
               video_refs=refs("video_url"), audio_refs=refs("audio_url"),
               start_image=out.pop("start_image_url"), end_image=out.pop("end_image_url"))
    return out


# The Remix panel's models. Some are shared with Motion Control (which sends the photo as the start frame) and with
# Edit Video (told apart by the sentence the Remix panel always sends first).
REMIX_MODELS = ("higgsfield/genjutsu-motion-transfer", "higgsfield/genjutsu-light-motion-transfer",
                "higgsfield/genjutsu-object-swap", "atlascloud/wan-2.2-animate-mix-std",
                "atlascloud/wan-2.2-animate-mix-pro", "wavespeed/seedance-2.0-edit")
REMIX_PROMPT = "Replace the person or object in the video with the one in the reference image."


def is_remix(body: dict) -> bool:
    model = str(body.get("model") or "")
    if model not in REMIX_MODELS or body.get("start_image_url") or not body.get("input_video_url"):
        return False
    return model != "wavespeed/seedance-2.0-edit" or str(body.get("prompt") or "").startswith(REMIX_PROMPT)


def tool_of(provider: Provider, mode: str, body: dict) -> str:
    """Which tool tab's list a creation belongs to ("" = only the main gallery)."""
    model = str(body.get("model") or "")
    if mode == "images":
        if body.get("studio_tool") in portrait.TOOLS.values():
            return body["studio_tool"]
        return "upscale_image" if model == "fal/clarity-upscaler" else ""

    def listed(tool: str) -> bool:
        return any(row.get("slug") == model for row in provider.tool_models(tool))

    has_video = bool(body.get("input_video_url")) or any(
        isinstance(r, dict) and r.get("type") == "video_url" for r in body.get("input_references") or [])
    if body.get("studio_tool") == "edit_video":   # the Edit Video card says so: some models are also Remix / Motion Control models
        return "edit_video"
    if is_remix(body):
        return "remix"
    if listed("upscale"):
        return "upscale_video"
    if body.get("task_type") == "extend" or (listed("extend") and body.get("input_video_url")):
        return "extend_video"
    if re.search(r"motion-control|animate-(move|mix)", model):
        return "motion_control"
    if body.get("task_type") == "edit" or (listed("edit") and has_video):
        return "edit_video"
    return ""


@app.post("/studio/api/generate/image")
async def generate_image(request: Request):
    body = await json_body(request)
    if localgen.is_local(body.get("model")):
        return await make_image(current(request)[0], "", body)
    provider, key, raw = route(request.cookies, body.get("model"))
    return await make_image(provider, key, body, raw)


async def make_image(provider: Provider, key: str, body: dict, raw: Optional[str] = None):
    """`body["model"]` is the id the page sent (kept for Reuse); `raw` the provider's own id when it differs."""
    local = localgen.is_local(body.get("model"))
    if not local and not key:
        return key_required(provider.id)
    creation = library.add_creation(provider=localgen.PROVIDER_ID if local else provider.id, mode="images", body=body,
                                    running=True, params=reuse_params("images", body),
                                    tool="" if local else tool_of(provider, "images", body))
    body.pop("studio_tool", None)           # the page's own label, not for the provider
    try:
        if local:
            outputs = await localgen.generate_image(body)
        else:
            sent = {**body, "model": raw} if raw else body
            outputs = await provider.generate_image(key, await publish_local(provider, key, sent, {}))
        urls = [await keep(o, "png") for o in outputs]
    except ProviderError as exc:
        library.finish_creation(creation, error=exc.message, status=exc.status)
        raise
    except Exception:
        library.finish_creation(creation, error="Generation failed")
        raise
    library.finish_creation(creation, media=urls)
    return {"data": [{"url": u} for u in urls]}


def portrait_error(provider: Provider, key: str, built):
    """AI Influencer and photo Face Swap send only option ids and photo links; `built` is the request or a refusal."""
    if not key:
        return key_required(provider.id)
    if provider.id != "videorouter":
        return error(400, "AI Influencer and Face Swap run on VideoRouter. Pick it in Settings.")
    return error(400, built) if isinstance(built, str) else None


@app.post("/studio/api/generate/ai-influencer")
async def generate_ai_influencer(request: Request):
    provider, key = current(request)
    sent = await json_body(request)
    built = portrait.influencer_request(sent if isinstance(sent, dict) else {})
    return portrait_error(provider, key, built) or await make_image(provider, key, built)


@app.post("/studio/api/generate/face-swap-photo")
async def generate_face_swap_photo(request: Request):
    provider, key = current(request)
    sent = await json_body(request)
    built = portrait.face_swap_request(sent if isinstance(sent, dict) else {})
    return portrait_error(provider, key, built) or await make_image(provider, key, built)


@app.get("/studio/api/face-swap-photo/price")
async def face_swap_photo_price(request: Request, model: str = ""):
    provider, key = current(request)
    if not key or model not in portrait.PORTRAIT_MODELS or provider.id != "videorouter":
        return {"available": False}
    try:
        return await provider.estimate(key, {"kind": "image", "model": model, "n": "1", **portrait.swap_shape(model, None, None)})
    except ProviderError:
        return {"available": False}


@app.get("/studio/api/video-eta")
async def video_eta():
    return {"seconds": None}


_local_videos: set[asyncio.Task] = set()       # keeps the running tasks from being garbage collected


async def make_local_video(creation: str, job: dict) -> None:
    try:
        output = await localgen.generate_video(job)
        library.finish_creation(creation, media=[await keep(output, "mp4")])
    except ProviderError as exc:
        library.finish_creation(creation, error=exc.message, status=exc.status)
    except Exception:  # noqa: BLE001 — the page must learn that it failed
        log.exception("local video failed")
        library.finish_creation(creation, error="Generation failed")


def start_local_video(body: dict) -> dict:
    job = localgen.video_job(body, library.file_path)
    job_id = "local-" + uuid.uuid4().hex
    creation = library.add_creation(provider=localgen.PROVIDER_ID, mode="video", body=body, running=True,
                                    job_id=job_id, params=reuse_params("video", body), tool="")
    task = asyncio.create_task(make_local_video(creation, job))
    _local_videos.add(task)
    task.add_done_callback(_local_videos.discard)
    return {"id": job_id, "status": "queued"}


def local_video_status(job_id: str):
    creation = library.creation_by_job(localgen.PROVIDER_ID, job_id)
    if not creation:
        return error(404, "That video is not in your library")
    if creation["media"]:
        return {"id": job_id, "status": "completed", "data": [{"url": u} for u in creation["media"]]}
    if creation["status"] >= 400:
        return {"id": job_id, "status": "failed", "error": creation["error"]}
    return {"id": job_id, "status": "queued"}


@app.post("/studio/api/generate/video")
async def generate_video(request: Request):
    body = await json_body(request)
    if localgen.is_local(body.get("model")):
        return start_local_video(body)
    provider, key, raw = route(request.cookies, body.get("model"))
    if not key:
        return key_required(provider.id)
    record = {"provider": provider.id, "mode": "video", "body": body, "params": reuse_params("video", body),
              "tool": tool_of(provider, "video", body)}
    try:
        job_id = await provider.start_video(key, await publish_local(provider, key, {**body, "model": raw}, {}))
    except ProviderError as exc:
        library.add_creation(**record, status=exc.status, error=exc.message)
        raise
    library.add_creation(**record, job_id=job_id)
    # another provider's job travels with its prefix, like its models
    return {"id": public_id(provider, job_id, hub.default_provider(request.cookies)), "status": "queued"}


@app.get("/studio/api/generate/video/{job_id:path}")
async def video_status(request: Request, job_id: str):
    if job_id.startswith("local-"):
        return local_video_status(job_id)
    pid, raw = split_model(job_id)
    provider, key, _ = route(request.cookies, f"{pid}:x" if pid else "")
    if not key:
        return key_required(provider.id)
    creation = library.creation_by_job(provider.id, raw)
    if not creation:
        return error(404, "That video is not in your library")
    result = await collect_video(provider, key, raw)
    return {**result, "id": job_id} if isinstance(result, dict) and "id" in result else result


# ── lip sync and face swap ───────────────────────────────────────────────────────────────
async def start_tool_job(provider: Provider, key: str, start, tool: str, body: dict, prompt: str) -> dict:
    record = {"provider": provider.id, "mode": "video", "body": {"model": body["model"], "prompt": prompt},
              "params": None, "tool": tool}
    try:
        job_id = await start(key, await publish_local(provider, key, body, {}))
    except ProviderError as exc:
        library.add_creation(**record, status=exc.status, error=exc.message)
        raise
    library.add_creation(**record, job_id=job_id)
    return {"id": job_id, "status": "queued"}


@app.post("/studio/api/generate/lipsync")
async def generate_lipsync(request: Request):
    provider, key = need_key(request)
    body = await json_body(request)
    if not body.get("model"):
        return error(400, "Pick a model.")
    return await start_tool_job(provider, key, provider.lipsync, "lip_sync", body, str(body.get("prompt") or ""))


@app.get("/studio/api/face-swap/examples")
async def face_swap_examples():
    return {"videos": [], "faces": []}


@app.post("/studio/api/generate/face-swap")
async def generate_face_swap(request: Request):
    provider, key = need_key(request)
    body = await json_body(request)
    if body.get("source_face_consent") is not True:
        return error(400, "Confirm you have the right to use this face.")
    body.setdefault("model", "segmind/hyperswap-video-faceswap")
    return await start_tool_job(provider, key, provider.face_swap, "face_swap", body, "Face swap")


@app.get("/studio/api/generate/lipsync/{job_id:path}")
@app.get("/studio/api/generate/face-swap/{job_id:path}")
async def tool_job_status(request: Request, job_id: str):
    return await video_status(request, job_id)


# ── library ──────────────────────────────────────────────────────────────────────────────
@app.get("/studio/api/workflows")
async def workflows_list():
    return {"workflows": library.list_workflows()}


@app.post("/studio/api/workflows")
async def workflows_save(request: Request):
    body = await json_body(request)
    workflow_id = body.get("id")
    if workflow_id is not None and not isinstance(workflow_id, int):
        return error(400, "Bad workflow id.")
    return {"id": library.save_workflow(workflow_id, body.get("name"), body.get("steps"))}


@app.delete("/studio/api/workflows/{workflow_id}")
async def workflows_delete(workflow_id: int):
    library.delete_workflow(workflow_id)
    return {"ok": True}


AUDIO_MODES = ("audio_speech", "audio_music", "audio_voice_change")
PAGE_TITLES = {"face_swap_image": "Face Swap", "ai_influencer": "AI Influencer"}   # the card says what the tool is, not its fixed prompt


@app.get("/studio/api/history")
async def history(limit: int = 60, offset: int = 0, tool: str = "", kind: str = "", q: str = "", job: str = "",
                  audio: bool = False):
    if job:    # one creation, by its id or its job id: a card that just finished asks for its saved row
        one = library.creation_by_id(job)
        rows = [one] if one else []
    else:
        # `audio=1` (My creations) adds speech, music and voice changes; `kind=audio` lists only those
        modes = AUDIO_MODES if kind == "audio" else ("images", "video", *AUDIO_MODES) if audio else ("images", "video")
        rows = library.list_creations(limit=max(1, min(limit, 200)), offset=max(0, offset), tool=tool,
                                      kind="" if kind == "audio" else kind, query=q, modes=modes)
    return {"items": [{
        "trace_id": r["id"], "request_id": None, "ts": r["ts"], "mode": r["mode"], "model": r["model"],
        "status": r["status"], "media_urls": r["media"], "video_id": r["job_id"], "running": bool(r["running"]),
        "prompt": PAGE_TITLES.get(r["tool"]) or r["prompt"], "error": r["error"], "params": r["params"], "from_studio": True, "sensitive": False,
    } for r in rows]}


@app.get("/studio/api/history/running")
async def history_running():
    return {"ids": library.running_ids()}


@app.post("/studio/api/uploads")
async def upload(file: UploadFile, drive: Optional[bool] = Form(None), folder_id: str = Form("")):
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    guessed = library.TYPES.get(Path(file.filename or "").suffix.lstrip(".").lower())
    if content_type not in library.EXTENSIONS:
        content_type = guessed or content_type
    if content_type not in library.EXTENSIONS:       # a fixed list: nothing a browser would run (no SVG, no HTML)
        return error(400, "Add an image, video or audio file.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        return error(400, "Files can be at most 200 MB.")
    url = library.save_file(content, content_type)
    media_type = content_type.split("/")[0]
    library.add_upload(url, media_type, file.filename, drive is True, folder_id or None)
    return {"url": url, "media_type": media_type}


@app.get("/studio/api/uploads")
async def list_uploads(limit: int = 60, offset: int = 0, drive: bool = False, folder: str = "", q: str = ""):
    return {"items": library.list_uploads(limit=max(1, min(limit, 200)), offset=max(0, offset), drive=drive,
                                          folder=folder, query=q)}


@app.patch("/studio/api/uploads/{upload_id}")
async def move_upload(request: Request, upload_id: int):
    library.move_upload(upload_id, (await json_body(request)).get("folder_id") or None)
    return {"ok": True}


@app.delete("/studio/api/uploads/{upload_id}")
async def delete_upload(upload_id: int):
    library.delete_upload(upload_id)
    return {"ok": True}


@app.get("/studio/api/folders")
async def list_folders():
    return {"folders": library.list_folders()}


@app.post("/studio/api/folders")
async def create_folder(request: Request):
    body = await json_body(request)
    return library.create_folder(body.get("name"), body.get("parent_id"))


@app.patch("/studio/api/folders/{folder_id}")
async def update_folder(request: Request, folder_id: str):
    return library.update_folder(folder_id, await json_body(request))


@app.delete("/studio/api/folders/{folder_id}")
async def delete_folder(folder_id: str):
    library.delete_folder(folder_id)
    return {"ok": True}


@app.get("/files/{name}")
async def files(name: str):
    path = library.file_path(name)
    if not path or not hospedagem.pode_usar(name):        # site: só a sessão dona do arquivo (os outros veem 404)
        return error(404, "Not found")
    cache = "private, max-age=3600" if hospedagem.ATIVO else "private, max-age=31536000"   # o site apaga em TTL_HORAS
    return FileResponse(path, media_type=library.content_type_of(path),
                        headers={"Content-Security-Policy": "sandbox", "Cache-Control": cache})


app.include_router(audio_routes.router)
app.include_router(hub_routes.router)
app.include_router(tiktok_shop.router)
app.include_router(criador.router)
app.include_router(clipping.router)
app.include_router(vibe.router)
app.include_router(studios_app.router)
app.include_router(comercial.router)
app.include_router(laboratorio.router)


# ── pages ────────────────────────────────────────────────────────────────────────────────
def page(name: str) -> FileResponse:
    return FileResponse(WEB / name, headers={"Cache-Control": "no-store"})


@app.get("/settings")
async def settings_page():
    return page("pages/settings.html")


@app.get("/studio/apps")
async def apps_page():
    return page("pages/apps.html")


@app.get("/studio/mcp-cli")
async def mcp_cli_page():
    return page("pages/mcp-cli.html")


@app.get("/oh.py")
async def oh_script():
    """The command line tool and MCP server, so the page can hand it out (the desktop app has no source tree)."""
    return FileResponse(Path(__file__).parent / "oh.py", media_type="text/x-python", filename="oh.py")


@app.get("/studio/influencer")
async def influencer_page():
    return RedirectResponse("/studio?kind=image&tab=ai_influencer")


@app.get("/studio/vibe-motion")
async def vibe_page():
    return page("pages/vibe-motion.html")


@app.get("/studio/clipping")
async def clipping_page():
    return page("pages/clipping.html")


@app.get("/studio/workflows")
async def workflows_page():
    return page("pages/workflows.html")


@app.get("/")
@app.get("/criar")
@app.get("/videos")
@app.get("/video/{vid}")
@app.get("/ias")
@app.get("/configuracoes")
async def root(request: Request, vid: str = ""):
    """App local: a área do cliente (criar vídeo, meus vídeos, meu plano, minha conta); o estúdio técnico de antes
    mora em /laboratorio/estudio (os endereços antigos levam até lá). Site (TSS_WEB=1): o aplicativo de sempre."""
    if hospedagem.ATIVO:
        return page("app/index.html")
    if request.url.path in ("/", "/criar"):
        return page("cliente/index.html")
    return RedirectResponse("/laboratorio/estudio" + request.url.path, status_code=307)


@app.get("/meus-videos")
@app.get("/meu-plano")
@app.get("/minha-conta")
@app.get("/anuncio/{vid}")
async def cliente_paginas(vid: str = ""):
    return page("cliente/index.html")


@app.get("/studio")
async def studio_home(request: Request):
    """The start page ("What do you want to create?"). With a query (?kind=, ?tab=, ?model=...) it is the full create
    page, so every old link and the Windows launcher keep working."""
    return page("index.html" if request.query_params else "pages/home.html")


@app.get("/studio/create/image")
async def create_image_page():
    return page("pages/create-image.html")


@app.get("/studio/library")
async def library_page():
    return page("pages/library.html")


@app.get("/studio/tiktok-shop")
async def tiktok_shop_page():
    return page("pages/tiktok-shop.html")


@app.get("/studio/integrations")
async def integrations_page():
    return page("pages/integrations.html")


@app.get("/studio/tools")
async def tools_page():
    return page("pages/tools.html")


@app.get("/studio/assets")
@app.get("/studio/tools/{tool}")
async def studio(tool: str = ""):
    return page("index.html")


@app.get("/studio/agent")
@app.get("/studio/agent/{session_id}")
async def agent_page(session_id: str = ""):
    return page("pages/agent.html")


@app.get("/ads-studio")
async def ads_page():
    return page("pages/ads.html")


@app.get("/marketing-studio")
async def marketing_page():
    return page("pages/marketing.html")


@app.get("/shorts-studio")
async def shorts_page():
    return page("pages/shorts.html")


@app.get("/faceless-studio")
@app.get("/faceless-studio/{channel_id:int}")
async def faceless_page(channel_id: int = 0):
    return page("pages/faceless.html")


@app.get("/samples/shorts-preset-{number:int}.mp4")
async def shorts_preview(number: int):
    """Preset preview clips are large, so they are played from VideoRouter instead of being shipped with the app."""
    return RedirectResponse(f"https://videorouter.sh/samples/shorts-preset-{number}.mp4")


@app.get("/{path:path}")
async def static(path: str):
    target = (WEB / path).resolve()
    if WEB.resolve() not in target.parents or not target.is_file():
        return error(404, "Not found")
    return FileResponse(target, headers={"Cache-Control": "no-cache"})   # always check for a newer copy, so a deploy shows at once


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    print(f"Open Higgsfield is running at http://{'localhost' if HOST == '0.0.0.0' else HOST}:{PORT}")
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
