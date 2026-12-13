"""Which provider and key the current request uses; background jobs started by a request inherit it."""

from __future__ import annotations

import contextvars

from providers import DEFAULT, PROVIDERS

current: contextvars.ContextVar[tuple] = contextvars.ContextVar("studio_provider", default=(PROVIDERS[DEFAULT], ""))
# the request's cookies, so a model of another provider ("fal:...") finds its key (see common.route)
cookies: contextvars.ContextVar[dict] = contextvars.ContextVar("studio_cookies", default={})
