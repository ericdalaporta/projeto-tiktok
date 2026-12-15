"""Chamadas às IAs do criador (as chaves ficam no servidor). Cada função devolve o arquivo gerado e, quando o
provedor informa, o custo real em US$ (OpenRouter e Runware informam; fal e WaveSpeed cobram pela tabela de preço,
que ias.py confere; Magic Hour cobra em créditos próprios).

Vídeo: o pedido é enviado uma vez e o id da tarefa no provedor é entregue a `ao_enviar` ANTES da espera, para que o
criador o guarde. Com `tarefa` (o que foi guardado), a função não envia de novo: só consulta a mesma tarefa (depois
de uma queda, de "Parar" ou de uma falha no download), sem nova inferência nem nova cobrança.
FalhaRemota = o provedor disse que a geração falhou (nada a retomar); outros erros (rede, tempo) podem ser retomados."""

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


class FalhaRemota(ProviderError):
    """O provedor concluiu a tarefa com erro: não há resultado a buscar."""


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
async def texto(key: str, opcao: dict, prompt: str, imagem: Optional[Path], temperatura: float) -> tuple[str, float, bool]:
    """Resposta, consumo em US$ e indicação de valor informado via usage.cost (senão, estimado)."""
    conteudo: list = [{"type": "text", "text": prompt}]
    if imagem:
        conteudo.append({"type": "image_url", "image_url": {"url": data_url(imagem)}})
    corpo = {"model": opcao["id"], "temperature": temperatura, "max_tokens": ias.TEXTO_MAX_SAIDA,
             "response_format": {"type": "json_object"}, "usage": {"include": True},
             "messages": [{"role": "user", "content": conteudo}]}
    if opcao["id"].endswith(":free"):        # modelos de raciocínio gastariam a saída limitada antes do JSON;
        corpo["reasoning"] = {"enabled": False}     # sem raciocínio, o modo JSON faz alguns devolverem só "{}"
        corpo.pop("response_format")              # (o JSON é extraído do texto da resposta)
    status, data = await PROVIDERS["openrouter"].chat(key, corpo)
    if status == 400 and "response_format" in json.dumps(data):          # modelo sem modo JSON: pede só no texto
        corpo.pop("response_format")
        status, data = await PROVIDERS["openrouter"].chat(key, corpo)
    if status >= 400:
        raise ProviderError(kit.message("OpenRouter", data, status), status)
    uso = data.get("usage") or {}
    custo = uso.get("cost")
    if custo is None:
        if uso.get("prompt_tokens") is None or uso.get("completion_tokens") is None:
            custo = ias.custo_texto(opcao)
        else:
            custo = uso["prompt_tokens"] * opcao.get("in", 0) + uso["completion_tokens"] * opcao.get("out", 0)
    resposta = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    return resposta, float(custo or 0), uso.get("cost") is not None


