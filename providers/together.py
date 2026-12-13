"""Together AI (https://together.ai): FLUX pictures and open text models with your own key, billed per use.
API reference: https://docs.together.ai/reference"""

from __future__ import annotations

from . import _kit as kit
from .base import Output, Provider

API = "https://api.together.xyz/v1"
NAME = "Together AI"
RATIOS = ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"]
CHAT = [("meta-llama/Llama-3.3-70B-Instruct-Turbo", "Llama 3.3 70B Turbo", "$0.88/1M tokens"),
        ("meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo", "Llama 3.1 8B Turbo", "$0.18/1M tokens"),
        ("Qwen/Qwen2.5-72B-Instruct-Turbo", "Qwen 2.5 72B Turbo", "$1.20/1M tokens")]


class Together(Provider):
    id = "together"
    name = NAME
    key_env = "TOGETHER_API_KEY"
    key_url = "https://api.together.ai/settings/api-keys"
    key_placeholder = "tgp_v1_..."
    capabilities = ("image", "chat")
    tier_note = "Billed per use from your Together balance; each model shows its price."
    site = "https://together.ai"
    chat_models = [m for m, _, _ in CHAT]

    def __init__(self) -> None:
        # prices from together.ai/pricing for a 1-megapixel picture
        self._images = [
            kit.image_row(NAME, "black-forest-labs/FLUX.1-schnell", "FLUX.1 schnell", "Black Forest Labs", price=0.0027, ratios=RATIOS),
            kit.image_row(NAME, "black-forest-labs/FLUX.1-dev", "FLUX.1 dev", "Black Forest Labs", price=0.025, ratios=RATIOS),
            kit.image_row(NAME, "black-forest-labs/FLUX.1.1-pro", "FLUX 1.1 pro", "Black Forest Labs", price=0.04, ratios=RATIOS),
        ]

    def catalog(self, kind: str) -> list[dict]:
        return self._images if kind == "image" else []

    def chat_catalog(self) -> list[dict]:
        return [{"id": m, "label": label, "price": price} for m, label, price in CHAT]

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}"}

    async def check_key(self, key: str) -> None:
        await kit.ok_json(NAME, "GET", f"{API}/models", headers=self._headers(key))

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        width, height = kit.size_for(kit.ratio_of(body), multiple=16)
        request = {"model": body["model"], "prompt": body.get("prompt") or "", "width": width, "height": height,
                   "n": max(1, min(int(body.get("n") or 1), 4)), "response_format": "b64_json"}
        if "schnell" in body["model"]:
            request["steps"] = 4
        data = await kit.ok_json(NAME, "POST", f"{API}/images/generations", headers=self._headers(key), json=request)
        return [kit.b64_output(item["b64_json"]) if item.get("b64_json") else Output(url=item["url"])
                for item in data.get("data") or []]

    async def chat(self, key: str, body: dict) -> tuple[int, dict]:
        response = await kit.call(NAME, "POST", f"{API}/chat/completions", headers=self._headers(key), json=body)
        return response.status_code, kit.body_of(response)


provider = Together()
