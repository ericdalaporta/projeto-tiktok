"""Google Gemini API (https://ai.google.dev): pictures (Imagen 4, Gemini 2.5 Flash Image), videos (Veo 3), text to
speech and chat with a key from Google AI Studio. Text and speech models have a free tier with rate limits; pictures
and videos are billed (https://ai.google.dev/gemini-api/docs/pricing)."""

from __future__ import annotations

import base64
import logging
from pathlib import Path

from . import _kit as kit
from .base import Output, Provider, ProviderError, VideoStatus

API = "https://generativelanguage.googleapis.com/v1beta"
NAME = "Google Gemini"
RATIOS = ["1:1", "3:4", "4:3", "9:16", "16:9"]
FREE = "Free tier (limited)"
VOICES = ["Kore", "Puck", "Charon", "Zephyr", "Fenrir", "Leda", "Aoede", "Orus"]
# gemini-2.5-flash-preview-tts é desligado pelo Google em 18/12/2026 (aistudio.google.com/docs/deprecations).
# O 3.8 Flash-Lite TTS tem camada gratuita no AI Studio (só sem faturamento no projeto) e trata o texto como
# transcrição literal: instruções de estilo misturadas ao texto seriam lidas em voz alta.
TTS_MODEL = "gemini-3.8-flash-lite-tts"
TTS_DESLIGADOS = {"gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"}
log = logging.getLogger("open-higgsfield")


def modelo_tts(pedido: str) -> str:
    """O modelo de voz a usar: o pedido (GEMINI_TTS_MODEL) se ainda existir, senão o vigente."""
    pedido = (pedido or "").strip()
    if not pedido:
        return TTS_MODEL
    if pedido in TTS_DESLIGADOS:
        log.warning("GEMINI_TTS_MODEL=%s foi desligado pelo Google; usando %s", pedido, TTS_MODEL)
        return TTS_MODEL
    return pedido


def _transcricao(model: str, text: str, style: str) -> str:
    """Nos modelos 3.x o estilo vai em speechMetadata, separado da transcrição."""
    if style and model.startswith("gemini-2."):
        return f"{style}:\n{text}"
    return text


def audio_de(dados: bytes, mime: str) -> Output:
    """O áudio que o Google devolveu: WAV/MP3 já prontos ficam como estão; PCM cru vira WAV (sem cabeçalho duplo)."""
    mime = (mime or "").lower()
    if dados[:4] == b"RIFF" and dados[8:12] == b"WAVE":
        return Output(content=dados, content_type="audio/wav")
    if "mpeg" in mime or "mp3" in mime or dados[:3] == b"ID3":
        return Output(content=dados, content_type="audio/mpeg")
    rate = 24000
    for piece in mime.split(";"):
        if piece.strip().startswith("rate="):
            try:
                rate = int(piece.split("=")[1])
            except ValueError:
                pass
    return Output(content=kit.wav(dados, rate), content_type="audio/wav")


