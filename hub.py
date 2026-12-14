"""Conexões: cada provedor, se tem chave e como foi a última verificação dela (página de conexões do estúdio).
A verificação nunca gera nada: é uma chamada gratuita do provedor."""

from __future__ import annotations

import logging
from typing import Callable

from common import default_provider, key_source, seen_name
from providers import PROVIDERS, Provider, ProviderError

log = logging.getLogger("open-higgsfield")
# the last check of keys that are not in the key store (cookie or environment), by common.seen_name
checks: dict[str, dict] = {}


def _safe(provider: Provider, what: str, get: Callable, empty):
    try:
        return get()
    except ProviderError as exc:   # one provider that cannot load its list must not empty the others
        log.warning("%s: could not load %s: %s", provider.id, what, exc.message)
        return empty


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