async def texto_gemini(key: str, modelo: str, prompt: str, imagem: Optional[Path], temperatura: float) -> str:
    """Resposta (JSON em texto) da API direta do Google. Sem faturamento no projeto, não há cobrança: acima da cota
    gratuita o Google recusa (429)."""
    from providers import gemini
    partes: list = [{"text": prompt}]
    if imagem:
        partes.append({"inline_data": {"mime_type": library.content_type_of(imagem) or "image/png",
                                       "data": base64.b64encode(imagem.read_bytes()).decode()}})
    d = await kit.ok_json("Google Gemini", "POST", f"{gemini.API}/models/{modelo}:generateContent",
                          headers={"x-goog-api-key": key}, json={
                              "contents": [{"role": "user", "parts": partes}],
                              "generationConfig": {"temperature": temperatura, "maxOutputTokens": ias.TEXTO_MAX_SAIDA,
                                                   "responseMimeType": "application/json"}})
    partes = ((d.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
    return "".join(str(p.get("text") or "") for p in partes if not p.get("thought"))


Aviso = Optional[Callable[[dict], None]]


def _avisar(ao_enviar: Aviso, tarefa: dict) -> None:
    if ao_enviar:
        ao_enviar(tarefa)


# ── fal.ai (fila) ──────────────────────────────────────────────────────────────────────────
async def fal(key: str, esquema: dict, entrada: dict, parar: Callable[[], bool], tarefa: Optional[dict] = None,
              ao_enviar: Aviso = None) -> dict:
    cab = {"Authorization": f"Key {key}"}
    if not (tarefa and tarefa.get("status_url") and tarefa.get("response_url")):
        job = await kit.ok_json("fal.ai", "POST", f"{FILA_FAL}/{esquema['post']}", headers=cab, json=entrada)
        if not job.get("status_url") or not job.get("response_url"):
            raise ProviderError("O fal não aceitou o pedido.", 502)
        tarefa = {"prov": "fal", "id": str(job.get("request_id") or ""), "status_url": job["status_url"],
                  "response_url": job["response_url"]}
        _avisar(ao_enviar, tarefa)

    async def consulta():
        estado = await kit.ok_json("fal.ai", "GET", tarefa["status_url"], headers=cab)
        if estado.get("status") == "COMPLETED":
            return await kit.ok_json("fal.ai", "GET", tarefa["response_url"], headers=cab)
        if estado.get("status") in ("FAILED", "ERROR", "CANCELLED"):
            raise FalhaRemota(str(estado.get("error") or "O fal não conseguiu gerar."), 502)
        return None
    return await _esperar(consulta, parar)


# ── WaveSpeedAI ────────────────────────────────────────────────────────────────────────────
async def wavespeed(key: str, modelo: str, entrada: dict, parar: Callable[[], bool], tarefa: Optional[dict] = None,
                    ao_enviar: Aviso = None) -> str:
    cab = {"Authorization": f"Bearer {key}"}
    pid = (tarefa or {}).get("id")
    if not pid:
        r = await kit.ok_json("WaveSpeedAI", "POST", f"{WAVESPEED}/{modelo}", headers=cab, json=entrada)
        pid = (r.get("data") or {}).get("id")
        if not pid:
            raise ProviderError("A WaveSpeedAI não aceitou o pedido.", 502)
        _avisar(ao_enviar, {"prov": "wavespeed", "id": pid})

    async def consulta():
        d = (await kit.ok_json("WaveSpeedAI", "GET", f"{WAVESPEED}/predictions/{pid}/result", headers=cab)).get("data") or {}
        if d.get("status") == "completed" and d.get("outputs"):
            saida = d["outputs"][0]
            return saida if isinstance(saida, str) else saida.get("url")
        if d.get("status") == "failed":
            raise FalhaRemota(str(d.get("error") or "A WaveSpeedAI não conseguiu gerar."), 502)
        return None
    return await _esperar(consulta, parar)


# ── Runware ────────────────────────────────────────────────────────────────────────────────
def _runware_erro(data: dict, uid: str) -> Optional[str]:
    for e in data.get("errors") or []:
        if not isinstance(e, dict) or e.get("taskUUID") in (None, uid):
            return str((e or {}).get("message") or "A Runware recusou o pedido.")
    return None


async def runware(key: str, pedido: dict, parar: Callable[[], bool], tarefa: Optional[dict] = None,
                  ao_enviar: Aviso = None) -> tuple[str, Optional[float]]:
    """(url, US$ cobrado ou None se a Runware não informou). Envio assíncrono (deliveryMethod "async"): o taskUUID é
    criado aqui e entregue a `ao_enviar` antes do envio; depois, "getResponse" com o mesmo UUID até o estado final.
    Com `tarefa`, só consulta (nunca reenvia o mesmo pedido)."""
    cab = {"Authorization": f"Bearer {key}"}
    uid = (tarefa or {}).get("id")
    if not uid:
        uid = str(uuid.uuid4())
        _avisar(ao_enviar, {"prov": "runware", "id": uid})      # guardado antes: uma resposta perdida é retomável
        corpo = {**pedido, "taskUUID": uid, "includeCost": True, "deliveryMethod": "async"}
        resp = await kit.call("Runware", "POST", RUNWARE, headers=cab, json=[corpo],
                              timeout=httpx.Timeout(120.0, connect=15.0))
        data = kit.body_of(resp)
        erro = _runware_erro(data, uid)
        if resp.status_code >= 500 or resp.status_code in (408, 429):
            raise ProviderError("A Runware não confirmou o envio. Retome a consulta sem reenviar.", 503)
        if resp.status_code >= 400 or erro:
            raise FalhaRemota(erro or kit.message("Runware", data, resp.status_code), resp.status_code or 502)

    async def consulta():
        resp = await kit.call("Runware", "POST", RUNWARE, headers=cab,
                              json=[{"taskType": "getResponse", "taskUUID": uid}], timeout=httpx.Timeout(60.0, connect=15.0))
        data = kit.body_of(resp)
        if resp.status_code >= 500 or resp.status_code in (408, 429):
            return None                                           # instabilidade: consulta de novo
        erro = _runware_erro(data, uid)
        if resp.status_code >= 400 or erro:
            # A consulta ter falhado não significa que a geração terminou com erro.
            raise ProviderError("Não foi possível consultar a cena. Tente retomar a mesma tarefa.", 502)
        item = next((d for d in data.get("data") or [] if d.get("taskUUID") in (None, uid)), {})
        estado = str(item.get("status") or "").lower()
        url = item.get("videoURL") or item.get("imageURL") or item.get("audioURL")
        if estado in ("error", "failed"):
            raise FalhaRemota(str(item.get("message") or "A Runware não conseguiu gerar."), 502)
        if url and estado in ("", "success"):
            custo = item.get("cost")
            return url, (float(custo) if custo is not None else None)
        return None                                               # "processing" (ou ainda sem item)
    return await _esperar(consulta, parar, 5.0)


# ── Magic Hour ─────────────────────────────────────────────────────────────────────────────
async def magichour(key: str, imagem: Path, prompt: str, segundos: int, parar: Callable[[], bool],
                    tarefa: Optional[dict] = None, ao_enviar: Aviso = None, modelo: str = "ltx-2.5") -> tuple[str, int]:
    """(url, créditos Magic Hour cobrados). Só para teste pessoal (a licença gratuita não é comercial)."""
    cab = {"Authorization": f"Bearer {key}"}
    if (tarefa or {}).get("id"):
        return await _magichour_espera(cab, {"id": tarefa["id"]}, parar)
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
        "name": "cena", "end_seconds": segundos, "model": modelo, "resolution": "480p",
        "style": {"prompt": prompt}, "assets": {"image_file_path": item["file_path"]}})
    if not job.get("id"):
        raise ProviderError("A Magic Hour não aceitou o pedido.", 502)
    _avisar(ao_enviar, {"prov": "magichour", "id": job["id"]})
    return await _magichour_espera(cab, job, parar)


