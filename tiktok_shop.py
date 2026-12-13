"""TikTok Shop Studio: vertical (9:16) sales videos for one product, from the product to an MP4.

A project is one product (name, description, audience, offer, photos) and its settings: which provider and model writes
the script, makes the scene pictures, animates them, and speaks the narration. Each variation uses one sales strategy and
has its own script and scenes. Every piece (script, a scene's picture, video or narration, the final assembly) can be
made again on its own; the final video is put together on this computer with ffmpeg, with captions synced to the voice.

Nothing that may cost money runs without the person's go-ahead: /run recomputes the plan and its price, and refuses a
plan with a paid or unpriced step unless the request says the person confirmed that price (`confirmed`, `max_usd`).
The app's own script writer, product photos, local models and the assembly are free."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse
from starlette.concurrency import run_in_threadpool

import hosted
import hub
import library
import localgen
from common import connected, error, json_body, route
from providers import ProviderError
from saving import keep, publish_local

router = APIRouter()
log = logging.getLogger("open-higgsfield")
API = "/studio/api/shop"
W, H, FPS = 1080, 1920, 30
TEMPLATE = "template"           # the app's own script writer: free, no AI
NO_VIDEO = ""                   # no AI video: pictures with a slow zoom
NO_VOICE = ""                   # no narration: captions only
SCENES_FOR = {15: 4, 30: 6, 45: 8, 60: 9}
LANGS = {"pt-BR": "Brazilian Portuguese", "en-US": "American English", "es": "Spanish"}

STRATEGIES = {
    "problema_solucao": ("Problema → solução", "Problem → solution",
                         "Open with a relatable everyday problem the audience has, then show the product solving it."),
    "demonstracao": ("Demonstração", "Demo / unboxing",
                     "Unbox and show the product in use step by step, focusing on what it does and how easy it is."),
    "depoimento": ("Depoimento (UGC)", "Testimonial (UGC)",
                   "First-person, casual creator voice telling why they love it, like an honest review from a real buyer."),
    "antes_depois": ("Antes e depois", "Before and after",
                     "Contrast life before the product with life after it, with concrete visible differences."),
    "beneficios": ("3 motivos para comprar", "3 reasons to buy",
                   "Give three clear, specific reasons to buy, one per scene, numbered."),
    "oferta": ("Oferta com urgência", "Offer with urgency",
               "Lead with the offer and create honest urgency; only mention prices or discounts given in the product info."),
    "comparacao": ("Comparação", "Comparison",
                   "Compare with the common alternative the audience uses today and show why this product is better."),
}

# ── storage ──────────────────────────────────────────────────────────────────────────────
_lock = threading.Lock()
_running: dict[str, asyncio.Task] = {}
_cancel: set[str] = set()


def _folder() -> Path:
    folder = library.data_dir() / "tiktok_shop"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _file(project_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", project_id or ""):
        raise ProviderError("Unknown project.", 404)
    return _folder() / f"{project_id}.json"


def load(project_id: str) -> dict:
    try:
        project = json.loads(_file(project_id).read_text("utf-8"))
    except (OSError, ValueError):
        raise ProviderError("Unknown project.", 404) from None
    job = project.get("job") or {}
    if job.get("running") and project_id not in _running:      # the app was closed in the middle
        project["job"] = {**job, "running": False, "error": "Interrompido: o app foi fechado durante a produção."}
    return project


def save(project: dict) -> None:
    project["updated"] = int(time.time())
    path = _file(project["id"])
    with _lock:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(project, ensure_ascii=False), "utf-8")
        os.replace(tmp, path)


def _new_id() -> str:
    return uuid.uuid4().hex


def _sig(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def _variant(project: dict, variant_id: str) -> dict:
    found = next((v for v in project["variants"] if v["id"] == variant_id), None)
    if not found:
        raise ProviderError("Unknown variation.", 404)
    return found


def _scene(variant: dict, scene_id: str) -> dict:
    found = next((s for s in variant["scenes"] if s["id"] == scene_id), None)
    if not found:
        raise ProviderError("Unknown scene.", 404)
    return found


def _busy(project: dict) -> None:
    if (project.get("job") or {}).get("running"):
        raise ProviderError("Wait for the production in progress to finish (or stop it).", 409)


DEFAULT_SETTINGS = {"script_model": TEMPLATE, "image_model": "", "video_model": NO_VIDEO, "voice": NO_VOICE,
                    "visual": "product", "duration": 30, "language": "pt-BR", "captions": True, "headline": True}


def new_scene(narration: str = "", visual: str = "", caption: str = "", source: str = "product", index: int = 0) -> dict:
    return {"id": _new_id()[:12], "narration": narration, "visual": visual, "caption": caption, "source": source,
            "product_index": index, "image": None, "video": None, "upload": None, "audio": None, "error": ""}


# ── models and prices ────────────────────────────────────────────────────────────────────
def cost_kind(host: Optional[dict]) -> str:
    """The same six cases as the page (OH.costKind): never assumes free from a missing price."""
    if not host:
        return "unknown"
    if str(host.get("slug") or "").startswith("local/"):
        return "local"
    rate = str(host.get("price") or "").strip()
    if re.search(r"preview|pr[ée]via", rate, re.I) and re.search(r"free|gr[áa]tis", rate, re.I):
        return "preview"
    if re.search(r"\b(free trial|limited free|free quota|free tier|free credits)\b|\d+\s+free\b", rate, re.I):
        return "quota"
    value = host.get("price_value")
    if (isinstance(value, (int, float)) and value > 0) or (re.search(r"\$\s*\d", rate) and re.search(r"[1-9]", rate.split("/")[0])):
        return "paid"
    if re.fullmatch(r"free", rate, re.I) or re.match(r"^\$0(?:\.0+)?(?:\s*/|$)", rate):
        return "free"
    return "unknown"


FREE_KINDS = ("local", "free")


def _hosts(cookies: dict, kind: str) -> list[dict]:
    rows = hub.catalog(cookies, kind)
    rows = localgen.add_to_catalog(rows, kind) if not hosted.HOSTED else rows
    out = []
    for row in rows:
        for host in row.get("providers") or []:
            out.append({**host, "label": row.get("label") or host["slug"], "key": row.get("key")})
    return out


def options(cookies: dict) -> dict:
    """What each step can use. `ready`: runs now (local, or its provider has a key); otherwise the page says to connect it."""
    linked = {p.id for p, _ in connected(cookies)}
    default = hub.default_provider(cookies).id

    def ready(slug: str, pid: Optional[str]) -> bool:
        return slug.startswith("local/") or slug == TEMPLATE or (pid or default) in linked

    images = [{"id": h["slug"], "slug": h["slug"], "label": h["label"], "provider": h.get("provider"), "price": h.get("price"),
               "price_value": h.get("price_value"), "refs": "reference_to_image" in (h.get("modes") or []) or bool(h.get("ref_max")),
               "kind": cost_kind(h), "ready": ready(h["slug"], h.get("provider_id"))}
              for h in _hosts(cookies, "image") if "text_to_image" in (h.get("modes") or [])]
    videos = [{"id": h["slug"], "slug": h["slug"], "label": h["label"], "provider": h.get("provider"), "price": h.get("price"),
               "price_value": h.get("price_value"), "durations": h.get("durations"), "kind": cost_kind(h),
               "resolution": h.get("default_resolution"), "ready": ready(h["slug"], h.get("provider_id"))}
              for h in _hosts(cookies, "video") if "image_to_video" in (h.get("modes") or [])]
    chats = [{"id": TEMPLATE, "slug": TEMPLATE, "label": "Roteiro pronto do app (sem IA)", "provider": "Open Higgsfield",
              "price": "Free", "kind": "free", "ready": True}]
    chats += [{"id": m["id"], "slug": m["id"], "label": m["label"], "provider": m.get("provider"), "price": m.get("price"),
               "kind": cost_kind({"price": m.get("price")}), "ready": ready(m["id"], m.get("provider_id"))}
              for m in hub.chat_models(cookies)]
    voices = [{"id": f"{v['model']}|{v['voice']}", "slug": v["model"], "label": v["label"], "provider": v.get("provider"),
               "price": v.get("price"), "usd_per_minute": v.get("usd_per_minute"), "kind": cost_kind({"price": v.get("price")}),
               "ready": ready(v["model"], v.get("provider_id"))}
              for v in hub.speech_voices(cookies)]
    return {"script_models": chats, "image_models": images, "video_models": videos, "voices": voices,
            "strategies": [{"id": k, "pt": v[0], "en": v[1]} for k, v in STRATEGIES.items()], "languages": list(LANGS),
            "ffmpeg": bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))}


def _find(items: list[dict], model_id: str) -> Optional[dict]:
    return next((m for m in items if m["id"] == model_id), None)


def _per_million(price: Optional[str]) -> Optional[float]:
    match = re.search(r"\$\s*([\d.]+)\s*/\s*1M", str(price or ""))
    return float(match.group(1)) if match else None


def _secs_of(scene: dict) -> float:
    if scene.get("audio") and scene["audio"].get("secs"):
        return float(scene["audio"]["secs"]) + 0.25
    return max(2.5, min(15.0, len(scene.get("narration", "").split()) / 2.6 + 0.4))


def _video_secs(host: dict, wanted: float) -> float:
    choices = sorted(float(d) for d in host.get("durations") or [] if d)
    if not choices:
        return max(5.0, round(wanted))
    return next((d for d in choices if d >= wanted - 0.01), choices[-1])


# ── what a request would do, and what it costs ───────────────────────────────────────────
def _item(step: str, variant: dict, label: str, model: Optional[dict], usd: Optional[float], scene: Optional[dict] = None,
          kind: Optional[str] = None) -> dict:
    if model and not model.get("ready", True):
        raise ProviderError(f"Connect {model.get('provider') or 'this provider'} in Connections to use {model['label']}, "
                            "or pick another option.", 400)
    kind = kind or (model["kind"] if model else "free")
    return {"step": step, "variant": variant["id"], "scene": scene["id"] if scene else None, "label": label,
            "model": (model or {}).get("label") or "", "provider": (model or {}).get("provider") or "",
            "price": (model or {}).get("price"), "kind": kind,
            "usd": None if kind in ("unknown",) else (0.0 if kind in FREE_KINDS + ("quota", "preview") else usd)}


def _image_free_source(project: dict) -> bool:
    return bool(project["product"].get("images"))


def _fresh(piece: Optional[dict], sig: str) -> bool:
    return bool(piece and piece.get("url") and piece.get("sig") == sig)


def image_sig(scene: dict) -> str:
    return _sig(scene.get("visual"), scene.get("product_index"))


def video_sig(project: dict, scene: dict) -> str:
    return _sig(scene.get("visual"), start_frame(project, scene))


def audio_sig(project: dict, scene: dict) -> str:
    return _sig(scene.get("narration"), project["settings"].get("voice"))


def start_frame(project: dict, scene: dict) -> Optional[str]:
    if scene.get("image") and scene["image"].get("url"):
        return scene["image"]["url"]
    return _product_image(project, scene)


def _product_image(project: dict, scene: dict) -> Optional[str]:
    images = project["product"].get("images") or []
    return images[int(scene.get("product_index") or 0) % len(images)] if images else None


def scene_steps(project: dict, scene: dict) -> list[str]:
    """The paid or slow pieces this scene still lacks for its current text and settings."""
    settings, steps = project["settings"], []
    source = scene.get("source")
    if source == "image" and not _fresh(scene.get("image"), image_sig(scene)):
        steps.append("image")
    if source == "video":
        if not start_frame(project, scene):
            steps.append("image")
        if not _fresh(scene.get("video"), video_sig(project, scene)) or "image" in steps:
            steps.append("video")
    if settings.get("voice") and scene.get("narration", "").strip() and not _fresh(scene.get("audio"), audio_sig(project, scene)):
        steps.append("audio")
    return steps


def render_sig(project: dict, variant: dict) -> str:
    settings = project["settings"]
    return _sig([(media_of(project, s), (s.get("audio") or {}).get("url") if settings.get("voice") else None,
                  s.get("narration"), s.get("caption")) for s in variant["scenes"]],
                settings.get("captions"), settings.get("headline"), settings.get("voice"))


def media_of(project: dict, scene: dict) -> Optional[tuple[str, str]]:
    """(url, "image" | "video") the assembly uses for this scene, or None while it is missing."""
    source = scene.get("source")
    if source == "upload" and scene.get("upload"):
        return scene["upload"]["url"], scene["upload"]["kind"]
    if source == "video" and scene.get("video") and scene["video"].get("url"):
        return scene["video"]["url"], "video"
    if source == "image" and scene.get("image") and scene["image"].get("url"):
        return scene["image"]["url"], "image"
    if source == "product":
        url = _product_image(project, scene)
        return (url, "image") if url else None
    return None


def plan(project: dict, tasks: list[dict], opts: dict) -> list[dict]:
    settings = project["settings"]
    script_model = _find(opts["script_models"], settings.get("script_model") or TEMPLATE)
    image_model = _find(opts["image_models"], settings.get("image_model") or "")
    video_model = _find(opts["video_models"], settings.get("video_model") or "")
    voice = _find(opts["voices"], settings.get("voice") or "")
    items: list[dict] = []

    def script_item(v: dict) -> None:
        if not script_model:
            raise ProviderError("Pick who writes the script.", 400)
        per = _per_million(script_model.get("price"))
        items.append(_item("script", v, "Roteiro", script_model, round(per * 0.004, 4) if per else None))

    def scene_items(v: dict, scene: dict, steps: list[str], n: int) -> None:
        label = f"Cena {n}"
        for step in steps:
            if step == "image":
                if not image_model:
                    raise ProviderError("Pick a model for the scene pictures.", 400)
                items.append(_item("image", v, label + " · imagem", image_model, image_model.get("price_value"), scene))
            elif step == "video":
                if not video_model:
                    raise ProviderError("Pick a model for the scene videos.", 400)
                secs = _video_secs(video_model, _secs_of(scene))
                rate = video_model.get("price_value")
                items.append(_item("video", v, f"{label} · vídeo de {secs:g} s", video_model,
                                   round(rate * secs, 4) if rate else None, scene))
            elif step == "audio":
                if not voice:
                    raise ProviderError("Pick a narration voice.", 400)
                per_min = voice.get("usd_per_minute")
                usd = round(per_min * max(len(scene.get("narration", "")), 1) / 900, 4) if per_min else None
                items.append(_item("audio", v, label + " · narração", voice, usd, scene))

    for task in tasks:
        v = _variant(project, str(task.get("variant") or ""))
        step = task.get("step") or "missing"
        if step == "missing":
            if not v["scenes"]:
                script_item(v)
                count = SCENES_FOR.get(int(settings.get("duration") or 30), 6)
                for n in range(1, count + 1):
                    source = settings.get("visual") or "product"
                    if source == "product" and not project["product"].get("images"):
                        source = "image"
                    ghost = new_scene("palavra " * 12, "x", "", source, n - 1)
                    scene_items(v, ghost, scene_steps(project, ghost), n)
            else:
                for n, scene in enumerate(v["scenes"], 1):
                    scene_items(v, scene, scene_steps(project, scene), n)
            items.append(_item("render", v, "Montagem do vídeo (neste computador)", None, 0.0, kind="local"))
        elif step == "script":
            script_item(v)
        elif step == "render":
            items.append(_item("render", v, "Montagem do vídeo (neste computador)", None, 0.0, kind="local"))
        elif step in ("image", "video", "audio"):
            scene = _scene(v, str(task.get("scene") or ""))
            n = v["scenes"].index(scene) + 1
            steps = [step]
            if step == "video" and not start_frame(project, scene):
                steps = ["image", "video"]
            scene_items(v, scene, steps, n)
        else:
            raise ProviderError("Unknown step.", 400)
    return items


def totals(items: list[dict]) -> dict:
    paid = [i for i in items if i["kind"] not in FREE_KINDS]
    known = sum(i["usd"] or 0 for i in items)
    return {"usd": round(known, 4), "unknown": sum(1 for i in items if i["usd"] is None),
            "needs_confirmation": bool(paid), "quota": sum(1 for i in items if i["kind"] in ("quota", "preview"))}


# ── scripts ──────────────────────────────────────────────────────────────────────────────
def _phrases(text: str) -> list[str]:
    parts = [p.strip(" -•\t") for p in re.split(r"[.;!\n]|,\s+(?=[a-zà-ú])", text or "") if len(p.strip()) > 3]
    return [p[:90] for p in parts][:4]


def template_script(project: dict, strategy: str) -> dict:
    """A ready-made script from the product's own words. Free and instant; no AI."""
    p, s = project["product"], project["settings"]
    pt = s.get("language", "pt-BR") != "en-US"
    name = p.get("name") or ("este produto" if pt else "this product")
    who = p.get("audience") or ("você" if pt else "you")
    offer = (p.get("offer") or "").strip()
    perks = _phrases(p.get("description") or "") or ([f"prático para {who}", "fácil de usar", "ótimo custo-benefício"] if pt
                                                    else [f"made for {who}", "easy to use", "great value"])
    while len(perks) < 3:
        perks.append(perks[-1])
    cta = (f"Toque no carrinho e garanta o seu{' — ' + offer if offer else ''}!" if pt
           else f"Tap the cart and get yours{' — ' + offer if offer else ''}!")
    if pt:
        lines = {
            "problema_solucao": ["Cansou de sofrer com isso todo dia?", f"Eu também, até conhecer {name}.", perks[0].capitalize() + ".",
                                 perks[1].capitalize() + ".", f"?Feito pra {who}.", cta],
            "demonstracao": [f"Olha o que chegou: {name}!", "Vem ver como funciona.", perks[0].capitalize() + ".",
                             perks[1].capitalize() + ".", perks[2].capitalize() + ".", cta],
            "depoimento": [f"Gente, preciso falar do {name}.", "Comprei sem muita expectativa…", "e me surpreendi.",
                           perks[0].capitalize() + ".", f"Se você é {who}, vale muito a pena.", cta],
            "antes_depois": ["Antes: tudo mais difícil.", f"Depois do {name}…", perks[0].capitalize() + ".",
                             perks[1].capitalize() + ".", "?A diferença aparece no primeiro uso.", cta],
            "beneficios": [f"3 motivos para ter {name}:", "Um: " + perks[0] + ".", "Dois: " + perks[1] + ".",
                           "Três: " + perks[2] + ".", f"?Perfeito pra {who}.", cta],
            "oferta": [(offer or f"{name} com condição especial") + "!", f"{name} está saindo muito.", perks[0].capitalize() + ".",
                       perks[1].capitalize() + ".", "?Enquanto durar o estoque.", cta],
            "comparacao": ["Ainda usando o jeito antigo?", f"Compara com {name}.", perks[0].capitalize() + ".",
                           perks[1].capitalize() + ".", "?Não tem como voltar atrás.", cta],
        }
        heads = {"oferta": offer or "OFERTA", "beneficios": "3 MOTIVOS", "antes_depois": "ANTES × DEPOIS"}
        post = f"{name}: {perks[0]}. {offer + ' ' if offer else ''}#tiktokshop #achadinhos #{re.sub(r'[^a-z0-9]', '', name.lower())[:20] or 'produto'}"
    else:
        lines = {
            "problema_solucao": ["Tired of dealing with this every day?", f"Me too, until I found {name}.", perks[0].capitalize() + ".",
                                 perks[1].capitalize() + ".", f"?Made for {who}.", cta],
            "demonstracao": [f"Look what just arrived: {name}!", "Let me show you how it works.", perks[0].capitalize() + ".",
                             perks[1].capitalize() + ".", perks[2].capitalize() + ".", cta],
            "depoimento": [f"Okay, I need to talk about {name}.", "I bought it with low expectations…", "and it surprised me.",
                           perks[0].capitalize() + ".", f"If you're {who}, it's worth it.", cta],
            "antes_depois": ["Before: everything was harder.", f"After {name}…", perks[0].capitalize() + ".",
                             perks[1].capitalize() + ".", "?You see the difference on day one.", cta],
            "beneficios": [f"3 reasons to get {name}:", "One: " + perks[0] + ".", "Two: " + perks[1] + ".",
                           "Three: " + perks[2] + ".", f"?Perfect for {who}.", cta],
            "oferta": [(offer or f"{name}, special deal") + "!", f"{name} is selling fast.", perks[0].capitalize() + ".",
                       perks[1].capitalize() + ".", "?While stock lasts.", cta],
            "comparacao": ["Still doing it the old way?", f"Compare it with {name}.", perks[0].capitalize() + ".",
                           perks[1].capitalize() + ".", "?There's no going back.", cta],
        }
        heads = {"oferta": offer or "DEAL", "beneficios": "3 REASONS", "antes_depois": "BEFORE × AFTER"}
        post = f"{name}: {perks[0]}. {offer + ' ' if offer else ''}#tiktokshop #tiktokmademebuyit"
    narration = lines.get(strategy) or lines["problema_solucao"]
    count = SCENES_FOR.get(int(s.get("duration") or 30), 6)
    extras = ([p_.capitalize() + "." for p_ in perks[2:]] + ["Olha esse detalhe.", "Qualidade que dá pra ver.", f"Ideal pra {who}.", "Vale cada centavo."]
              if pt else [p_.capitalize() + "." for p_ in perks[2:]] + ["Look at this detail.", "Quality you can see.", f"Ideal for {who}.", "Worth every penny."])
    narration = _fit(narration, count, extras)
    visual = (f"Professional vertical product photo of {name}, {{}}, soft studio light, clean background, no text")
    looks = ["hero shot centered", "in use in a real home setting", "close-up of the details", "held in a hand",
             "lifestyle scene with a happy customer", "flat lay with accessories", "on a kitchen counter", "outdoor daylight"]
    scenes = [{"narration": line, "visual": visual.format(looks[i % len(looks)]),
               "caption": (heads.get(strategy, "") if i == 0 else ("👉 " + ("COMPRE AGORA" if pt else "BUY NOW") if i == count - 1 else ""))}
              for i, line in enumerate(narration)]
    title = STRATEGIES.get(strategy, STRATEGIES["problema_solucao"])[0 if pt else 1]
    return {"title": title, "post_caption": post, "scenes": scenes}


