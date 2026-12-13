"""Hugging Face Inference Providers (https://huggingface.co/docs/inference-providers): open image and text models
through one router with your own access token (a "fine-grained" token with "Make calls to Inference Providers").
Every account gets a small monthly allowance of free credits; past that, use is billed to your account."""

from __future__ import annotations

from . import _kit as kit
from .base import Output, Provider

ROUTER = "https://router.huggingface.co"
NAME = "Hugging Face"
QUOTA = "Free credits (limited)"
IMAGES = [("black-forest-labs/FLUX.1-schnell", "FLUX.1 schnell", "Black Forest Labs"),
          ("stabilityai/stable-diffusion-xl-base-1.0", "Stable Diffusion XL", "Stability AI")]
CHAT = [("meta-llama/Llama-3.1-8B-Instruct", "Llama 3.1 8B"), ("Qwen/Qwen2.5-72B-Instruct", "Qwen 2.5 72B"),
        ("openai/gpt-oss-20b", "GPT-OSS 20B")]
RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4"]


class HuggingFace(Provider):
    id = "huggingface"
    name = NAME
    key_env = "HF_TOKEN"
    key_url = "https://huggingface.co/settings/tokens"
    key_placeholder = "hf_..."
    capabilities = ("image", "chat")
    free_tier = True
    tier_note = "Each account gets a small amount of free monthly credits; beyond that, use is billed by Hugging Face."
    site = "https://huggingface.co"
    chat_models = [m for m, _ in CHAT]

    def __init__(self) -> None:
        self._images = [kit.image_row(NAME, slug, label, creator, price_text=QUOTA, ratios=RATIOS, key="hf" + slug.split("/")[1].lower())
                        for slug, label, creator in IMAGES]

    def catalog(self, kind: str) -> list[dict]:
        return self._images if kind == "image" else []

    def chat_catalog(self) -> list[dict]:
        return [{"id": m, "label": label, "price": QUOTA} for m, label in CHAT]

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}"}

    async def check_key(self, key: str) -> None:
        await kit.ok_json(NAME, "GET", "https://huggingface.co/api/whoami-v2", headers=self._headers(key))

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        width, height = kit.size_for(kit.ratio_of(body), multiple=64)
        outputs = []
        for _ in range(max(1, min(int(body.get("n") or 1), 4))):
            content, kind = await kit.ok_bytes(NAME, "POST", f"{ROUTER}/hf-inference/models/{body['model']}",
                                               headers={**self._headers(key), "Accept": "image/png"},
                                               json={"inputs": body.get("prompt") or "",
                                                     "parameters": {"width": width, "height": height}})
            outputs.append(Output(content=content, content_type=kind or "image/png"))
        return outputs

    async def chat(self, key: str, body: dict) -> tuple[int, dict]:
        response = await kit.call(NAME, "POST", f"{ROUTER}/v1/chat/completions", headers=self._headers(key), json=body)
        return response.status_code, kit.body_of(response)


provider = HuggingFace()