class Gemini(Provider):
    id = "gemini"
    name = NAME
    key_env = "GEMINI_API_KEY"
    key_url = "https://aistudio.google.com/apikey"
    key_placeholder = "AIza..."
    capabilities = ("image", "video", "speech", "chat")
    free_tier = True
    tier_note = "Text and speech models have a free tier with daily limits; pictures and videos are billed by Google."
    site = "https://ai.google.dev"
    chat_models = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]

    def __init__(self) -> None:
        self._images = [
            kit.image_row(NAME, "imagen-4.0-fast-generate-001", "Imagen 4 Fast", "Google", price=0.02, ratios=RATIOS),
            kit.image_row(NAME, "imagen-4.0-generate-001", "Imagen 4", "Google", price=0.04, ratios=RATIOS),
            kit.image_row(NAME, "gemini-2.5-flash-image", "Gemini 2.5 Flash Image", "Google", price=0.039, ratios=RATIOS,
                          refs=3),
        ]
        self._videos = [
            kit.video_row(NAME, "veo-3.0-fast-generate-001", "Veo 3 Fast", "Google", per_second=0.15, durations=[8],
                          ratios=["16:9", "9:16"], image=True, audio=True),
            kit.video_row(NAME, "veo-3.0-generate-001", "Veo 3", "Google", per_second=0.40, durations=[8],
                          ratios=["16:9", "9:16"], image=True, audio=True),
        ]

    def catalog(self, kind: str) -> list[dict]:
        return self._images if kind == "image" else self._videos if kind == "video" else []

    def video_caps(self, slug: str) -> dict:
        return kit.caps_from(self._videos, slug)

    def chat_catalog(self) -> list[dict]:
        return [{"id": m, "label": m.replace("gemini", "Gemini").replace("-", " "), "price": FREE} for m in self.chat_models]

    def audio(self) -> dict:
        return {"speech_voices": [{"id": f"gemini-{v.lower()}", "label": f"{v} (Gemini)", "model": TTS_MODEL, "voice": v,
                                   "price": FREE} for v in VOICES]}

    def _headers(self, key: str) -> dict:
        return {"x-goog-api-key": key}

    async def check_key(self, key: str) -> None:
        await kit.ok_json(NAME, "GET", f"{API}/models?pageSize=1", headers=self._headers(key))

    async def publish_file(self, key: str, path: Path, content_type: str) -> str:
        return kit.data_url(path, content_type)

    async def _inline(self, url: str) -> dict:
        content, kind = await kit.read_ref(url)
        return {"inlineData": {"mimeType": kind, "data": base64.b64encode(content).decode()}}

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        model, prompt = body["model"], body.get("prompt") or ""
        ratio = kit.nearest(kit.ratio_of(body), dict.fromkeys(RATIOS))
        n = max(1, min(int(body.get("n") or 1), 4))
        if model.startswith("imagen"):
            data = await kit.ok_json(NAME, "POST", f"{API}/models/{model}:predict", headers=self._headers(key), json={
                "instances": [{"prompt": prompt}], "parameters": {"sampleCount": n, "aspectRatio": ratio}})
            outputs = [kit.b64_output(p["bytesBase64Encoded"], p.get("mimeType") or "image/png")
                       for p in data.get("predictions") or [] if p.get("bytesBase64Encoded")]
        else:
            parts = [{"text": prompt}] + [await self._inline(u) for u in kit.ref_urls(body)[:3]]
            outputs = []
            for _ in range(n):
                data = await kit.ok_json(NAME, "POST", f"{API}/models/{model}:generateContent", headers=self._headers(key),
                                         json={"contents": [{"parts": parts}], "generationConfig": {
                                             "responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": ratio}}})
                for cand in data.get("candidates") or []:
                    for part in (cand.get("content") or {}).get("parts") or []:
                        blob = part.get("inlineData") or part.get("inline_data")
                        if blob and blob.get("data"):
                            outputs.append(kit.b64_output(blob["data"], blob.get("mimeType") or "image/png"))
        if not outputs:
            raise ProviderError("Google returned no image (the prompt may have been blocked by its safety filter).")
        return outputs

    async def start_video(self, key: str, body: dict) -> str:
        instance: dict = {"prompt": body.get("prompt") or ""}
        refs = kit.ref_urls(body)
        if refs:
            content, kind = await kit.read_ref(refs[0])
            instance["image"] = {"bytesBase64Encoded": base64.b64encode(content).decode(), "mimeType": kind}
        ratio = kit.nearest(kit.ratio_of(body, "16:9"), {"16:9": 1, "9:16": 1})
        parameters: dict = {"aspectRatio": ratio}
        model = body["model"]
        if body.get("duration_secs") and not model.startswith("veo-3.0"):    # Veo 3.0 always makes 8 s
            parameters["durationSeconds"] = int(round(float(body["duration_secs"])))
        if body.get("negative_prompt"):
            parameters["negativePrompt"] = str(body["negative_prompt"])[:500]
        if refs:
            parameters["personGeneration"] = "allow_adult"      # the only value Google takes with a start image
        data = await kit.ok_json(NAME, "POST", f"{API}/models/{model}:predictLongRunning", headers=self._headers(key),
                                 json={"instances": [instance], "parameters": parameters})
        return data["name"]            # "models/<model>/operations/<id>"

    async def video_status(self, key: str, job_id: str) -> VideoStatus:
        op = await kit.ok_json(NAME, "GET", f"{API}/{job_id}", headers=self._headers(key))
        if not op.get("done"):
            return VideoStatus("pending")
        if op.get("error"):
            return VideoStatus("failed", error=str(op["error"].get("message") or "The video failed"))
        samples = ((op.get("response") or {}).get("generateVideoResponse") or {}).get("generatedSamples") or []
        uri = ((samples[0] if samples else {}).get("video") or {}).get("uri")
        if not uri:
            return VideoStatus("failed", error="Google returned no video (it may have been blocked by its safety filter).")
        content, kind = await kit.ok_bytes(NAME, "GET", uri, headers=self._headers(key))
        return VideoStatus("done", outputs=[Output(content=content, content_type=kind or "video/mp4")])

    async def speech(self, key: str, model: str, voice: str, text: str, style: str = "") -> Output:
        model = modelo_tts(model)
        parte = {"text": _transcricao(model, text, style)}
        if style and model.startswith("gemini-3.8-"):
            parte["speechMetadata"] = {"style": style}
        data = await kit.ok_json(NAME, "POST", f"{API}/models/{model}:generateContent", headers=self._headers(key),
                                 json={"contents": [{"parts": [parte]}], "generationConfig": {
                                     "responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}})
        for cand in data.get("candidates") or []:
            for part in (cand.get("content") or {}).get("parts") or []:
                blob = part.get("inlineData") or {}
                if blob.get("data"):
                    return audio_de(base64.b64decode(blob["data"]), str(blob.get("mimeType") or ""))
        raise ProviderError("Google returned no audio.")

    async def chat(self, key: str, body: dict) -> tuple[int, dict]:
        # Google's OpenAI-compatible endpoint takes the same body as the other providers
        response = await kit.call(NAME, "POST", f"{API}/openai/chat/completions",
                                  headers={"Authorization": f"Bearer {key}"}, json=body)
        return response.status_code, kit.body_of(response)


provider = Gemini()
