"""What every route needs: the current provider and key, and request helpers."""

from __future__ import annotations

import os

from fastapi import Request
from fastapi.responses import JSONResponse

import hosted
import keystore
from providers import DEFAULT, PROVIDERS, Provider, ProviderError
import library

# keys seen since the app started, so unfinished videos are collected even with the page closed
# (hosted: one entry per visitor and provider, named "<visitor>/<provider>")
seen_keys: dict[str, str] = {}
COOKIE = {"max_age": 365 * 24 * 3600, "httponly": True, "samesite": "strict", "secure": hosted.HOSTED,
          "path": hosted.BASE or "/"}


def seen_name(provider_id: str) -> str:
    return f"{library.tenant.get()}/{provider_id}" if hosted.HOSTED else provider_id


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"message": message}})


def key_required(provider_id: str = "") -> JSONResponse:
    """The page opens Connections (or the key box of `provider_id`) on this."""
    return JSONResponse(status_code=401, content={"error": {
        "message": "Add your API key in Settings first.", "code": "api_key_required", "provider": provider_id}})


def cookie_key(cookies: dict) -> str:
    """The key this browser has saved for its provider (or, without one, for the first provider it has a key for),
    without the server's own key."""
    provider = PROVIDERS.get(cookies.get("oh_provider", ""), PROVIDERS[DEFAULT])
    return cookies.get(f"oh_key_{provider.id}") or next(
        (cookies[f"oh_key_{pid}"] for pid in sorted(PROVIDERS) if cookies.get(f"oh_key_{pid}")), "")


def key_source(cookies: dict, provider_id: str) -> tuple[str, str]:
    """(key, where it came from: "cookie" | "saved" | "env" | "")."""
    provider = PROVIDERS[provider_id]
    if cookies.get(f"oh_key_{provider_id}"):
        return cookies[f"oh_key_{provider_id}"], "cookie"
    if hosted.HOSTED:
        return "", ""
    if (saved := keystore.get(provider_id)):
        return saved, "saved"
    if provider.key_env and (env := os.environ.get(provider.key_env, "")):
        return env, "env"
    return "", ""


def key_of(cookies: dict, provider_id: str) -> str:
    key = key_source(cookies, provider_id)[0]
    if key:
        seen_keys[seen_name(provider_id)] = key
    return key


def default_provider(cookies: dict) -> Provider:
    """The provider whose model ids carry no prefix (VideoRouter unless you picked another one)."""
    return PROVIDERS.get(cookies.get("oh_provider", ""), PROVIDERS[DEFAULT])


def provider_and_key(cookies: dict) -> tuple[Provider, str]:
    provider = default_provider(cookies)
    return provider, key_of(cookies, provider.id)


# ── several providers at once ────────────────────────────────────────────────────────────
# A model of any provider other than the default one travels as "<provider id>:<its own id>", e.g.
# "fal:fal-ai/flux/schnell". The prefix picks the provider and key; the provider gets its own id back.
SEP = ":"


def split_model(model: object) -> tuple[str, str]:
    """("fal", "fal-ai/flux/schnell") for a prefixed id, ("", model) otherwise."""
    text = str(model or "")
    head, sep, rest = text.partition(SEP)
    return (head, rest) if sep and head in PROVIDERS and rest else ("", text)


def public_id(provider: Provider, model: str, default: Provider) -> str:
    return model if provider.id == default.id or not model else f"{provider.id}{SEP}{model}"


def route(cookies: dict, model: object) -> tuple[Provider, str, str]:
    """(provider, key, the provider's own model id) for a model id the page sent."""
    pid, raw = split_model(model)
    provider = PROVIDERS[pid] if pid else default_provider(cookies)
    return provider, key_of(cookies, provider.id), raw


def route_request(request: Request, body: dict) -> tuple[Provider, str]:
    """Picks the provider from `body["model"]` and puts the provider's own id back in the body."""
    provider, key, raw = route(request.cookies, body.get("model"))
    if body.get("model"):
        body["model"] = raw
    return provider, key


def connected(cookies: dict) -> list[tuple[Provider, str]]:
    """Every provider with a key, the default one first."""
    first = default_provider(cookies)
    found = []
    for provider in sorted(PROVIDERS.values(), key=lambda p: (p.id != first.id, p.name.lower())):
        key = key_of(cookies, provider.id)
        if key:
            found.append((provider, key))
    return found


def pick(cookies: dict, able) -> tuple[Provider, str]:
    """The first connected provider for which `able(provider)` is true (the default one first, then the ones that say
    they have a free tier). Raises a 401 when none can."""
    ranked = sorted(connected(cookies), key=lambda pk: (pk[0].id != default_provider(cookies).id, not pk[0].free_tier))
    for provider, key in ranked:
        if able(provider):
            return provider, key
    raise ProviderError("Connect a provider that can do this in Connections (Settings).", 401)


def need_any(cookies: dict) -> tuple[Provider, str]:
    """The first connected provider and its key (for work that only needs to know whose it is)."""
    found = connected(cookies)
    if not found:
        raise ProviderError("Add your API key first.", 401)
    return found[0]


def current(request: Request) -> tuple[Provider, str]:
    return provider_and_key(request.cookies)


def need_key(request: Request) -> tuple[Provider, str]:
    provider, key = current(request)
    if not key:
        raise ProviderError("Add your API key first.", 401)
    return provider, key


async def json_body(request: Request) -> dict:
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise ProviderError("The request body must be a JSON object", 400)
    return body
