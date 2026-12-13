"""fal.ai (https://fal.ai): pictures and videos from many open and commercial models, billed per use from your fal
credits. Uses fal's queue API (https://docs.fal.ai/model-endpoints/queue): submit, poll the status, read the result."""

from __future__ import annotations

from pathlib import Path

from . import _kit as kit
from .base import Output, Provider, ProviderError, VideoStatus

QUEUE = "https://queue.fal.run"
NAME = "fal.ai"
SIZES = {"1:1": "square_hd", "4:3": "landscape_4_3", "3:4": "portrait_4_3", "16:9": "landscape_16_9", "9:16": "portrait_16_9"}

# price: USD per picture at about one megapixel, from fal's model pages; None where fal bills another way
IMAGES = [
    ("fal-ai/flux/schnell", "FLUX.1 [schnell]", "Black Forest Labs", 0.003, 0),
    ("fal-ai/flux/dev", "FLUX.1 [dev]", "Black Forest Labs", 0.025, 0),
    ("fal-ai/flux-pro/v1.1", "FLUX1.1 [pro]", "Black Forest Labs", 0.04, 0),
    ("fal-ai/recraft/v3/text-to-image", "Recraft V3", "Recraft", 0.04, 0),
    ("fal-ai/ideogram/v3", "Ideogram 3.0", "Ideogram", None, 0),
    ("fal-ai/nano-banana", "Nano Banana (Gemini 2.5 Flash Image)", "Google", 0.039, 0),
    ("fal-ai/nano-banana/edit", "Nano Banana edit", "Google", 0.039, 4),
]
VIDEOS = [  # (slug, label, creator, USD per second when known, durations, image-to-video)
    ("fal-ai/kling-video/v2.1/standard/image-to-video", "Kling 2.1 Standard", "Kuaishou", 0.05, [5, 10], True),
    ("fal-ai/kling-video/v2.5-turbo/pro/image-to-video", "Kling 2.5 Turbo Pro", "Kuaishou", 0.07, [5, 10], True),
    ("fal-ai/bytedance/seedance/v1/lite/image-to-video", "Seedance 1 Lite", "ByteDance", 0.036, [5, 10], True),
    ("fal-ai/minimax/hailuo-02/standard/image-to-video", "Hailuo 02 Standard (image)", "MiniMax", 0.045, [6, 10], True),
    ("fal-ai/veo3.1/fast/image-to-video", "Veo 3.1 Fast (image)", "Google", 0.15, [4, 6, 8], True),
    ("fal-ai/minimax/hailuo-02/standard/text-to-video", "Hailuo 02 Standard", "MiniMax", 0.045, [6, 10], False),
    ("fal-ai/wan/v2.2-a14b/text-to-video", "Wan 2.2 A14B", "Alibaba", None, [5], False),
    ("fal-ai/veo3/fast", "Veo 3 Fast", "Google", None, [8], False),
]


