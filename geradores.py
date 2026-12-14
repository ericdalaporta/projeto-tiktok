"""Chamadas às IAs do criador (as chaves ficam no servidor). Cada função devolve o arquivo gerado e, quando o
provedor informa, o custo real em US$ (OpenRouter e Runware informam; fal e WaveSpeed cobram pela tabela de preço,
que ias.py confere; Magic Hour cobra em créditos próprios)."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import uuid
from pathlib import Path
from typing import Callable, Optional

import httpx

import ias
import library
from providers import PROVIDERS, ProviderError
from providers import _kit as kit
from providers.base import Output

FILA_FAL = "https://queue.fal.run"
WAVESPEED = "https://api.wavespeed.ai/api/v3"
RUNWARE = "https://api.runware.ai/v1"
MAGICHOUR = "https://api.magichour.ai/v1"
ESPERA = 900                     # segundos, no máximo, por geração


def data_url(path: Path) -> str:
    return f"data:{library.content_type_of(path)};base64,{base64.b64encode(path.read_bytes()).decode()}"


async def _esperar(consulta, parar: Callable[[], bool], intervalo: float = 4.0):
    """Repete `consulta()` até devolver algo diferente de None, ou até o tempo acabar / a pessoa parar."""
    for _ in range(int(ESPERA / intervalo)):
        if parar():
            raise ProviderError("Produção interrompida.", 499)
        feito = await consulta()
        if feito is not None:
            return feito
        await asyncio.sleep(intervalo)
    raise ProviderError("A geração demorou demais.", 504)


# ── texto (OpenRouter) ─────────────────────────────────────────────────────────────────────
async def texto(key: str, opcao: dict, prompt: str, imagem: Optional[Path], temperatura: float) -> tuple[str, float]:
    """(resposta, US$ cobrado). O custo vem de `usage.cost` da resposta; sem ele, dos tokens × preço da lista."""
    conteudo: list = [{"type": "text", "text": prompt}]
    if imagem:
        conteudo.append({"type": "image_url", "image_url": {"url": data_url(imagem)}})
    corpo = {"model": opcao["id"], "temperature": temperatura, "max_tokens": ias.TEXTO_MAX_SAIDA,
             "response_format": {"type": "json_object"}, "usage": {"include": True},
             "messages": [{"role": "user", "content": conteudo}]}
    status, data = await PROVIDERS["openrouter"].chat(key, corpo)
    if status == 400 and "response_format" in json.dumps(data):          # modelo sem modo JSON: pede só no texto
        corpo.pop("response_format")
        status, data = await PROVIDERS["openrouter"].chat(key, corpo)
    if status >= 400:
        raise ProviderError(kit.message("OpenRouter", data, status), status)
    uso = data.get("usage") or {}
    custo = uso.get("cost")
    if custo is None:
        custo = uso.get("prompt_tokens", 0) * opcao.get("in", 0) + uso.get("completion_tokens", 0) * opcao.get("out", 0)
    resposta = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    return resposta, float(custo or 0)


# ── fal.ai (fila) ──────────────────────────────────────────────────────────────────────────
async def fal(key: str, esquema: dict, entrada: dict, parar: Callable[[], bool]) -> dict:
    cab = {"Authorization": f"Key {key}"}
    job = await kit.ok_json("fal.ai", "POST", f"{FILA_FAL}/{esquema['post']}", headers=cab, json=entrada)

    async def consulta():
        estado = await kit.ok_json("fal.ai", "GET", job["status_url"], headers=cab)
        if estado.get("status") == "COMPLETED":
            return await kit.ok_json("fal.ai", "GET", job["response_url"], headers=cab)
        if estado.get("status") in ("FAILED", "ERROR", "CANCELLED"):
            raise ProviderError(str(estado.get("error") or "O fal não conseguiu gerar."), 502)
        return None
    return await _esperar(consulta, parar)


# ── WaveSpeedAI ────────────────────────────────────────────────────────────────────────────
async def wavespeed(key: str, modelo: str, entrada: dict, parar: Callable[[], bool]) -> str:
    cab = {"Authorization": f"Bearer {key}"}
    r = await kit.ok_json("WaveSpeedAI", "POST", f"{WAVESPEED}/{modelo}", headers=cab, json=entrada)
    pid = (r.get("data") or {}).get("id")
    if not pid:
        raise ProviderError("A WaveSpeedAI não aceitou o pedido.", 502)

    async def consulta():
        d = (await kit.ok_json("WaveSpeedAI", "GET", f"{WAVESPEED}/predictions/{pid}/result", headers=cab)).get("data") or {}
        if d.get("status") == "completed" and d.get("outputs"):
            saida = d["outputs"][0]
            return saida if isinstance(saida, str) else saida.get("url")
        if d.get("status") == "failed":
            raise ProviderError(str(d.get("error") or "A WaveSpeedAI não conseguiu gerar."), 502)
        return None
    return await _esperar(consulta, parar)


# ── Runware ────────────────────────────────────────────────────────────────────────────────
async def runware(key: str, tarefa: dict) -> tuple[str, float]:
    """(url, US$ cobrado). Este modelo da Runware só responde de forma síncrona."""
    tarefa = {"taskUUID": str(uuid.uuid4()), "includeCost": True, "deliveryMethod": "sync", **tarefa}
    resp = await kit.call("Runware", "POST", RUNWARE, headers={"Authorization": f"Bearer {key}"}, json=[tarefa],
                          timeout=httpx.Timeout(ESPERA, connect=15.0))
    data = kit.body_of(resp)
    if resp.status_code >= 400 or data.get("errors"):
        erro = (data.get("errors") or [{}])[0]
        raise ProviderError(str(erro.get("message") or kit.message("Runware", data, resp.status_code)), resp.status_code or 502)
    item = (data.get("data") or [{}])[0]
    url = item.get("videoURL") or item.get("imageURL") or item.get("audioURL")
    if not url:
        raise ProviderError("A Runware não devolveu arquivo.", 502)
    return url, float(item.get("cost") or 0)


# ── Magic Hour ─────────────────────────────────────────────────────────────────────────────
async def magichour(key: str, imagem: Path, prompt: str, segundos: int, parar: Callable[[], bool]) -> tuple[str, int]:
    """(url, créditos Magic Hour cobrados)."""
    cab = {"Authorization": f"Bearer {key}"}
    ext = imagem.suffix.lstrip(".").lower() or "png"
    up = await kit.ok_json("Magic Hour", "POST", f"{MAGICHOUR}/files/upload-urls", headers=cab,
                           json={"items": [{"type": "image", "extension": ext}]})
    item = (up.get("items") or [{}])[0]
    if not item.get("upload_url"):
        raise ProviderError("A Magic Hour não deu endereço para enviar a imagem.", 502)
    envio = await kit.call("Magic Hour", "PUT", item["upload_url"], headers={"Content-Type": library.content_type_of(imagem)},
                           content=imagem.read_bytes())
    if envio.status_code >= 400:
        raise ProviderError("Não foi possível enviar a imagem para a Magic Hour.", 502)
    job = await kit.ok_json("Magic Hour", "POST", f"{MAGICHOUR}/image-to-video", headers=cab, json={
        "name": "cena", "end_seconds": segundos, "model": "ltx-2.5", "resolution": "480p",
        "style": {"prompt": prompt}, "assets": {"image_file_path": item["file_path"]}})

    async def consulta():
        d = await kit.ok_json("Magic Hour", "GET", f"{MAGICHOUR}/video-projects/{job['id']}", headers=cab)
        if d.get("status") == "complete" and d.get("downloads"):
            return d["downloads"][0]["url"], int(d.get("credits_charged") or job.get("credits_charged") or 0)
        if d.get("status") in ("error", "canceled"):
            raise ProviderError(str((d.get("error") or {}).get("message") or "A Magic Hour não conseguiu gerar."), 502)
        return None
    return await _esperar(consulta, parar, 6.0)


# ── as três gerações do fluxo ──────────────────────────────────────────────────────────────
async def video(cookies: dict, o: dict, imagem: Path, prompt: str, negativo: str, segundos: float,
                parar: Callable[[], bool]) -> tuple[Output, float, float, str]:
    """(arquivo, segundos cobrados, US$ cobrado, observação) de um clipe a partir da imagem."""
    pid, key = o["provider_id"], ias.chave_de(cookies, o["provider_id"])
    if not key:
        raise ProviderError(f"Falta {ias.CHAVES[pid]} no servidor.", 401)
    cobrado = ias.segundos_cobrados(o, segundos)
    if pid == "fal":
        entrada, cobrado = ias.pedido_video(o["esquema"], prompt, data_url(imagem), segundos, negativo)
        url, tipo = ias.arquivo_do_resultado(await fal(key, o["esquema"], entrada, parar))
        return Output(url=url, content_type=tipo or "video/mp4"), cobrado, cobrado * o["usd"], ""
    if pid == "wavespeed":
        url = await wavespeed(key, o["id"], {"image": data_url(imagem), "prompt": prompt, "duration": int(cobrado),
                                             "resolution": "480p"}, parar)
        return Output(url=url, content_type="video/mp4"), cobrado, cobrado * o["usd"], ""
    if pid == "runware":
        url, custo = await runware(key, {"taskType": "videoInference", "model": o["id"], "positivePrompt": prompt,
                                         "duration": int(cobrado), "resolution": "480p", "width": 480, "height": 864,
                                         "inputs": {"frameImages": [data_url(imagem)]}, "outputFormat": "MP4"})
        return Output(url=url, content_type="video/mp4"), cobrado, custo or cobrado * o["usd"], ""
    if pid == "magichour":
        url, creditos = await magichour(key, imagem, prompt, int(cobrado), parar)
        return Output(url=url, content_type="video/mp4"), cobrado, 0.0, f"{creditos} créditos Magic Hour"
    raise ProviderError("Provedor de vídeo desconhecido.", 500)


async def quadro(cookies: dict, o: dict, produto: Path, prompt: str, parar: Callable[[], bool]) -> tuple[Output, float]:
    key = ias.chave_de(cookies, "fal")
    if not key:
        raise ProviderError("Falta FAL_KEY no servidor.", 401)
    entrada = ias.pedido_quadro(o["esquema"], prompt, data_url(produto))
    url, tipo = ias.arquivo_do_resultado(await fal(key, o["esquema"], entrada, parar))
    return Output(url=url, content_type=tipo or "image/png"), float(o["usd"])


async def voz(cookies: dict, o: dict, texto_: str, genero: str, estilo: str, parar: Callable[[], bool]) -> tuple[Output, float]:
    pid = o["provider_id"]
    key = ias.chave_de(cookies, pid)
    if not key:
        raise ProviderError(f"Falta {ias.CHAVES[pid]} no servidor.", 401)
    familia = "elevenlabs" if "eleven" in o["id"] else "gemini"
    nome = ias.VOZES[familia].get(genero) or ias.VOZES[familia]["feminina"]
    if pid == "gemini":
        modelo = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
        return await PROVIDERS["gemini"].speech(key, modelo, nome, f"{estilo}:\n{texto_}"), 0.0
    entrada = ias.pedido_voz(o["esquema"], texto_, nome, estilo)
    url, tipo = ias.arquivo_do_resultado(await fal(key, o["esquema"], entrada, parar))
    return Output(url=url, content_type=tipo or "audio/mpeg"), ias.custo_voz(o, len(texto_))
