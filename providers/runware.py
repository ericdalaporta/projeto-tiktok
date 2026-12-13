"""Runware (https://runware.ai): low-cost FLUX and SDXL pictures with your own key; new accounts get trial credits.
Every call is a list of tasks posted to one endpoint. API reference: https://runware.ai/docs/en/getting-started"""

from __future__ import annotations

import uuid

from . import _kit as kit
from .base import Output, Provider, ProviderError

API = "https://api.runware.ai/v1"
NAME = "Runware"
RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"]


class Runware(Provider):
    id = "runware"
    name = NAME
    key_env = "RUNWARE_API_KEY"
    key_url = "https://my.runware.ai/keys"
    capabilities = ("image",)
    tier_note = "Billed per picture from your Runware balance (new accounts get trial credits)."
    site = "https://runware.ai"

    def __init__(self) -> None:
        # prices from runware.ai/pricing at 1024x1024 and the default steps
        self._images = [
            kit.image_row(NAME, "runware:100@1", "FLUX.1 schnell", "Black Forest Labs", price=0.0013, ratios=RATIOS,
                          key="flux1schnell"),
            kit.image_row(NAME, "runware:101@1", "FLUX.1 dev", "Black Forest Labs", price=0.0038, ratios=RATIOS,
                          key="flux1dev"),
        ]

    def catalog(self, kind: str) -> list[dict]:
        return self._images if kind == "image" else []

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}"}

    async def _tasks(self, key: str, tasks: list[dict]) -> list[dict]:
        data = await kit.ok_json(NAME, "POST", API, headers=self._headers(key), json=tasks)
        if data.get("errors"):
            first = data["errors"][0]
            raise ProviderError(f"{NAME}: {first.get('message') or first.get('code') or 'request failed'}", 400)
        return data.get("data") or []

    async def check_key(self, key: str) -> None:
        # the "authentication" task opens a session and costs nothing
        await self._tasks(key, [{"taskType": "authentication", "apiKey": key}])

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        width, height = kit.size_for(kit.ratio_of(body), multiple=64)
        task = {"taskType": "imageInference", "taskUUID": str(uuid.uuid4()), "model": body["model"],
                "positivePrompt": body.get("prompt") or "", "width": min(width, 2048), "height": min(height, 2048),
                "numberResults": max(1, min(int(body.get("n") or 1), 4)), "outputType": "URL", "outputFormat": "PNG",
                "includeCost": True}
        items = await self._tasks(key, [task])
        return [Output(url=item["imageURL"]) for item in items if item.get("imageURL")]


provider = Runware()