class Fal(Provider):
    id = "fal"
    name = NAME
    key_env = "FAL_KEY"
    key_url = "https://fal.ai/dashboard/keys"
    key_placeholder = "key-id:key-secret"
    capabilities = ("image", "video")
    tier_note = "Billed per use from your fal credits; new accounts sometimes get trial credits."
    site = "https://fal.ai"

    def __init__(self) -> None:
        self._images = [kit.image_row(NAME, s, l, c, price=p, refs=r, text=not r, ratios=list(SIZES))
                        for s, l, c, p, r in IMAGES]
        self._videos = [kit.video_row(NAME, s, l, c, per_second=p, durations=d, image=i, text=not i,
                                      ratios=["16:9", "9:16", "1:1"]) for s, l, c, p, d, i in VIDEOS]

    def catalog(self, kind: str) -> list[dict]:
        return self._images if kind == "image" else self._videos if kind == "video" else []

    def video_caps(self, slug: str) -> dict:
        return kit.caps_from(self._videos, slug)

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Key {key}"}

    async def check_key(self, key: str) -> None:
        # a status request for a job that does not exist: 404 with a good key, 401/403 with a bad one
        response = await kit.call(NAME, "GET", f"{QUEUE}/fal-ai/flux/requests/00000000-0000-0000-0000-000000000000/status",
                                  headers=self._headers(key))
        if response.status_code in (401, 403):
            raise ProviderError(kit.message(NAME, kit.body_of(response), 401), 401)

    async def publish_file(self, key: str, path: Path, content_type: str) -> str:
        return kit.data_url(path, content_type)       # fal accepts data URIs wherever it takes a file URL

    async def _submit(self, key: str, model: str, payload: dict) -> dict:
        return await kit.ok_json(NAME, "POST", f"{QUEUE}/{model}", headers=self._headers(key), json=payload)

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        model = body["model"]
        payload: dict = {"prompt": body.get("prompt") or "", "num_images": max(1, min(int(body.get("n") or 1), 4))}
        ratio = kit.ratio_of(body)
        if "nano-banana" in model:
            payload["aspect_ratio"] = ratio
        else:
            payload["image_size"] = SIZES.get(ratio) or SIZES[kit.nearest(ratio, SIZES)]
        refs = kit.ref_urls(body)
        if model.endswith("/edit"):
            if not refs:
                raise ProviderError("Add a reference picture for this model.", 400)
            payload["image_urls"] = refs
        if body.get("seed") not in (None, ""):
            payload["seed"] = int(body["seed"])
        job = await self._submit(key, model, payload)
        result = await self._wait(key, job)
        outputs = [Output(url=i["url"], content_type=i.get("content_type") or "") for i in result.get("images") or []
                   if isinstance(i, dict) and i.get("url")]
        if not outputs:
            raise ProviderError("No image was returned")
        return outputs

    async def _wait(self, key: str, job: dict, seconds: int = 240) -> dict:
        import asyncio
        for _ in range(seconds):
            state = await kit.ok_json(NAME, "GET", job["status_url"], headers=self._headers(key))
            if state.get("status") == "COMPLETED":
                return await kit.ok_json(NAME, "GET", job["response_url"], headers=self._headers(key))
            await asyncio.sleep(1)
        raise ProviderError(f"{NAME} took too long. The picture may still show up in your fal dashboard.", 504)

    async def start_video(self, key: str, body: dict) -> str:
        model = body["model"]
        payload: dict = {"prompt": body.get("prompt") or ""}
        secs = int(round(float(body["duration_secs"]))) if body.get("duration_secs") else None
        if secs and "veo3" in model:
            payload["duration"] = f"{min((4, 6, 8), key=lambda d: (d < secs, abs(d - secs)))}s"
        elif secs and "hailuo" in model:
            payload["duration"] = "10" if secs > 6 else "6"
        elif secs and ("kling" in model or "seedance" in model):
            payload["duration"] = "10" if secs > 5 else "5"
        if "veo3" in model:
            payload["generate_audio"] = True
            payload["resolution"] = "720p"
            payload["aspect_ratio"] = "auto" if "image-to-video" in model else (body.get("aspect_ratio") or "9:16")
        elif "seedance" in model:
            payload["resolution"] = "720p"
        elif body.get("aspect_ratio") not in (None, "", "auto") and "image-to-video" not in model:
            payload["aspect_ratio"] = body["aspect_ratio"]
        if body.get("negative_prompt") and ("kling" in model or "veo3" in model):
            payload["negative_prompt"] = str(body["negative_prompt"])[:500]
        if "image-to-video" in model:
            refs = kit.ref_urls(body)
            if not refs:
                raise ProviderError("Add the picture to animate.", 400)
            payload["image_url"] = refs[0]
        job = await self._submit(key, model, payload)
        # the job id carries the model, because fal's status and result links are per model
        return f"{model}|{job['request_id']}"

    async def video_status(self, key: str, job_id: str) -> VideoStatus:
        model, _, request_id = job_id.rpartition("|")
        base = f"{QUEUE}/{'/'.join(model.split('/')[:2])}/requests/{request_id}"
        response = await kit.call(NAME, "GET", base + "/status", headers=self._headers(key))
        state = kit.body_of(response)
        if response.status_code >= 400:
            return VideoStatus("failed", error=kit.message(NAME, state, response.status_code))
        if state.get("status") != "COMPLETED":
            return VideoStatus("pending")
        response = await kit.call(NAME, "GET", base, headers=self._headers(key))
        result = kit.body_of(response)
        if response.status_code >= 400:
            return VideoStatus("failed", error=kit.message(NAME, result, response.status_code))
        video = result.get("video") or {}
        if not video.get("url"):
            return VideoStatus("failed", error="No video was returned")
        return VideoStatus("done", outputs=[Output(url=video["url"], content_type=video.get("content_type") or "video/mp4")])


provider = Fal()