def _fit(lines: list[str], count: int, extras: list[str]) -> list[str]:
    """Keep the hook and the call to action. Too many lines: drop the optional ones ("?..."), then join short neighbours.
    Too few: add the extra lines before the call to action."""
    lines = [line for line in lines if line.strip()]
    while len(lines) > count:
        optional = [i for i, line in enumerate(lines) if line.startswith("?")]
        if optional:
            lines.pop(optional[-1])
            continue
        if len(lines) <= 3:
            break
        i = min(range(1, len(lines) - 2), key=lambda k: len(lines[k]) + len(lines[k + 1]))
        lines[i:i + 2] = [lines[i] + " " + lines[i + 1]]
    lines = [line.lstrip("?") for line in lines]
    for extra in extras:
        if len(lines) >= count:
            break
        if extra not in lines:
            lines.insert(-1, extra)
    while len(lines) < count:
        lines.insert(-1, lines[-2])
    return lines


def _ask_for_script(project: dict, strategy: str) -> str:
    p, s = project["product"], project["settings"]
    count = SCENES_FOR.get(int(s.get("duration") or 30), 6)
    secs = int(s.get("duration") or 30)
    return (
        "You write short vertical TikTok Shop videos that sell one product.\n"
        f"Product name: {p.get('name') or '-'}\nDescription: {p.get('description') or '-'}\n"
        f"Target audience: {p.get('audience') or '-'}\nOffer / price: {p.get('offer') or '-'}\n"
        f"Sales strategy: {STRATEGIES.get(strategy, STRATEGIES['problema_solucao'])[2]}\n"
        f"Write the narration in {LANGS.get(s.get('language'), 'Brazilian Portuguese')}. Total spoken length about {secs} seconds "
        f"(about {int(secs * 2.5)} words). Exactly {count} scenes.\n"
        "Scene 1 is the hook: its first words must stop the scroll. The last scene is the call to action: tell viewers to tap "
        "the cart / product link to buy.\n"
        'Each scene has "narration" (what the voice says, natural, no emojis, no hashtags), "visual" (an English prompt for a '
        "vertical 9:16 photo of the scene that shows the same product as in the product photos; no text in the picture) and "
        '"caption" (optional on-screen headline of at most 5 words, in the narration language, or empty).\n'
        "Never invent facts, certifications, results, discounts or prices that are not in the product info.\n"
        'Also write "title" (at most 6 words) and "post_caption" (the TikTok post text in the narration language, with 3 to 5 '
        "hashtags).\n"
        'Answer with JSON only: {"title": "...", "post_caption": "...", "scenes": [{"narration": "...", "visual": "...", "caption": "..."}]}')


