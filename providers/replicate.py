"""Replicate (https://replicate.com): run published models, billed per use or per second of hardware.
Uses the official predictions API (https://replicate.com/docs/reference/http)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from . import _kit as kit
from .base import Output, Provider, ProviderError, VideoStatus

API = "https://api.replicate.com/v1"
NAME = "Replicate"
RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"]

IMAGES = [  # (model, label, creator, USD per picture from the model page, references)
    ("black-forest-labs/flux-schnell", "FLUX.1 [schnell]", "Black Forest Labs", 0.003, 0),
    ("black-forest-labs/flux-dev", "FLUX.1 [dev]", "Black Forest Labs", 0.025, 0),
    ("black-forest-labs/flux-1.1-pro", "FLUX1.1 [pro]", "Black Forest Labs", 0.04, 0),
    ("ideogram-ai/ideogram-v3-turbo", "Ideogram 3.0 Turbo", "Ideogram", 0.03, 0),
    ("black-forest-labs/flux-kontext-pro", "FLUX.1 Kontext [pro]", "Black Forest Labs", 0.04, 1),
]
VIDEOS = [  # (model, label, creator, durations, image-to-video, image field)
    ("wan-video/wan-2.2-t2v-fast", "Wan 2.2 (fast)", "Alibaba", [5], False, ""),
    ("minimax/hailuo-02", "Hailuo 02", "MiniMax", [6, 10], False, ""),
    ("kwaivgi/kling-v2.1", "Kling 2.1", "Kuaishou", [5, 10], True, "start_image"),
]


class Replicate(Provider):
    id = "replicate"
    name = NAME
    key_env = "REPLICATE_API_TOKEN"
    key_url = "https://replicate.com/account/api-tokens"
    key_placeholder = "r8_..."
    capabilities = ("image", "video")
    tier_note = "Billed per use from your Replicate account; the price of each model is on its page."
    site = "https://replicate.com"

    def __init__(self) -> None:
        self._images = [kit.image_row(NAME, m, l, c, price=p, refs=r, text=not r, ratios=RATIOS) for m, l, c, p, r in IMAGES]
        self._videos = [kit.video_row(NAME, m, l, c, durations=d, image=i, text=not i, ratios=["16:9", "9:16", "1:1"])
                        for m, l, c, d, i, _ in VIDEOS]

    def catalog(self, kind: str) -> list[dict]:
        return self._images if kind == "image" else self._videos if kind == "video" else []

    def video_caps(self, slug: str) -> dict:
        return kit.caps_from(self._videos, slug)

    def _headers(self, key: str, wait: bool = False) -> dict:
        return {"Authorization": f"Bearer {key}", **({"Prefer": "wait=55"} if wait else {})}

    async def check_key(self, key: str) -> None:
        await kit.ok_json(NAME, "GET", f"{API}/account", headers=self._headers(key))

    async def publish_file(self, key: str, path: Path, content_type: str) -> str:
        return kit.data_url(path, content_type)       # Replicate accepts data URIs for file inputs

    async def _predict(self, key: str, model: str, data: dict, wait: bool) -> dict:
        return await kit.ok_json(NAME, "POST", f"{API}/models/{model}/predictions", headers=self._headers(key, wait),
                                 json={"input": data})

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        model = body["model"]
        data: dict = {"prompt": body.get("prompt") or "", "aspect_ratio": kit.nearest(kit.ratio_of(body), dict.fromkeys(RATIOS))}
        if "flux-schnell" in model or "flux-dev" in model:
            data["num_outputs"] = max(1, min(int(body.get("n") or 1), 4))
        if "kontext" in model:
            refs = kit.ref_urls(body)
            if not refs:
                raise ProviderError("Add a reference picture for this model.", 400)
            data["input_image"] = refs[0]
        prediction = await self._predict(key, model, data, wait=True)
        for _ in range(180):
            if prediction.get("status") in ("succeeded", "failed", "canceled"):
                break
            await asyncio.sleep(1)
            prediction = await kit.ok_json(NAME, "GET", f"{API}/predictions/{prediction['id']}", headers=self._headers(key))
        if prediction.get("status") != "succeeded":
            raise ProviderError(str(prediction.get("error") or f"{NAME} did not finish the picture."))
        output = prediction.get("output")
        urls = output if isinstance(output, list) else [output] if output else []
        if not urls:
            raise ProviderError("No image was returned")
        return [Output(url=u) for u in urls if isinstance(u, str)]

    async def start_video(self, key: str, body: dict) -> str:
        model = body["model"]
        entry = next((v for v in VIDEOS if v[0] == model), None)
        data: dict = {"prompt": body.get("prompt") or ""}
        if entry and len(entry[3]) > 1 and body.get("duration_secs"):
            data["duration"] = int(round(float(body["duration_secs"])))
        if entry and entry[5]:
            refs = kit.ref_urls(body)
            if not refs:
                raise ProviderError("Add the picture to animate.", 400)
            data[entry[5]] = refs[0]
        prediction = await self._predict(key, model, data, wait=False)
        return prediction["id"]

    async def video_status(self, key: str, job_id: str) -> VideoStatus:
        prediction = await kit.ok_json(NAME, "GET", f"{API}/predictions/{job_id}", headers=self._headers(key))
        status = prediction.get("status")
        if status in ("failed", "canceled"):
            return VideoStatus("failed", error=str(prediction.get("error") or "The video failed"))
        if status != "succeeded":
            return VideoStatus("pending")
        output = prediction.get("output")
        url = output[0] if isinstance(output, list) and output else output
        if not isinstance(url, str):
            return VideoStatus("failed", error="No video was returned")
        return VideoStatus("done", outputs=[Output(url=url, content_type="video/mp4")])


provider = Replicate()
