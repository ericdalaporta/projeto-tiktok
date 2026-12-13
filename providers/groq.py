"""Groq (https://groq.com): very fast open text models and Whisper transcription with your own key.
The free plan has rate limits instead of a bill. API reference: https://console.groq.com/docs/api-reference"""

from __future__ import annotations

from . import _kit as kit
from .base import Provider

API = "https://api.groq.com/openai/v1"
NAME = "Groq"
FREE = "Free tier (limited)"
CHAT = [("llama-3.3-70b-versatile", "Llama 3.3 70B"), ("llama-3.1-8b-instant", "Llama 3.1 8B Instant"),
        ("openai/gpt-oss-120b", "GPT-OSS 120B"), ("openai/gpt-oss-20b", "GPT-OSS 20B")]


class Groq(Provider):
    id = "groq"
    name = NAME
    key_env = "GROQ_API_KEY"
    key_url = "https://console.groq.com/keys"
    key_placeholder = "gsk_..."
    capabilities = ("chat", "transcribe")
    free_tier = True
    tier_note = "The free plan is rate limited (requests per minute and per day); no card needed."
    site = "https://groq.com"
    transcribe_models = ["whisper-large-v3-turbo", "whisper-large-v3"]
    chat_models = [m for m, _ in CHAT]

    def chat_catalog(self) -> list[dict]:
        return [{"id": m, "label": label, "price": FREE} for m, label in CHAT]

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}"}

    async def check_key(self, key: str) -> None:
        await kit.ok_json(NAME, "GET", f"{API}/models", headers=self._headers(key))

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str) -> dict:
        data = await kit.ok_json(NAME, "POST", f"{API}/audio/transcriptions", headers=self._headers(key),
                                 files={"file": (filename, audio, "audio/mpeg")},
                                 data={"model": model or self.transcribe_models[0], "response_format": "verbose_json"})
        return {"text": data.get("text", ""), "duration": data.get("duration"),
                "segments": [{"start": s["start"], "end": s["end"], "text": s["text"]} for s in data.get("segments") or []]}

    async def chat(self, key: str, body: dict) -> tuple[int, dict]:
        response = await kit.call(NAME, "POST", f"{API}/chat/completions", headers=self._headers(key), json=body)
        return response.status_code, kit.body_of(response)


provider = Groq()