def _parse_script(text: str, count: int) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start:end + 1])
    except ValueError:
        raise ProviderError("The model did not write a usable script. Try again or pick another model.", 502) from None
    scenes = [{"narration": str(sc.get("narration") or "").strip()[:400], "visual": str(sc.get("visual") or "").strip()[:600],
               "caption": str(sc.get("caption") or "").strip()[:60]}
              for sc in data.get("scenes") or [] if isinstance(sc, dict) and str(sc.get("narration") or "").strip()]
    if len(scenes) < 2:
        raise ProviderError("The model did not write a usable script. Try again or pick another model.", 502)
    scenes = scenes[:count]                       # never more scenes than the price shown was for
    return {"title": str(data.get("title") or "").strip()[:80], "post_caption": str(data.get("post_caption") or "").strip()[:600],
            "scenes": scenes}


async def write_script(project: dict, variant: dict, cookies: dict) -> None:
    settings = project["settings"]
    model = settings.get("script_model") or TEMPLATE
    count = SCENES_FOR.get(int(settings.get("duration") or 30), 6)
    if model == TEMPLATE:
        script = template_script(project, variant["strategy"])
    else:
        provider, key, raw = route(cookies, model)
        if not key:
            raise ProviderError(f"Connect {provider.name} in Connections first.", 401)
        status, data = await provider.chat(key, {"model": raw, "temperature": 0.8,
                                                 "messages": [{"role": "user", "content": _ask_for_script(project, variant["strategy"])}]})
        if status >= 400:
            message = (data.get("error") or {}).get("message") if isinstance(data.get("error"), dict) else None
            raise ProviderError(message or "The model could not write the script.", status)
        try:
            reply = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise ProviderError("The model gave no answer.", 502) from None
        script = _parse_script(reply, count)
    images = len(project["product"].get("images") or [])
    source = settings.get("visual") or "product"
    if source == "product" and not images:
        source = "image"
    variant.update(title=script["title"], post_caption=script["post_caption"], render=None,
                   scenes=[new_scene(sc["narration"], sc["visual"], sc["caption"], source, i % max(images, 1))
                           for i, sc in enumerate(script["scenes"])])


