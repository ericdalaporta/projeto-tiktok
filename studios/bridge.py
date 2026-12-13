"""The studios' model calls, in the shape they expect (a request object in, a JSON or audio response out), made through
the API provider. Pictures and videos they make also appear in your Assets."""

from __future__ import annotations

from types import SimpleNamespace

from fastapi.responses import JSONResponse, Response

import library
import context
from common import pick, route, split_model
from providers import ProviderError
from saving import collect_video, keep, publish_local

_lipsync_jobs: set[str] = set()


def _error(exc: ProviderError) -> JSONResponse:
    status = exc.status if 400 <= exc.status < 600 else 502
    return JSONResponse(status_code=status, content={"error": {"message": exc.message}})


async def _unpack(req) -> tuple:
    """(provider, key, body): a model of another provider ("fal:...") goes to that provider, with its own id."""
    api_user = req.state.api_user
    provider, key = api_user["provider"], api_user["key"]
    body = dict(await req.json())
    if split_model(body.get("model"))[0]:
        provider, key, body["model"] = route(context.cookies.get(), body["model"])
    if not key:
        raise ProviderError("Add your API key first.", 401)
    return provider, key, body


async def images(req, bg=None) -> JSONResponse:
    try:
        provider, key, body = await _unpack(req)
        creation = library.add_creation(provider=provider.id, mode="images", body=body, params=None, tool="studio",
                                        running=True)
        try:
            outputs = await provider.generate_image(key, await publish_local(provider, key, body, {}))
            urls = [await keep(o, "png") for o in outputs]
        except ProviderError as exc:
            library.finish_creation(creation, error=exc.message, status=exc.status)
            raise
        except Exception:
            library.finish_creation(creation, error="Generation failed")
            raise
        library.finish_creation(creation, media=urls)
    except ProviderError as exc:
        return _error(exc)
    return JSONResponse({"data": [{"url": u} for u in urls]})


async def video_create(req, bg=None) -> JSONResponse:
    try:
        provider, key, body = await _unpack(req)
        job_id = await provider.start_video(key, await publish_local(provider, key, body, {}))
    except ProviderError as exc:
        return _error(exc)
    library.add_creation(provider=provider.id, mode="video", body=body, params=None, tool="studio", job_id=job_id)
    default = req.state.api_user["provider"]
    return JSONResponse({"id": job_id if provider.id == default.id else f"{provider.id}:{job_id}", "status": "queued"})


async def video_status(job_id: str, req) -> JSONResponse:
    api_user = req.state.api_user
    provider, key, req_id = api_user["provider"], api_user["key"], job_id
    if split_model(job_id)[0]:
        provider, key, job_id = route(context.cookies.get(), job_id)
    if not key:   # the key was removed: leave the job as it is until there is one again
        return JSONResponse({"id": job_id, "status": "queued"})
    try:
        if job_id in _lipsync_jobs:
            status = await provider.lipsync_status(key, job_id)
            if status.state == "done":
                return JSONResponse({"id": job_id, "status": "completed",
                                     "data": [{"url": await keep(o, "mp4")} for o in status.outputs]})
            state = "failed" if status.state == "failed" else "queued"
            return JSONResponse({"id": job_id, "status": state, "error": status.error})
        result = await collect_video(provider, key, job_id)
        return JSONResponse({**result, "id": req_id} if "id" in result else result)
    except ProviderError as exc:
        return _error(exc)


async def speech(req, bg=None) -> Response:
    try:
        provider, key, body = await _unpack(req)
        output = await provider.speech(key, body.get("model"), body.get("voice"), body.get("input"))
    except ProviderError as exc:
        return _error(exc)
    return Response(content=output.content, media_type=output.content_type)


async def chat(req, bg=None) -> JSONResponse:
    try:
        api_user = req.state.api_user
        body = dict(await req.json())
        if not api_user["key"] and not split_model(body.get("model"))[0]:
            # the default provider has no key: the assistant answers with a connected provider's first text model
            provider, key = pick(context.cookies.get(), lambda p: bool(p.chat_models))
            body["model"] = provider.chat_models[0]
        else:
            provider, key, body = await _unpack(req)
        cache: dict = {}
        for message in body.get("messages") or []:
            for part in message["content"] if isinstance(message.get("content"), list) else []:
                if part.get("type") == "image_url":   # the model cannot read files on your computer
                    part["image_url"] = await publish_local(provider, key, dict(part["image_url"]), cache)
        status, data = await provider.chat(key, body)
    except ProviderError as exc:
        return _error(exc)
    return JSONResponse(status_code=status, content=data)


async def lipsync_create(req, bg=None) -> JSONResponse:
    try:
        provider, key, body = await _unpack(req)
        job_id = await provider.lipsync(key, await publish_local(provider, key, body, {}))
    except ProviderError as exc:
        return _error(exc)
    _lipsync_jobs.add(job_id)   # lip sync runs on the default provider: its ids carry no prefix
    return JSONResponse({"id": job_id, "status": "queued"})


def request_for(body: dict, api_user: dict) -> SimpleNamespace:
    async def json() -> dict:
        return body

    return SimpleNamespace(state=SimpleNamespace(api_user=api_user), headers={}, json=json)