async def saldo_magichour(key: str) -> int:
    """Créditos disponíveis na conta Magic Hour (GET /account, sem custo)."""
    if not key:
        raise ProviderError("Falta MAGIC_HOUR_API_KEY no servidor.", 401)
    conta = await kit.ok_json("Magic Hour", "GET", f"{MAGICHOUR}/account", headers={"Authorization": f"Bearer {key}"})
    return int(conta.get("credits") or 0)


async def _magichour_espera(cab: dict, job: dict, parar: Callable[[], bool]) -> tuple[str, int]:
    async def consulta():
        d = await kit.ok_json("Magic Hour", "GET", f"{MAGICHOUR}/video-projects/{job['id']}", headers=cab)
        if d.get("status") == "complete" and d.get("downloads"):
            return d["downloads"][0]["url"], int(d.get("credits_charged") or job.get("credits_charged") or 0)
        if d.get("status") in ("error", "canceled"):
            raise FalhaRemota(str((d.get("error") or {}).get("message") or "A Magic Hour não conseguiu gerar."), 502)
        return None
    return await _esperar(consulta, parar, 6.0)


# ── as três gerações do fluxo ──────────────────────────────────────────────────────────────
def pedido_runware(o: dict, prompt: str, imagem: str, segundos: int) -> dict:
    """videoInference com quadro inicial: sem width/height (o esquema proíbe dimensões junto de inputs.frameImages; a
    proporção vem da imagem, que já é vertical 9:16)."""
    par = o.get("parametros") or {}
    pedido = {"taskType": "videoInference", "model": o["id"], "positivePrompt": prompt, "duration": int(segundos),
              # a resolução do REGISTRO do modelo (720p/1080p nativos dos planos); antes era sempre 480p, e um modelo
              # 1080p da Runware seria pedido em 480p sem ninguém notar. Sem registro (modo gratuito antigo): 480p.
              "resolution": par.get("resolution") or "480p", "inputs": {"frameImages": [imagem]}, "outputFormat": "MP4"}
    if isinstance(par.get("settings"), dict):
        pedido["settings"] = dict(par["settings"])
    return pedido