# ── scene pieces ─────────────────────────────────────────────────────────────────────────
def _record(model: str, mode: str, prompt: str) -> str:
    return library.add_creation(provider="tiktok-shop", mode=mode, body={"model": model, "prompt": prompt}, params=None,
                                tool="tiktok_shop", running=True)


async def make_image(project: dict, scene: dict, cookies: dict, opts: dict) -> None:
    model_id = project["settings"].get("image_model") or ""
    host = _find(opts["image_models"], model_id)
    prompt = (scene.get("visual") or project["product"].get("name") or "product photo")[:1500]
    body: dict = {"model": model_id, "prompt": prompt, "aspect_ratio": "9:16", "n": 1}
    product = _product_image(project, scene)
    if product and host and host.get("refs"):
        body["prompt"] = prompt + ". Keep the product exactly as in the reference photo."
        body["input_references"] = [{"type": "image_url", "image_url": {"url": product}}]
    creation = _record(model_id, "images", prompt)
    try:
        if localgen.is_local(model_id):
            outputs = await localgen.generate_image(body)
        else:
            provider, key, raw = route(cookies, model_id)
            if not key:
                raise ProviderError(f"Connect {provider.name} in Connections first.", 401)
            outputs = await provider.generate_image(key, await publish_local(provider, key, {**body, "model": raw}, {}))
        if not outputs:
            raise ProviderError("The model returned no picture.", 502)
        url = await keep(outputs[0], "png")
    except ProviderError as exc:
        library.finish_creation(creation, error=exc.message, status=exc.status)
        raise
    library.finish_creation(creation, media=[url])
    scene["image"] = {"url": url, "sig": image_sig(scene), "model": model_id}


