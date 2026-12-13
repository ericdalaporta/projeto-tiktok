"""ElevenLabs (https://elevenlabs.io): text to speech, speech to text (Scribe), music, voice changer and voice cloning
with your own key. The free plan includes a monthly character allowance; music and voice cloning need a paid plan.
API reference: https://elevenlabs.io/docs/api-reference"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from . import _kit as kit
from .base import Output, Provider, ProviderError

API = "https://api.elevenlabs.io/v1"
NAME = "ElevenLabs"
QUOTA = "Free tier (monthly limit), then plan credits"
# ElevenLabs' default ("premade") voices, available on every account
VOICES = [("21m00Tcm4TlvDq8ikWAM", "Rachel"), ("EXAVITQu4vr4xnSDxMaL", "Sarah"), ("pNInz6obpgDQGcFmaJgB", "Adam"),
          ("ErXwobaYiN019PkySvjV", "Antoni"), ("TxGEqnHWrfWFTfGW9XjX", "Josh"), ("XB0fDUnXU5powFXDhCwa", "Charlotte"),
          ("onwK4e9ZLuTAKqWW03F9", "Daniel"), ("XrExE9yKIg1WjnnlVkGX", "Matilda")]
SPEECH_MODELS = [("eleven_multilingual_v2", "Multilingual v2"), ("eleven_flash_v2_5", "Flash v2.5")]
STS_MODEL = "eleven_multilingual_sts_v2"


class ElevenLabs(Provider):
    id = "elevenlabs"
    name = NAME
    key_env = "ELEVENLABS_API_KEY"
    key_url = "https://elevenlabs.io/app/settings/api-keys"
    key_placeholder = "sk_..."
    capabilities = ("speech", "transcribe", "music", "voice_change")
    free_tier = True
    tier_note = "The free plan has a monthly character allowance; music and voice cloning need a paid plan."
    site = "https://elevenlabs.io"
    transcribe_models = ["scribe_v1"]

    def audio(self) -> dict:
        return {
            "speech_voices": [{"id": f"el-{vid}-{m}", "label": f"{label} · {mlabel} (ElevenLabs)", "model": m, "voice": vid,
                               "price": QUOTA} for vid, label in VOICES for m, mlabel in SPEECH_MODELS[:1]]
                             + [{"id": f"el-{vid}-flash", "label": f"{label} · Flash (ElevenLabs)", "model": SPEECH_MODELS[1][0],
                                 "voice": vid, "price": QUOTA} for vid, label in VOICES[:3]],
            "music": {"models": [{"id": "music_v1", "label": "Eleven Music", "creator": "ElevenLabs", "group": "ElevenLabs",
                                  "price": "Paid plans only", "usd_per_minute": None, "usd_per_song": None,
                                  "blurb": "Songs with or without vocals from a description.", "lyrics": False,
                                  "instrumental": True, "duration": [10, 300]}], "default": "music_v1"},
            "voice_changer": {"default_voice": VOICES[0][0], "default_model": STS_MODEL,
                              "models": [{"id": STS_MODEL, "usd_per_minute": None}],
                              "voices": [{"id": vid, "name": label, "gender": "", "accent": "", "style": "", "source": "official",
                                          "mine": False, "avatar_url": None, "preview_url": None} for vid, label in VOICES]},
        }

    def _headers(self, key: str) -> dict:
        return {"xi-api-key": key}

    async def check_key(self, key: str) -> None:
        await kit.ok_json(NAME, "GET", f"{API}/user", headers=self._headers(key))

    async def speech(self, key: str, model: str, voice: str, text: str) -> Output:
        content, kind = await kit.ok_bytes(NAME, "POST", f"{API}/text-to-speech/{voice}?output_format=mp3_44100_128",
                                           headers=self._headers(key), json={"text": text, "model_id": model})
        return Output(content=content, content_type=kind or "audio/mpeg")

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str) -> dict:
        data = await kit.ok_json(NAME, "POST", f"{API}/speech-to-text", headers=self._headers(key),
                                 files={"file": (filename, audio, "audio/mpeg")}, data={"model_id": model or "scribe_v1"})
        words = [w for w in data.get("words") or [] if w.get("type") != "spacing"]
        segments = kit.segments_from_words(words)
        return {"text": data.get("text", ""), "duration": segments[-1]["end"] if segments else None, "segments": segments}

    async def music(self, key: str, body: dict) -> tuple[Output, Optional[float]]:
        request: dict = {"prompt": body.get("prompt") or "", "model_id": "music_v1"}
        if body.get("duration"):
            request["music_length_ms"] = int(body["duration"]) * 1000
        if body.get("instrumental"):
            request["force_instrumental"] = True
        content, kind = await kit.ok_bytes(NAME, "POST", f"{API}/music", headers=self._headers(key), json=request,
                                           timeout=kit.httpx.Timeout(600.0, connect=15.0))
        return Output(content=content, content_type=kind or "audio/mpeg"), None

    async def change_voice(self, key: str, content: bytes, filename: str, content_type: str, voice: str,
                           model: str) -> tuple[Output, Optional[float]]:
        audio, kind = await kit.ok_bytes(NAME, "POST", f"{API}/speech-to-speech/{voice}?output_format=mp3_44100_128",
                                         headers=self._headers(key), files={"audio": (filename, content, content_type)},
                                         data={"model_id": model or STS_MODEL})
        return Output(content=audio, content_type=kind or "audio/mpeg"), None

    async def clone_voice(self, key: str, sample: Path, content_type: str, name: str) -> tuple[str, str]:
        data = await kit.ok_json(NAME, "POST", f"{API}/voices/add", headers=self._headers(key), data={"name": name},
                                 files={"files": (sample.name, sample.read_bytes(), content_type)})
        if not data.get("voice_id"):
            raise ProviderError("ElevenLabs did not create the voice.")
        return data["voice_id"], SPEECH_MODELS[0][0]


provider = ElevenLabs()
