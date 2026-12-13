"""API providers. To add one, drop a module in this folder that defines `provider = YourProvider()`
(see `base.py` for what it has to do, `_kit.py` for shared helpers and `fal.py` for a short example).
The app routes every request by model id, so several providers work side by side (see `common.route`)."""

from __future__ import annotations

import importlib
import pkgutil

from .base import Provider, ProviderError

DEFAULT = "videorouter"
PROVIDERS: dict[str, Provider] = {}

for _module in pkgutil.iter_modules(__path__):
    if _module.name != "base" and not _module.name.startswith("_"):   # "_kit" and the like are helpers
        _found = importlib.import_module(f"{__name__}.{_module.name}").provider
        PROVIDERS[_found.id] = _found

__all__ = ["DEFAULT", "PROVIDERS", "Provider", "ProviderError"]