async def make_video(project: dict, scene: dict, cookies: dict, opts: dict) -> None:
    model_id = project["settings"].get("video_model") or ""
    host = _find(opts["video_models"], model_id)
    frame = start_frame(project, scene)
    if not host or not frame:
        raise ProviderError("This scene needs a picture before its video.", 400)
    secs = _video_secs(host, _secs_of(scene))
    prompt = ((scene.get("visual") or "") + ". Smooth natural camera motion, the product stays the same.")[:1500]
    body = {"model": model_id, "prompt": prompt, "aspect_ratio": "9:16", "duration_secs": secs, "start_image_url": frame}
    if host.get("resolution"):
        body["resolution"] = host["resolution"]
    creation = _record(model_id, "video", prompt)
    try:
        if localgen.is_local(model_id):
            output = await localgen.generate_video(localgen.video_job(body, library.file_path))
        else:
            provider, key, raw = route(cookies, model_id)
            if not key:
                raise ProviderError(f"Connect {provider.name} in Connections first.", 401)
            job = await provider.start_video(key, await publish_local(provider, key, {**body, "model": raw}, {}))
            output = None
            for _ in range(240):                     # up to 20 minutes
                await asyncio.sleep(5)
                status = await provider.video_status(key, job)
                if status.state == "done" and status.outputs:
                    output = status.outputs[0]
                    break
                if status.state == "failed":
                    raise ProviderError(status.error or "The video failed.", 502)
            if output is None:
                raise ProviderError("The video took too long.", 504)
        url = await keep(output, "mp4")
    except ProviderError as exc:
        library.finish_creation(creation, error=exc.message, status=exc.status)
        raise
    library.finish_creation(creation, media=[url])
    scene["video"] = {"url": url, "sig": video_sig(project, scene), "model": model_id}


async def make_audio(project: dict, scene: dict, cookies: dict) -> None:
    voice_id = project["settings"].get("voice") or ""
    model, _, voice = voice_id.partition("|")
    provider, key, raw = route(cookies, model)
    if not key:
        raise ProviderError(f"Connect {provider.name} in Connections first.", 401)
    url = await keep(await provider.speech(key, raw, voice, scene["narration"].strip()[:1500]), "mp3")
    path = library.file_path(url)
    secs = await _duration(path) if path else None
    scene["audio"] = {"url": url, "sig": audio_sig(project, scene), "secs": secs, "voice": voice_id}


# ── assembly ─────────────────────────────────────────────────────────────────────────────
_ffmpeg = asyncio.Semaphore(1)


