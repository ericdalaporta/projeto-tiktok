"""Connections (the hub's key page): connect, check, replace and remove the key of each provider.

Keys typed here are checked with the provider (a free call, never a generation) before they are kept. On this computer
they go to the key store (keystore.py: encrypted with your Windows account where available); on a shared server
(hosted mode) they stay in your browser's cookie, as before."""

from __future__ import annotations

import re
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

import hosted
import hub
import keystore
from common import COOKIE, error, json_body, key_source, seen_keys, seen_name
from providers import PROVIDERS, ProviderError

router = APIRouter()
KEY = re.compile(r"[\x21-\x7e]{8,400}")


def _provider(body_or_id) -> object:
    pid = body_or_id if isinstance(body_or_id, str) else str(body_or_id.get("provider") or "")
    provider = PROVIDERS.get(pid)
    if not provider:
        raise ProviderError("Unknown provider.", 404)
    return provider


async def _check(provider, key: str) -> tuple[bool | None, str]:
    """(True, "") works · (False, why) refused · (None, why) could not tell (offline, provider down)."""
    try:
        await provider.check_key(key)
        return True, ""
    except ProviderError as exc:
        return (False if exc.status in (400, 401, 402, 403) else None), exc.message


def _record(provider, key_or_source: str, ok, message: str) -> None:
    if key_or_source == "saved":
        keystore.mark(provider.id, ok, message)
    else:
        hub.checks[seen_name(provider.id)] = {"ok": ok, "message": message, "checked_at": int(time.time())}


@router.get("/studio/api/hub")
async def overview(request: Request):
    cookies = dict(request.cookies)
    return {"providers": await run_in_threadpool(hub.summary, cookies), "hosted": hosted.HOSTED}


@router.post("/studio/api/hub/key")
async def connect(request: Request):
    """Saves (or replaces) a provider's key once the provider accepts it."""
    body = await json_body(request)
    provider = _provider(body)
    key = str(body.get("key") or "").strip()
    if not KEY.fullmatch(key):
        return error(400, "Paste the whole API key.")
    ok, message = await _check(provider, key)
    if ok is False:
        return error(400, message or "The provider refused this key.")
    if ok is None and not body.get("save_unchecked"):
        return JSONResponse(status_code=503, content={"error": {
            "message": message or "Could not reach the provider to check the key.", "code": "unchecked"}})
    seen_keys[seen_name(provider.id)] = key
    response = JSONResponse({"ok": True, "checked": ok is True})
    if hosted.HOSTED:
        response.set_cookie(f"oh_key_{provider.id}", key, **COOKIE)
        _record(provider, "cookie", ok, message)
    else:
        keystore.put(provider.id, key)
        if ok is None:
            keystore.mark(provider.id, None, message or "Saved without checking.")
        if request.cookies.get(f"oh_key_{provider.id}"):   # the old cookie would win over the new key
            response.delete_cookie(f"oh_key_{provider.id}", path=COOKIE["path"])
    return response


@router.post("/studio/api/hub/check")
async def recheck(request: Request):
    provider = _provider(await json_body(request))
    key, source = key_source(dict(request.cookies), provider.id)
    if not key:
        return error(404, "This provider has no key.")
    ok, message = await _check(provider, key)
    _record(provider, source, ok, message)
    return {"ok": ok, "message": message}


@router.delete("/studio/api/hub/key/{provider_id}")
async def disconnect(request: Request, provider_id: str):
    provider = _provider(provider_id)
    _, source = key_source(dict(request.cookies), provider.id)
    keystore.remove(provider.id)
    seen_keys.pop(seen_name(provider.id), None)
    hub.checks.pop(seen_name(provider.id), None)
    response = JSONResponse({"ok": True, "still_from_env": source == "env"})
    response.delete_cookie(f"oh_key_{provider.id}", path=COOKIE["path"])
    return response


@router.post("/studio/api/hub/default")
async def make_default(request: Request):
    """The provider tried first (its model ids carry no prefix)."""
    provider = _provider(await json_body(request))
    response = JSONResponse({"ok": True})
    response.set_cookie("oh_provider", provider.id, **COOKIE)
    return response


@router.get("/studio/api/hub/chat-models")
async def chat_models(request: Request):
    return {"models": await run_in_threadpool(hub.chat_models, dict(request.cookies))}
