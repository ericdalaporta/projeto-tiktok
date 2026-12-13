"""The hub: the models of every connected provider in one list, each id telling which provider and key run it.

A model of the default provider keeps its own id; any other provider's model travels as "<provider id>:<its id>"
(see common.route). Adding a provider only needs a module in providers/: its catalog, voices, music and text models
show up here once it has a key."""

from __future__ import annotations

import logging
from typing import Callable

from common import connected, default_provider, key_source, public_id, seen_name
from providers import PROVIDERS, Provider, ProviderError

log = logging.getLogger("open-higgsfield")
# the last check of keys that are not in the key store (cookie or environment), by common.seen_name
checks: dict[str, dict] = {}


def overridden(provider: Provider, method: str) -> bool:
    """True when the provider implements `method` itself (the base class only refuses)."""
    return getattr(type(provider), method) is not getattr(Provider, method)


def sources(cookies: dict, able: Callable[[Provider], bool] = lambda p: True) -> list[tuple[Provider, str]]:
    """The providers whose models are offered: every connected one `able` accepts. While none is connected, the default
    one is offered without a key, so its list shows what a key unlocks (as before the hub)."""
    found = [(p, k) for p, k in connected(cookies) if able(p)]
    if not found and not connected(cookies):
        first = default_provider(cookies)
        if able(first):
            found = [(first, "")]
    return found


def _safe(provider: Provider, what: str, get: Callable, empty):
    try:
        return get()
    except ProviderError as exc:   # one provider that cannot load its list must not empty the others
        log.warning("%s: could not load %s: %s", provider.id, what, exc.message)
        return empty


def catalog(cookies: dict, kind: str) -> list[dict]:
    """Image or video models of every source. Rows with the same key (the same model) are merged, so one model offered
    by several providers shows each place and price."""
    default = default_provider(cookies)
    rows: dict[str, dict] = {}
    for provider, _ in sources(cookies, lambda p: kind in p.capabilities or p.id == default.id):
        for row in _safe(provider, f"{kind} models", lambda: provider.catalog(kind), []):
            hosts = [{**h, "slug": public_id(provider, h["slug"], default), "provider_id": provider.id}
                     for h in row.get("providers") or []]
            if row["key"] in rows:
                rows[row["key"]]["providers"].extend(hosts)
            else:
                rows[row["key"]] = {**row, "providers": hosts}
    return list(rows.values())


def chat_models(cookies: dict) -> list[dict]:
    """Text models of every connected provider: [{id, label, price, provider, provider_id}]."""
    default = default_provider(cookies)
    out = []
    for provider, _ in sources(cookies, lambda p: bool(p.chat_models) or "chat" in p.capabilities):
        for model in _safe(provider, "text models", provider.chat_catalog, []):
            out.append({**model, "id": public_id(provider, model["id"], default), "provider": provider.name,
                        "provider_id": provider.id})
    return out


def audio_part(cookies: dict, part: str) -> list[tuple[Provider, str, object]]:
    """(provider, key, its `audio()[part]`) for each source that has that part."""
    found = []
    for provider, key in sources(cookies, lambda p: bool(p.audio().get(part))):
        found.append((provider, key, provider.audio()[part]))
    return found


def speech_voices(cookies: dict) -> list[dict]:
    default = default_provider(cookies)
    return [{**v, "model": public_id(p, v["model"], default), "provider": p.name, "provider_id": p.id}
            for p, _, voices in audio_part(cookies, "speech_voices") for v in voices]


def music_options(cookies: dict) -> dict:
    default = default_provider(cookies)
    models, first = [], None
    for provider, _, music in audio_part(cookies, "music"):
        for model in music.get("models") or []:
            models.append({**model, "id": public_id(provider, model["id"], default), "provider_id": provider.id})
        first = first or (music.get("default") and public_id(provider, music["default"], default))
    return {"models": models, "default": first}


def changer(cookies: dict) -> tuple[Provider, str, dict] | None:
    """The voice changer offered: the default provider's when it has one and a key, else the first connected one's.
    Its model ids carry the provider prefix."""
    found = audio_part(cookies, "voice_changer")
    if not found:
        first = default_provider(cookies)
        if not first.audio().get("voice_changer"):
            return None
        found = [(first, "", first.audio()["voice_changer"])]
    provider, key, options = found[0]
    default = default_provider(cookies)
    return provider, key, {**options, "default_model": public_id(provider, options.get("default_model") or "", default),
                           "models": [{**m, "id": public_id(provider, m["id"], default)} for m in options.get("models") or []]}


def able_to(method: str, capability: str = "") -> Callable[[Provider], bool]:
    return lambda p: overridden(p, method) and (not capability or capability in p.capabilities or not p.capabilities)


def summary(cookies: dict) -> list[dict]:
    """Every provider for the Connections page: what it offers, whether it is connected and how its key was last checked."""
    import keystore
    import hosted

    default = default_provider(cookies)
    out = []
    for provider in sorted(PROVIDERS.values(), key=lambda p: (p.id != default.id, p.name.lower())):
        key, source = key_source(cookies, provider.id)
        saved = (keystore.info(provider.id) if source == "saved" and not hosted.HOSTED else
                 checks.get(seen_name(provider.id), {}) if key else {})
        audio = provider.audio()
        models = {
            "image": [r["label"] for r in _safe(provider, "image models", lambda: provider.catalog("image"), [])],
            "video": [r["label"] for r in _safe(provider, "video models", lambda: provider.catalog("video"), [])],
            "chat": [m["label"] for m in _safe(provider, "text models", provider.chat_catalog, [])],
            "speech": sorted({v["label"].split(" (")[0] for v in audio.get("speech_voices") or []}),
            "music": [m.get("label", m["id"]) for m in (audio.get("music") or {}).get("models") or []],
            "transcribe": list(provider.transcribe_models),
        }
        out.append({
            "id": provider.id, "name": provider.name, "site": provider.site, "key_url": provider.key_url,
            "placeholder": provider.key_placeholder, "capabilities": list(provider.capabilities),
            "free_tier": provider.free_tier, "tier_note": provider.tier_note, "default": provider.id == default.id,
            "connected": bool(key), "source": source, "key_hint": key[-4:] if key and len(key) > 8 else "",
            "status": {"ok": saved.get("ok"), "message": saved.get("message", ""), "checked_at": saved.get("checked_at")}
            if saved else {"ok": None, "message": "", "checked_at": None},
            "models": models,
        })
    return out