async def _ff(*args: str, cwd: Optional[str] = None, timeout: float = 900) -> None:
    proc = await asyncio.create_subprocess_exec("ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args,
                                                cwd=cwd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
    try:
        _, err = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise ProviderError("Putting the video together took too long.", 504) from None
    if proc.returncode:
        raise ProviderError("ffmpeg: " + err.decode("utf-8", "replace").strip()[-240:], 500)


async def _duration(path: Path) -> Optional[float]:
    proc = await asyncio.create_subprocess_exec("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                                "default=nk=1:nw=1", str(path), stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.DEVNULL)
    out, _ = await proc.communicate()
    try:
        return round(float(out.decode().strip()), 3)
    except ValueError:
        return None


def caption_chunks(text: str, start: float, secs: float) -> list[dict]:
    """The narration in short pieces (at most 3 words), each shown while it is spoken: time is split by length."""
    words = text.split()
    chunks, cur = [], []
    for word in words:
        if cur and (len(cur) >= 3 or len(" ".join(cur + [word])) > 22):
            chunks.append(" ".join(cur))
            cur = []
        cur.append(word)
        if re.search(r"[.!?…:]$", word):
            chunks.append(" ".join(cur))
            cur = []
    if cur:
        chunks.append(" ".join(cur))
    total = sum(len(c) + 2 for c in chunks) or 1
    out, t = [], start
    for chunk in chunks:
        length = secs * (len(chunk) + 2) / total
        out.append({"start": round(t, 3), "end": round(t + length, 3), "text": chunk})
        t += length
    return out


def _ass_time(t: float) -> str:
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _ass_text(text: str) -> str:
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def ass(captions: list[dict], heads: list[dict]) -> str:
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
             "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, "
             "MarginV, Encoding",
             "Style: Say,Arial,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,2,2,80,80,520,1",
             "Style: Head,Arial,70,&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,0,0,3,18,0,8,90,90,230,1",
             "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for c in captions:
        lines.append(f"Dialogue: 0,{_ass_time(c['start'])},{_ass_time(c['end'])},Say,,0,0,0,,{_ass_text(c['text'].upper())}")
    for h in heads:
        lines.append(f"Dialogue: 1,{_ass_time(h['start'])},{_ass_time(h['end'])},Head,,0,0,0,,{_ass_text(h['text'])}")
    return "\n".join(lines) + "\n"


def srt(captions: list[dict]) -> str:
    def t(x: float) -> str:
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{i}\n{t(c['start'])} --> {t(c['end'])}\n{c['text']}\n" for i, c in enumerate(captions, 1))


def _zoom(i: int, frames: int) -> str:
    n = max(2, frames)
    z, x, y = [(f"1+0.12*on/{n}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
               (f"1.12-0.12*on/{n}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"),
               ("1.1", f"(iw-iw/zoom)*on/{n}", "ih/2-(ih/zoom/2)"),
               ("1.1", "iw/2-(iw/zoom/2)", f"(ih-ih/zoom)*(1-on/{n})")][i % 4]
    return f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={W}x{H}:fps={FPS}"


async def render(project: dict, variant: dict) -> None:
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        raise ProviderError("Install ffmpeg to put the video together.", 400)
    settings = project["settings"]
    if not variant["scenes"]:
        raise ProviderError("This variation has no script yet.", 400)
    pieces = []
    for n, scene in enumerate(variant["scenes"], 1):
        media = media_of(project, scene)
        path = library.file_path(media[0]) if media else None
        if not media or not path:
            raise ProviderError(f"Scene {n} has no picture or video yet.", 400)
        audio = None
        if settings.get("voice") and scene.get("narration", "").strip():
            if not _fresh(scene.get("audio"), audio_sig(project, scene)):
                raise ProviderError(f"Scene {n} has no narration for its current text yet.", 400)
            audio = library.file_path(scene["audio"]["url"])
        pieces.append((scene, media[1], path, audio, _secs_of(scene) if audio else _secs_of({**scene, "audio": None})))
    work = tempfile.mkdtemp(prefix="oh-shop-")
    try:
        async with _ffmpeg:
            segs, captions, heads, t = [], [], [], 0.0
            for i, (scene, kind, path, audio, secs) in enumerate(pieces):
                seg = os.path.join(work, f"s{i:02d}.mp4")
                cover = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
                if kind == "image":
                    frames = int(round(secs * FPS))
                    vin = ["-loop", "1", "-framerate", str(FPS), "-i", str(path)]
                    vf = f"scale={int(W * 1.25)}:{int(H * 1.25)}:force_original_aspect_ratio=increase,crop={int(W * 1.25)}:{int(H * 1.25)},{_zoom(i, frames)},setsar=1,format=yuv420p"
                else:
                    vin = ["-stream_loop", "-1", "-i", str(path)]
                    vf = f"{cover},fps={FPS},format=yuv420p"
                ain = ["-i", str(audio)] if audio else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
                await _ff(*vin, *ain, "-map", "0:v:0", "-map", "1:a:0", "-vf", vf,
                          "-af", "aresample=44100,aformat=channel_layouts=stereo,apad", "-t", f"{secs:.3f}",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(FPS), "-c:a", "aac",
                          "-b:a", "160k", seg)
                segs.append(seg)
                spoken = float(scene["audio"]["secs"]) if audio and scene["audio"].get("secs") else secs - 0.3
                captions += caption_chunks(scene.get("narration", ""), t + 0.05, max(0.5, spoken - 0.05))
                if settings.get("headline") and scene.get("caption", "").strip():
                    heads.append({"start": t, "end": t + secs, "text": scene["caption"].strip()})
                t += secs
            with open(os.path.join(work, "list.txt"), "w", encoding="utf-8") as f:
                f.write("".join(f"file '{os.path.basename(s)}'\n" for s in segs))
            await _ff("-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "joined.mp4", cwd=work)
            final, burned = "joined.mp4", False
            wanted = (captions if settings.get("captions") else []), heads
            if wanted[0] or wanted[1]:
                Path(work, "captions.ass").write_text(ass(*wanted), "utf-8")
                try:
                    await _ff("-i", "joined.mp4", "-vf", "subtitles=captions.ass", "-c:v", "libx264", "-preset", "veryfast",
                              "-crf", "21", "-c:a", "copy", "-movflags", "+faststart", "final.mp4", cwd=work)
                    final, burned = "final.mp4", True
                except ProviderError as exc:      # an ffmpeg without libass: the video goes out without burned captions
                    log.warning("captions could not be burned in: %s", exc.message)
            if final == "joined.mp4":
                await _ff("-i", "joined.mp4", "-c", "copy", "-movflags", "+faststart", "final.mp4", cwd=work)
            data = Path(work, "final.mp4").read_bytes()
        url = library.save_file(data, "video/mp4", "mp4")
        creation = library.add_creation(provider="tiktok-shop", mode="video",
                                        body={"model": "tiktok-shop", "prompt": f"{project['product'].get('name') or 'Produto'} · {variant.get('title') or ''}"},
                                        params={"project": project["id"], "variant": variant["id"]}, tool="tiktok_shop",
                                        running=True)
        library.finish_creation(creation, media=[url])
        variant["render"] = {"url": url, "sig": render_sig(project, variant), "secs": round(t, 2), "captions": captions,
                             "burned": burned, "at": int(time.time())}
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ── the runner ───────────────────────────────────────────────────────────────────────────
def _job(project: dict, **fields) -> None:
    project["job"] = {**(project.get("job") or {}), **fields}
    save(project)


async def _execute(project_id: str, tasks: list[dict], cookies: dict, opts: dict) -> None:
    project = load(project_id)
    done = 0
    try:
        for task in tasks:
            if project_id in _cancel:
                break
            v = _variant(project, task["variant"])
            step = task.get("step") or "missing"
            v["error"] = ""

            async def do(label: str, coro, scene: Optional[dict] = None) -> bool:
                nonlocal done
                _job(project, label=label)
                try:
                    await coro
                    if scene is not None:
                        scene["error"] = ""
                    return True
                except ProviderError as exc:
                    (scene if scene is not None else v)["error"] = exc.message
                    return False
                except Exception as exc:  # noqa: BLE001 — one step must not stop the others
                    log.exception("tiktok shop step failed")
                    (scene if scene is not None else v)["error"] = f"Falhou: {type(exc).__name__}"
                    return False
                finally:
                    done += 1
                    _job(project, done=done)

            name = v.get("title") or STRATEGIES.get(v["strategy"], ("Variação",))[0]
            if step in ("missing", "script"):
                if step == "script" or not v["scenes"]:
                    if not await do(f"{name}: roteiro", write_script(project, v, cookies)):
                        continue
                if step == "script":
                    continue
                for n, scene in enumerate(list(v["scenes"]), 1):
                    for piece in scene_steps(project, scene):
                        if project_id in _cancel:
                            break
                        ok = await do(f"{name}: cena {n} · {piece}", _piece(piece, project, scene, cookies, opts), scene)
                        if not ok:
                            break
                await do(f"{name}: montagem", render(project, v))
            elif step == "render":
                await do(f"{name}: montagem", render(project, v))
            else:
                scene = _scene(v, task["scene"])
                n = v["scenes"].index(scene) + 1
                pieces = ["image", "video"] if step == "video" and not start_frame(project, scene) else [step]
                ok = True
                for piece in pieces:
                    ok = ok and await do(f"{name}: cena {n} · {piece}", _piece(piece, project, scene, cookies, opts), scene)
                if ok and step == "video":           # what you asked to make for this scene is what it now shows
                    scene["source"] = "video"
                elif ok and step == "image" and scene.get("source") != "video":
                    scene["source"] = "image"
                # the rest of the video is kept: only the assembly runs again (free, on this computer)
                if ok and v.get("render") and all(media_of(project, s) for s in v["scenes"]):
                    await do(f"{name}: montagem", render(project, v))
        _job(project, running=False, label="", error="Parado por você." if project_id in _cancel else "")
    except Exception as exc:  # noqa: BLE001
        log.exception("tiktok shop run failed")
        _job(project, running=False, label="", error=getattr(exc, "message", None) or "A produção falhou.")
    finally:
        _running.pop(project_id, None)
        _cancel.discard(project_id)


def _piece(piece: str, project: dict, scene: dict, cookies: dict, opts: dict):
    if piece == "image":
        return make_image(project, scene, cookies, opts)
    if piece == "video":
        return make_video(project, scene, cookies, opts)
    return make_audio(project, scene, cookies)


# ── routes ───────────────────────────────────────────────────────────────────────────────
def _public(project: dict) -> dict:
    """The project for the page, with what each variation still needs."""
    for v in project["variants"]:
        v["needs"] = {s["id"]: scene_steps(project, s) for s in v["scenes"]}
        v["ready"] = bool(v["scenes"]) and all(media_of(project, s) for s in v["scenes"]) and not any(
            "audio" in steps for steps in v["needs"].values())
        v["fresh"] = bool(v.get("render")) and v["render"].get("sig") == render_sig(project, v)
    return project


@router.get(API + "/options")
async def get_options(request: Request):
    return await run_in_threadpool(options, dict(request.cookies))


@router.get(API + "/projects")
async def list_projects():
    out = []
    for path in sorted(_folder().glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            p = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        done = [v["render"]["url"] for v in p.get("variants") or [] if v.get("render")]
        out.append({"id": p["id"], "name": p["product"].get("name") or "", "variants": len(p.get("variants") or []),
                    "videos": len(done), "cover": (p["product"].get("images") or [None])[0], "updated": p.get("updated")})
    return {"projects": out}


@router.post(API + "/projects")
async def create_project(request: Request):
    body = await json_body(request)
    project = {"id": _new_id(), "created": int(time.time()), "product": {"name": "", "description": "", "audience": "",
               "offer": "", "images": []}, "settings": dict(DEFAULT_SETTINGS), "variants": [], "job": {}}
    _apply(project, body)
    save(project)
    return _public(project)


@router.get(API + "/projects/{project_id}")
async def get_project(project_id: str):
    return _public(load(project_id))


@router.delete(API + "/projects/{project_id}")
async def delete_project(project_id: str):
    project = load(project_id)
    _busy(project)
    _file(project_id).unlink(missing_ok=True)
    return {"ok": True}


def _text(value, limit: int) -> str:
    return str(value or "").strip()[:limit]


def _apply(project: dict, body: dict) -> None:
    product = body.get("product")
    if isinstance(product, dict):
        p = project["product"]
        for name, limit in (("name", 120), ("description", 3000), ("audience", 300), ("offer", 200)):
            if name in product:
                p[name] = _text(product[name], limit)
        if isinstance(product.get("images"), list):
            p["images"] = [u for u in product["images"] if isinstance(u, str) and library.file_path(u)][:8]
    settings = body.get("settings")
    if isinstance(settings, dict):
        s = project["settings"]
        for name in ("script_model", "image_model", "video_model", "voice"):
            if name in settings:
                s[name] = _text(settings[name], 300)
        if settings.get("visual") in ("product", "image", "video"):
            s["visual"] = settings["visual"]
        if settings.get("duration") in (15, 30, 45, 60):
            s["duration"] = settings["duration"]
        if settings.get("language") in LANGS:
            s["language"] = settings["language"]
        for name in ("captions", "headline"):
            if name in settings:
                s[name] = bool(settings[name])


@router.patch(API + "/projects/{project_id}")
async def edit_project(request: Request, project_id: str):
    project = load(project_id)
    _busy(project)
    _apply(project, await json_body(request))
    save(project)
    return _public(project)


@router.post(API + "/projects/{project_id}/variants")
async def add_variants(request: Request, project_id: str):
    """Empty variations, one per strategy: nothing is generated (or charged) here."""
    project = load(project_id)
    _busy(project)
    wanted = [s for s in (await json_body(request)).get("strategies") or [] if s in STRATEGIES]
    if not wanted:
        raise ProviderError("Pick at least one sales strategy.", 400)
    if len(project["variants"]) + len(wanted) > 12:
        raise ProviderError("A product can have at most 12 variations.", 400)
    for strategy in wanted:
        project["variants"].append({"id": _new_id()[:12], "strategy": strategy, "title": "", "post_caption": "",
                                    "scenes": [], "render": None, "error": ""})
    save(project)
    return _public(project)


@router.patch(API + "/projects/{project_id}/variants/{variant_id}")
async def edit_variant(request: Request, project_id: str, variant_id: str):
    """Edit the script by hand: titles, scenes (text, picture prompt, headline, source), add, remove or reorder scenes."""
    project = load(project_id)
    _busy(project)
    v = _variant(project, variant_id)
    body = await json_body(request)
    for name, limit in (("title", 80), ("post_caption", 600)):
        if name in body:
            v[name] = _text(body[name], limit)
    if isinstance(body.get("scenes"), list):
        old = {s["id"]: s for s in v["scenes"]}
        scenes = []
        for item in body["scenes"][:12]:
            if not isinstance(item, dict):
                continue
            scene = old.get(item.get("id")) or new_scene(source=project["settings"].get("visual") or "product",
                                                         index=len(scenes))
            for name, limit in (("narration", 400), ("visual", 600), ("caption", 60)):
                if name in item:
                    scene[name] = _text(item[name], limit)
            if item.get("source") in ("product", "image", "video", "upload"):
                scene["source"] = item["source"]
            if isinstance(item.get("product_index"), int) and item["product_index"] >= 0:
                scene["product_index"] = item["product_index"]
            if scene["source"] == "upload" and not scene.get("upload"):
                scene["source"] = "product" if project["product"].get("images") else "image"
            scenes.append(scene)
        v["scenes"] = scenes
    save(project)
    return _public(project)


@router.post(API + "/projects/{project_id}/variants/{variant_id}/scenes/{scene_id}/media")
async def replace_media(request: Request, project_id: str, variant_id: str, scene_id: str):
    """Use your own picture or video (already uploaded) for one scene. Free."""
    project = load(project_id)
    _busy(project)
    scene = _scene(_variant(project, variant_id), scene_id)
    url = str((await json_body(request)).get("url") or "")
    path = library.file_path(url)
    if not path:
        raise ProviderError("Upload the file first.", 400)
    kind = library.content_type_of(path).split("/")[0]
    if kind not in ("image", "video"):
        raise ProviderError("Use a picture or a video.", 400)
    scene.update(upload={"url": url, "kind": kind}, source="upload", error="")
    save(project)
    return _public(project)


@router.delete(API + "/projects/{project_id}/variants/{variant_id}")
async def delete_variant(project_id: str, variant_id: str):
    project = load(project_id)
    _busy(project)
    v = _variant(project, variant_id)
    project["variants"].remove(v)
    save(project)
    return _public(project)


def _tasks(project: dict, body: dict) -> list[dict]:
    tasks = body.get("tasks")
    if tasks == "all":
        tasks = [{"variant": v["id"], "step": "missing"} for v in project["variants"]]
    if not isinstance(tasks, list) or not tasks:
        raise ProviderError("Nothing to do.", 400)
    return [t for t in tasks if isinstance(t, dict)][:40]


@router.post(API + "/projects/{project_id}/plan")
async def get_plan(request: Request, project_id: str):
    """What would run and its estimated cost. Runs nothing."""
    project = load(project_id)
    tasks = _tasks(project, await json_body(request))
    opts = await run_in_threadpool(options, dict(request.cookies))
    items = plan(project, tasks, opts)
    return {"items": items, **totals(items), "connected": [p.id for p, _ in connected(request.cookies)]}


@router.post(API + "/projects/{project_id}/run")
async def run(request: Request, project_id: str):
    project = load(project_id)
    _busy(project)
    body = await json_body(request)
    tasks = _tasks(project, body)
    opts = await run_in_threadpool(options, dict(request.cookies))
    items = plan(project, tasks, opts)
    total = totals(items)
    if total["needs_confirmation"]:
        try:
            approved = float(body.get("max_usd"))
        except (TypeError, ValueError):
            approved = -1.0
        if body.get("confirmed") is not True or approved + 1e-6 < total["usd"] or int(body.get("unknown") or 0) < total["unknown"]:
            return error(402, "This would use paid or unpriced steps. Review the estimate and confirm first.")
    if any(i["step"] == "render" for i in items) and not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        raise ProviderError("Install ffmpeg to put the video together.", 400)
    project["job"] = {"running": True, "label": "Começando…", "done": 0, "total": len(items), "error": "",
                      "started": int(time.time()), "usd": total["usd"]}
    save(project)
    _running[project_id] = asyncio.create_task(_execute(project_id, tasks, dict(request.cookies), opts))
    return _public(project)


@router.post(API + "/projects/{project_id}/stop")
async def stop(project_id: str):
    load(project_id)
    if project_id in _running:
        _cancel.add(project_id)
    return {"ok": True}


@router.get(API + "/projects/{project_id}/variants/{variant_id}/captions.srt")
async def captions_file(project_id: str, variant_id: str):
    v = _variant(load(project_id), variant_id)
    if not v.get("render"):
        return error(404, "Put the video together first.")
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", v.get("title") or "legendas").strip("-") or "legendas"
    return PlainTextResponse(srt(v["render"]["captions"]), media_type="application/x-subrip",
                             headers={"Content-Disposition": f'attachment; filename="{name}.srt"'})