async def video(cookies: dict, o: dict, imagem: Path, prompt: str, negativo: str, segundos: float,
                parar: Callable[[], bool], tarefa: Optional[dict] = None,
                ao_enviar: Aviso = None) -> tuple[Output, float, float, str]:
    """(arquivo, segundos cobrados, US$ cobrado, observação) de um clipe a partir da imagem. Com `tarefa` (do mesmo
    provedor), retoma a consulta em vez de enviar outro pedido."""
    pid, key = o["provider_id"], ias.chave_de(cookies, o["provider_id"])
    if not key:
        raise ProviderError(f"Falta {ias.CHAVES[pid]} no servidor.", 401)
    if tarefa and tarefa.get("prov") != pid:
        tarefa = None
    cobrado = ias.segundos_cobrados(o, segundos)
    if pid == "fal":
        entrada, cobrado = ias.pedido_video(o["esquema"], prompt, "" if tarefa else data_url(imagem), segundos, negativo)
        # parâmetros fixos do registro (ex.: resolução), só os que o esquema do modelo aceita. A resolução é a
        # promessa do plano: se o esquema não aceitar mais o campo, o pedido é recusado (nunca cai no padrão do
        # modelo, que pode ser menor) — falha fechada antes do envio, sem custo.
        par = o.get("parametros") or {}
        if "resolution" in par and "resolution" not in o["esquema"]["campos"]:
            raise ProviderError("O modelo não aceita mais a resolução pedida; nada foi enviado.", 409)
        entrada.update({k: x for k, x in par.items() if k in o["esquema"]["campos"]})
        url, tipo = ias.arquivo_do_resultado(await fal(key, o["esquema"], entrada, parar, tarefa, ao_enviar))
        return Output(url=url, content_type=tipo or "video/mp4"), cobrado, cobrado * o["usd"], ""
    if pid == "wavespeed":
        entrada = {} if tarefa else {"image": data_url(imagem), "prompt": prompt, "duration": int(cobrado),
                                     "resolution": "480p"}
        url = await wavespeed(key, o["id"], entrada, parar, tarefa, ao_enviar)
        return Output(url=url, content_type="video/mp4"), cobrado, cobrado * o["usd"], ""
    if pid == "runware":
        pedido = {} if tarefa else pedido_runware(o, prompt, data_url(imagem), int(cobrado))
        url, custo = await runware(key, pedido, parar, tarefa, ao_enviar)
        if custo is None:                 # a Runware não informou: registra pela tabela, marcado como estimado
            return Output(url=url, content_type="video/mp4"), cobrado, cobrado * o["usd"], "custo estimado (sem cost)"
        return Output(url=url, content_type="video/mp4"), cobrado, custo, ""
    if pid == "magichour":
        url, creditos = await magichour(key, imagem, prompt, int(cobrado), parar, tarefa, ao_enviar, o["id"])
        return Output(url=url, content_type="video/mp4"), cobrado, 0.0, f"{creditos} créditos Magic Hour (uso pessoal)"
    raise ProviderError("Provedor de vídeo desconhecido.", 500)


async def quadro(cookies: dict, o: dict, produto, prompt: str, parar: Callable[[], bool]) -> tuple[Output, float]:
    """`produto`: a foto do produto ou a lista de referências (foto do produto primeiro)."""
    key = ias.chave_de(cookies, "fal")
    if not key:
        raise ProviderError("Falta FAL_KEY no servidor.", 401)
    caminhos = list(produto) if isinstance(produto, (list, tuple)) else [produto]
    entrada = ias.pedido_quadro(o["esquema"], prompt, [data_url(x) for x in caminhos])
    url, tipo = ias.arquivo_do_resultado(await fal(key, o["esquema"], entrada, parar))
    return Output(url=url, content_type=tipo or "image/png"), float(o["usd"])


async def voz(cookies: dict, o: dict, texto_: str, genero: str, estilo: str, parar: Callable[[], bool],
              nome: str = "", idioma: str = "pt-BR") -> tuple[Output, float]:
    """`nome`: a voz exata escolhida na biblioteca (sem troca); vazio, a voz do gênero no estúdio. `idioma`: o idioma
    do vídeo (pt-BR, en, es), enviado ao modelo quando ele recebe o idioma."""
    pid = o["provider_id"]
    key = ias.chave_de(cookies, pid)
    if not key:
        raise ProviderError(f"Falta {ias.CHAVES[pid]} no servidor.", 401)
    familia = "elevenlabs" if "eleven" in o["id"] else "gemini"
    nome = nome or ias.VOZES[familia].get(genero) or ias.VOZES[familia]["feminina"]
    if pid == "gemini":
        from providers import gemini
        modelo = gemini.modelo_tts(os.environ.get("GEMINI_TTS_MODEL", ""))
        return await PROVIDERS["gemini"].speech(key, modelo, nome, texto_, style=estilo), 0.0
    entrada = ias.pedido_voz(o["esquema"], texto_, nome, estilo, idioma)
    url, tipo = ias.arquivo_do_resultado(await fal(key, o["esquema"], entrada, parar))
    return Output(url=url, content_type=tipo or "audio/mpeg"), ias.custo_voz(o, len(texto_))
