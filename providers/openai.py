"""OpenAI (https://platform.openai.com): pictures (GPT Image, DALL·E 3), videos (Sora 2), text to speech, speech to text
and chat, with your own OpenAI API key. Everything is billed by OpenAI; there is no free tier for the API."""

from __future__ import annotations

from pathlib import Path

from . import _kit as kit
from .base import Output, Provider, ProviderError, VideoStatus

API = "https://api.openai.com/v1"
NAME = "OpenAI"
GPT_SIZES = {"1:1": "1024x1024", "3:2": "1536x1024", "2:3": "1024x1536"}
DALLE_SIZES = {"1:1": "1024x1024", "16:9": "1792x1024", "9:16": "1024x1792"}
SORA_SIZES = {"16:9": "1280x720", "9:16": "720x1280"}
VOICES = ["alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer"]


class OpenAI(Provider):
    id = "openai"
    name = NAME
    key_env = "OPENAI_API_KEY"
    key_url = "https://platform.openai.com/api-keys"
    key_placeholder = "sk-..."
    capabilities = ("image", "video", "speech", "transcribe", "chat")
    tier_note = "Billed per use by OpenAI (prepaid credits); the API has no free tier."
    site = "https://platform.openai.com"
    transcribe_models = ["whisper-1"]                     # the one that returns timed segments
    chat_models = ["gpt-4.1-mini", "gpt-4o-mini"]

    def __init__(self) -> None:
        # prices: the lowest per-picture price on openai.com/api/pricing (low quality, square)
        self._images = [
            kit.image_row(NAME, "gpt-image-1", "GPT Image 1", "OpenAI", price=0.011, price_text="from $0.011/image",
                          ratios=list(GPT_SIZES), refs=4),
            kit.image_row(NAME, "gpt-image-1-mini", "GPT Image 1 mini", "OpenAI", price=0.005,
                          price_text="from $0.005/image", ratios=list(GPT_SIZES), refs=4),
            kit.image_row(NAME, "dall-e-3", "DALL·E 3", "OpenAI", price=0.04, ratios=list(DALLE_SIZES)),
        ]
        self._videos = [
            kit.video_row(NAME, "sora-2", "Sora 2", "OpenAI", per_second=0.10, durations=[4, 8, 12], ratios=list(SORA_SIZES),
                          resolutions=["720p"], audio=True),
            kit.video_row(NAME, "sora-2-pro", "Sora 2 Pro", "OpenAI", per_second=0.30, durations=[4, 8, 12],
                          ratios=list(SORA_SIZES), resolutions=["720p"], audio=True),
        ]

    def catalog(self, kind: str) -> list[dict]:
        return self._images if kind == "image" else self._videos if kind == "video" else []

    def video_caps(self, slug: str) -> dict:
        return kit.caps_from(self._videos, slug)

    def chat_catalog(self) -> list[dict]:
        return [{"id": "gpt-4.1-mini", "label": "GPT-4.1 mini", "price": "$0.40/1M input tokens"},
                {"id": "gpt-4o-mini", "label": "GPT-4o mini", "price": "$0.15/1M input tokens"}]

    def audio(self) -> dict:
        # openai.com/api/pricing: gpt-4o-mini-tts is about $0.015 per minute of speech
        return {"speech_voices": [{"id": f"openai-{v}", "label": f"{v.title()} (OpenAI)", "model": "gpt-4o-mini-tts", "voice": v,
                                   "price": "about $0.015/min", "usd_per_minute": 0.015} for v in VOICES]}

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}"}

    async def check_key(self, key: str) -> None:
        await kit.ok_json(NAME, "GET", f"{API}/models", headers=self._headers(key))

    async def publish_file(self, key: str, path: Path, content_type: str) -> str:
        return kit.data_url(path, content_type)

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        model, ratio = body["model"], kit.ratio_of(body)
        n = max(1, min(int(body.get("n") or 1), 4))
        refs = kit.ref_urls(body)
        if model.startswith("gpt-image"):
            size = GPT_SIZES.get(ratio) or GPT_SIZES[kit.nearest(ratio, GPT_SIZES)]
            if refs:   # edit: the references go as files
                files = []
                for i, url in enumerate(refs[:4]):
                    content, kind = await kit.read_ref(url)
                    files.append(("image[]", (f"ref{i}.png", content, kind)))
                data = await kit.ok_json(NAME, "POST", f"{API}/images/edits", headers=self._headers(key), files=files,
                                         data={"model": model, "prompt": body.get("prompt") or "", "n": str(n), "size": size})
            else:
                request = {"model": model, "prompt": body.get("prompt") or "", "n": n, "size": size}
                if body.get("quality") in ("low", "medium", "high"):
                    request["quality"] = body["quality"]
                data = await kit.ok_json(NAME, "POST", f"{API}/images/generations", headers=self._headers(key), json=request)
        else:
            size = DALLE_SIZES.get(ratio) or DALLE_SIZES[kit.nearest(ratio, DALLE_SIZES)]
            data = await kit.ok_json(NAME, "POST", f"{API}/images/generations", headers=self._headers(key),
                                     json={"model": model, "prompt": body.get("prompt") or "", "n": 1, "size": size,
                                           "response_format": "b64_json"})
        outputs = [kit.b64_output(i["b64_json"]) if i.get("b64_json") else Output(url=i["url"])
                   for i in data.get("data") or [] if i.get("b64_json") or i.get("url")]
        if not outputs:
            raise ProviderError("No image was returned")
        return outputs

    async def start_video(self, key: str, body: dict) -> str:
        ratio = kit.ratio_of(body, "16:9")
        seconds = int(round(float(body.get("duration_secs") or 4)))
        seconds = min((4, 8, 12), key=lambda s: abs(s - seconds))
        form = {"model": body["model"], "prompt": body.get("prompt") or "", "seconds": str(seconds),
                "size": SORA_SIZES.get(ratio) or SORA_SIZES[kit.nearest(ratio, SORA_SIZES)]}
        refs = kit.ref_urls(body)
        files = None
        if refs:
            content, kind = await kit.read_ref(refs[0])
            files = {"input_reference": ("start.png", content, kind)}
        data = await kit.ok_json(NAME, "POST", f"{API}/videos", headers=self._headers(key), data=form, files=files)
        return data["id"]

    async def video_status(self, key: str, job_id: str) -> VideoStatus:
        data = await kit.ok_json(NAME, "GET", f"{API}/videos/{job_id}", headers=self._headers(key))
        if data.get("status") == "failed":
            err = data.get("error") or {}
            return VideoStatus("failed", error=str(err.get("message") if isinstance(err, dict) else err or "The video failed"))
        if data.get("status") != "completed":
            return VideoStatus("pending")
        content, kind = await kit.ok_bytes(NAME, "GET", f"{API}/videos/{job_id}/content", headers=self._headers(key))
        return VideoStatus("done", outputs=[Output(content=content, content_type=kind or "video/mp4")])

    async def speech(self, key: str, model: str, voice: str, text: str) -> Output:
        content, kind = await kit.ok_bytes(NAME, "POST", f"{API}/audio/speech", headers=self._headers(key),
                                           json={"model": model or "gpt-4o-mini-tts", "voice": voice, "input": text,
                                                 "response_format": "mp3"})
        return Output(content=content, content_type=kind or "audio/mpeg")

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str) -> dict:
        data = await kit.ok_json(NAME, "POST", f"{API}/audio/transcriptions", headers=self._headers(key),
                                 files={"file": (filename, audio, "audio/mpeg")},
                                 data={"model": model, "response_format": "verbose_json"})
        return {"text": data.get("text", ""), "duration": data.get("duration"),
                "segments": [{"start": s["start"], "end": s["end"], "text": s["text"]} for s in data.get("segments") or []]}

    async def chat(self, key: str, body: dict) -> tuple[int, dict]:
        response = await kit.call(NAME, "POST", f"{API}/chat/completions", headers=self._headers(key), json=body)
        return response.status_code, kit.body_of(response)


provider = OpenAI()
