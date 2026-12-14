"""Correções da auditoria (docs/auditoria): sem rede e sem custo.
Rode com: python -m unittest discover -s tests"""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("TSS_WEB", "1")
os.environ.setdefault("COTACAO_USD_BRL", "5.40")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import creditos  # noqa: E402
import criador  # noqa: E402
import geradores  # noqa: E402
import hospedagem  # noqa: E402
import ias  # noqa: E402
from providers import gemini  # noqa: E402


class Resposta:
    def __init__(self, status: int, corpo: dict):
        self.status_code, self.corpo = status, corpo


def _corpo(resp):
    return resp.corpo


class Runware(unittest.TestCase):
    def test_pedido_sem_dimensoes_com_quadro_inicial(self):
        o = {"id": "minimax:h3@lite"}
        pedido = geradores.pedido_runware(o, "hand opens the bottle", "data:image/png;base64,AAAA", 4)
        self.assertNotIn("width", pedido)
        self.assertNotIn("height", pedido)
        self.assertEqual(pedido["inputs"]["frameImages"], ["data:image/png;base64,AAAA"])
        self.assertEqual((pedido["taskType"], pedido["duration"], pedido["resolution"]), ("videoInference", 4, "480p"))

    def test_assincrono_guarda_uuid_antes_e_consulta_ate_o_fim(self):
        enviados, guardado = [], {}

        async def chamada(_nome, _metodo, _url, headers=None, json=None, timeout=None):
            enviados.append(json[0])
            if json[0]["taskType"] == "videoInference":
                self.assertEqual(guardado.get("id"), json[0]["taskUUID"])     # guardado ANTES do envio
                self.assertEqual(json[0]["deliveryMethod"], "async")
                return Resposta(200, {"data": [{"taskType": "videoInference", "taskUUID": json[0]["taskUUID"]}]})
            n = sum(1 for e in enviados if e["taskType"] == "getResponse")
            if n == 1:
                return Resposta(200, {"data": [{"taskUUID": json[0]["taskUUID"], "status": "processing"}]})
            return Resposta(200, {"data": [{"taskUUID": json[0]["taskUUID"], "status": "success",
                                            "videoURL": "https://r/v.mp4", "cost": 0.1}]})

        with patch.object(geradores.kit, "call", chamada), patch.object(geradores.kit, "body_of", _corpo), \
                patch.object(geradores.asyncio, "sleep", return_value=None):
            url, custo = asyncio.run(geradores.runware("k", {"taskType": "videoInference"}, lambda: False, None,
                                                       guardado.update))
        self.assertEqual((url, custo), ("https://r/v.mp4", 0.1))
        self.assertEqual([e["taskType"] for e in enviados], ["videoInference", "getResponse", "getResponse"])

    def test_retomar_nao_reenvia(self):
        enviados = []

        async def chamada(_nome, _metodo, _url, headers=None, json=None, timeout=None):
            enviados.append(json[0]["taskType"])
            return Resposta(200, {"data": [{"taskUUID": "u1", "status": "success", "videoURL": "https://r/v.mp4"}]})

        with patch.object(geradores.kit, "call", chamada), patch.object(geradores.kit, "body_of", _corpo):
            url, custo = asyncio.run(geradores.runware("k", {}, lambda: False, {"prov": "runware", "id": "u1"}))
        self.assertEqual(enviados, ["getResponse"])
        self.assertIsNone(custo)                       # sem "cost": o criador registra como estimado

    def test_erro_remoto_e_definitivo(self):
        async def chamada(*_a, json=None, **_k):
            return Resposta(200, {"data": [{"taskUUID": "u1", "status": "error", "message": "bloqueado"}]})

        with patch.object(geradores.kit, "call", chamada), patch.object(geradores.kit, "body_of", _corpo):
            with self.assertRaises(geradores.FalhaRemota):
                asyncio.run(geradores.runware("k", {}, lambda: False, {"prov": "runware", "id": "u1"}))


class GeminiTTS(unittest.TestCase):
    def test_modelo_desligado_vira_o_vigente(self):
        self.assertEqual(gemini.modelo_tts("gemini-2.5-flash-preview-tts"), gemini.TTS_MODEL)
        self.assertEqual(gemini.modelo_tts(""), "gemini-3.8-flash-lite-tts")

    def test_estilo_nao_entra_na_transcricao_do_3x(self):
        self.assertEqual(gemini._transcricao("gemini-3.8-flash-lite-tts", "Olá", "Fale animado"), "Olá")
        self.assertIn("Fale animado", gemini._transcricao("gemini-2.5-flash-preview-tts", "Olá", "Fale animado"))

    def test_wav_pronto_nao_ganha_outro_cabecalho(self):
        wav = gemini.kit.wav(b"\x00\x00" * 100, 24000)
        self.assertEqual(gemini.audio_de(wav, "audio/wav").content, wav)
        self.assertEqual(gemini.audio_de(b"\x00\x00" * 100, "audio/L16;rate=24000").content, wav)


def _ver(*mids, **extra) -> dict:
    """Uma verificação de catálogo falsa em que os modelos pedidos estão ativos."""
    ver = {"fal": {}, "openrouter": {}, "outros": {}}
    for mid in mids:
        if mid in ias.OPENROUTER:
            ver["openrouter"][mid] = {"prov": "openrouter", "rotulo": mid, "criador": "", "finalidade": "texto",
                                      "ativo": True, "erro": "", "gratis": mid.endswith(":free"),
                                      "in": 0.25e-6, "out": 1.5e-6, "imagem": 0}
            continue
        r = ias._base(mid)
        r.update(ativo=True, verificado=True, licenca="personal" if r["prov"] == "magichour" else "commercial")
        if mid.startswith("fal-ai/longcat"):
            fps = 15 if "480p" in mid else 30
            r["esquema"] = {"post": mid, "obrigatorios": ["image_url"], "campos": {
                "prompt": {"tipos": ["string"]}, "image_url": {"tipos": ["string"]},
                "num_frames": {"tipos": ["integer"], "min": 17, "max": 961}, "fps": {"tipos": ["integer"], "default": fps}}}
        r.update(extra.get(mid, {}))
        ver["fal" if r["prov"] == "fal" else "outros"][mid] = r
    return ver


class ModoGratuito(unittest.TestCase):
    def escolher(self, ver, env):
        with patch.dict(os.environ, env), patch.object(ias, "chave_de", return_value="k"), \
                patch.object(ias, "chave", return_value={"estado": "nao_testada"}), \
                patch.object(ias, "_bonus_restante", return_value=ias.bonus_runware()):
            return ias.escolher(ver, "gratuito", {})

    def test_sem_prova_de_gratuidade_nada_e_usado(self):
        ver = _ver("google/gemma-4-31b-it:free", "minimax:h3@lite", "ltx-2.5", "gemini-tts")
        e = self.escolher(ver, {"GEMINI_SEM_FATURAMENTO": "0", "RUNWARE_BONUS_USD": "0", "RUNWARE_SEM_RECARGA": "0",
                                "MAGIC_HOUR_TESTE_PESSOAL": "0", "TSS_WEB": "1"})
        self.assertEqual(e["texto"]["id"], "google/gemma-4-31b-it:free")    # ":free" não cobra
        self.assertIsNone(e["video"])
        self.assertIsNone(e["voz"])

    def test_com_bonus_declarado(self):
        ver = _ver("google/gemma-4-31b-it:free", "minimax:h3@lite", "ltx-2.5", "gemini-tts")
        e = self.escolher(ver, {"GEMINI_SEM_FATURAMENTO": "1", "RUNWARE_BONUS_USD": "2", "RUNWARE_SEM_RECARGA": "1",
                                "TSS_WEB": "1"})
        self.assertEqual((e["video"]["id"], e["voz"]["id"]), ("minimax:h3@lite", "gemini-tts"))
        self.assertFalse(e["uso_pessoal"])

    def test_magic_hour_so_teste_pessoal_local(self):
        ver = _ver("google/gemma-4-31b-it:free", "ltx-2.5", "gemini-tts")
        no_site = self.escolher(ver, {"MAGIC_HOUR_TESTE_PESSOAL": "1", "TSS_WEB": "1", "GEMINI_SEM_FATURAMENTO": "1"})
        self.assertIsNone(no_site["video"])
        local = self.escolher(ver, {"MAGIC_HOUR_TESTE_PESSOAL": "1", "TSS_WEB": "0", "GEMINI_SEM_FATURAMENTO": "1"})
        self.assertEqual(local["video"]["id"], "ltx-2.5")
        self.assertTrue(local["uso_pessoal"])

    def test_opcao_nao_confirmada_agora_fica_de_fora(self):
        ver = _ver("google/gemma-4-31b-it:free", "minimax:h3@lite", "gemini-tts",
                   **{"minimax:h3@lite": {"verificado": False}})
        e = self.escolher(ver, {"GEMINI_SEM_FATURAMENTO": "1", "RUNWARE_BONUS_USD": "2", "RUNWARE_SEM_RECARGA": "1"})
        self.assertIsNone(e["video"])

    def test_item_pago_e_recusado_no_gratuito(self):
        v = {"id": "x" * 32}
        with self.assertRaises(hospedagem.Recusado):
            criador._gratuito_ok(v, {"modo": "gratuito"}, [{"usd": 0.01, "provider_id": "fal"}])
        with patch.object(ias, "_bonus_restante", return_value=0.05):
            with self.assertRaises(hospedagem.Recusado):          # o bônus não cobre: nada é enviado
                criador._gratuito_ok(v, {"modo": "gratuito"}, [{"usd": 0.1, "provider_id": "runware"}])
            self.assertEqual(criador._gratuito_ok(v, {"modo": "gratuito"},
                                                  [{"usd": 0.04, "provider_id": "runware"}]), 0.04)


class Orcamento(unittest.TestCase):
    def escolher(self, ver):
        with patch.object(ias, "chave_de", return_value="k"), \
                patch.object(ias, "chave", return_value={"estado": "nao_testada"}):
            return ias.escolher(ver, "economico", {})

    def test_economico_sem_quadro_intermediario_e_abaixo_da_meta(self):
        ver = _ver("google/gemini-3.1-flash-lite", "fal-ai/longcat-video/distilled/image-to-video/480p",
                   "google/gemini-3.8-flash-lite-tts")
        e = self.escolher(ver)
        self.assertIsNone(e.get("quadro"))
        self.assertEqual(ias.PLANO["economico"]["quadros"], 0)
        est = ias.estimar(e, 15)
        self.assertEqual(est["partes"]["quadro"], 0)
        self.assertLess(est["brl"], 0.33)

    def test_substituto_caro_nao_entra(self):
        # sem o LongCat 480p, o próximo da lista (720p) ou a WaveSpeed passariam de R$ 0,33: sem vídeo de IA
        ver = _ver("google/gemini-3.1-flash-lite", "fal-ai/longcat-video/distilled/image-to-video/720p",
                   "minimax/h3-lite/image-to-video", "google/gemini-3.8-flash-lite-tts")
        e = self.escolher(ver)
        self.assertIsNone(e["video"])
        self.assertLess(ias.estimar(e, 15)["brl"], 0.33)
        self.assertTrue(any("orçamento" in a for a in e["avisos"]))


class Tempos(unittest.TestCase):
    def video(self, n):
        return {"roteiro": {"cenas": [{"narracao": "uma fala de teste " * (k + 1)} for k in range(n)]}}

    def conferir(self, limites):
        for a, b in zip(limites, limites[1:]):
            self.assertAlmostEqual(a["fim"], b["ini"], places=3)
        for t in limites:
            self.assertLess(t["ini"], t["fala_fim"])
            self.assertLessEqual(t["fala_fim"], t["fim"])

    def test_varios_casos(self):
        casos = [(3, 2.4, [[1.4, 1.9]]), (3, 14.5, [[4.0, 4.4], [9.0, 9.5]]), (5, 29.5, []),
                 (3, 12.0, [[0.0, 12.0]]),                       # tudo silêncio (tom abaixo do limiar)
                 (3, 10.0, [[0.0, 0.5], [0.6, 0.9], [9.6, 10.0]]), (7, 4.0, [[1.0, 1.2]])]
        for n, dur, pausas in casos:
            with self.subTest(n=n, dur=dur):
                self.conferir(criador.dividir(self.video(n), dur, pausas))

    def test_legendas_sem_sobreposicao(self):
        grupos = criador.blocos("um dois três quatro", 0.0, 2.0) + criador.blocos("cinco seis", 1.5, 3.0)
        out = criador.sem_sobrepor(grupos)
        for a, b in zip(out, out[1:]):
            self.assertLessEqual(a["fim"], b["ini"] + 1e-9)
        self.assertFalse(any(g["fim"] <= g["ini"] for g in out))

    def test_blocos_nao_passam_do_fim(self):
        g = criador.blocos("palavra outra mais uma", 1.0, 1.2)
        self.assertLessEqual(g[-1]["fim"], 1.2 + 1e-9)


class Registros(unittest.TestCase):
    def test_razao_corrompido_bloqueia_gasto(self):
        pasta = Path(tempfile.mkdtemp())
        arq = pasta / "creditos.jsonl"
        arq.write_text(json.dumps({"t": 1, "conta": "c", "tipo": "adicionado", "creditos": 50}) + "\n{quebrado\n", "utf-8")
        estado = (creditos._carregado, dict(creditos._saldos), creditos._ilegivel)
        try:
            with patch.object(creditos, "_arquivo", return_value=arq):
                creditos._carregado, creditos._ilegivel = False, ""
                creditos._saldos.clear()
                with self.assertRaises(hospedagem.Recusado) as r:
                    creditos.reservar("c", "v", 5)
                self.assertEqual(r.exception.status, 503)
                self.assertEqual(creditos._saldos["c"], 50)         # o histórico válido não foi descartado
        finally:
            creditos._carregado, creditos._ilegivel = estado[0], estado[2]
            creditos._saldos.clear()
            creditos._saldos.update(estado[1])

    def test_gastos_do_site_ilegiveis_nao_zeram(self):
        arq = Path(tempfile.mkdtemp()) / "gastos.json"
        arq.write_text("{quebrado", "utf-8")
        with patch.object(hospedagem, "_arquivo_gastos", return_value=arq), patch.object(hospedagem, "ATIVO", True):
            with self.assertRaises(hospedagem.Recusado) as r:
                hospedagem.reservar("v-ilegivel", 0.01)
            self.assertEqual(r.exception.status, 503)
            hospedagem.registrar("s", 0.01)                         # o gasto é guardado; o dia fica no teto
            self.assertGreaterEqual(json.loads(arq.read_text("utf-8"))["total"], hospedagem.LIMITE_DIA)
        hospedagem.liberar("v-ilegivel")

    def test_reserva_cobre_o_debito_por_chamada(self):
        chamadas = [0.00525, 0.00525]
        self.assertGreaterEqual(creditos.de_chamadas(chamadas), sum(creditos.de_usd(u) for u in chamadas))
        self.assertGreater(creditos.de_chamadas(chamadas), creditos.de_usd(sum(chamadas)))   # 16 > 15


class Envios(unittest.TestCase):
    def test_tipo_pelo_conteudo(self):
        self.assertEqual(criador.tipo_pelo_conteudo(b"\x89PNG\r\n\x1a\n...."), "image/png")
        self.assertEqual(criador.tipo_pelo_conteudo(b"\xff\xd8\xff\xe0"), "image/jpeg")
        self.assertEqual(criador.tipo_pelo_conteudo(b"RIFF\x00\x00\x00\x00WEBPVP8 "), "image/webp")
        self.assertEqual(criador.tipo_pelo_conteudo(b"\x00\x00\x00\x18ftypisom"), "video/mp4")
        self.assertEqual(criador.tipo_pelo_conteudo(b"invalido"), "")

    def test_hosts(self):
        with patch.object(hospedagem, "HOSTS", {"loja.exemplo.com.br"}):
            self.assertTrue(hospedagem.host_permitido("loja.exemplo.com.br"))
            self.assertTrue(hospedagem.host_permitido("loja.exemplo.com.br:443"))
            self.assertTrue(hospedagem.host_permitido("127.0.0.1:8080"))
            self.assertFalse(hospedagem.host_permitido("outro.exemplo.com"))


class PrimeiroVideoReal(unittest.TestCase):
    """Defeitos encontrados na primeira execução com as contas reais (gratuitas)."""

    def test_preco_promocional_da_runware(self):
        esquema = {"info": {"x-pricing": {"rates": [
            {"label": "480p", "unit": "durationSecond", "amount": 0.025, "saleAmount": 0.0125}]}}}

        async def falso_get(url, **_):
            return esquema
        with patch.object(ias, "_get", side_effect=falso_get), patch.object(ias, "chave_de", return_value=""):
            r = asyncio.run(ias._verificar_outros({}))["minimax:h3@lite"]
        self.assertTrue(r["verificado"])
        self.assertAlmostEqual(r["usd"], 0.0125)

    def test_runware_que_exige_fatura_sai_do_gratuito(self):
        env = {"RUNWARE_BONUS_USD": "0.05", "RUNWARE_SEM_RECARGA": "1"}
        o = {"provider_id": "runware", "id": "minimax:h3@lite"}
        with patch.dict(os.environ, env), patch.object(ias, "_lidos", return_value={}):
            self.assertEqual(ias.gratuidade(o), "")
        recusa = {"runware:minimax:h3@lite": {"ok": False, "mensagem": "Video Inference requires a paid invoice or "
                                                                         "at least $5 credit."}}
        with patch.dict(os.environ, env), patch.object(ias, "_lidos", return_value=recusa):
            self.assertIn("fatura paga", ias.gratuidade(o))

    def test_free_saturado_passa_ao_outro_free_nunca_ao_pago(self):
        ver = _ver("google/gemma-4-31b-it:free", "nvidia/nemotron-3.5-super-vl:free", "google/gemini-3.1-flash-lite")
        gemma = ias._opcao(ver, "google/gemma-4-31b-it:free")
        usados = []

        async def falso_texto(key, opcao, *a):
            usados.append(opcao["id"])
            if opcao["id"].startswith("google/gemma"):
                raise geradores.ProviderError("rate limit", 429)
            return '{"ok": true}', 0.0, True

        async def falsa_verificacao(*_a, **_k):
            return ver
        v = {"id": "teste-free", "sessao": ""}
        with patch.object(ias, "chave_de", return_value="k"), patch.object(ias, "verificar", falsa_verificacao), \
                patch.object(geradores, "texto", side_effect=falso_texto):
            self.assertEqual(asyncio.run(criador.perguntar(v, {}, gemma, "p", "roteiro")),
                             {"ok": True, "_modelo": "nvidia/nemotron-3.5-super-vl:free"})   # quem respondeu de fato
        self.assertEqual(usados, ["google/gemma-4-31b-it:free", "nvidia/nemotron-3.5-super-vl:free"])

    def test_magic_hour_envia_o_modelo_escolhido_em_480p(self):
        pedidos = []

        async def falso_ok_json(_nome, metodo, url, **kw):
            pedidos.append((url, kw.get("json")))
            if url.endswith("/files/upload-urls"):
                return {"items": [{"upload_url": "https://up", "file_path": "api-assets/x.png"}]}
            if url.endswith("/image-to-video"):
                return {"id": "job1", "credits_charged": 96}
            return {"status": "complete", "downloads": [{"url": "https://video.mp4"}], "credits_charged": 96}

        async def falso_call(*_a, **_k):
            return Resposta(200, {})
        img = Path(tempfile.mkdtemp(), "q.png")
        img.write_bytes(b"\x89PNG\r\n\x1a\n")
        with patch.object(geradores.kit, "ok_json", side_effect=falso_ok_json), \
                patch.object(geradores.kit, "call", side_effect=falso_call):
            url, cred = asyncio.run(geradores.magichour("k", img, "p", 4, lambda: False, modelo="minimax-h3"))
        corpo = next(j for u, j in pedidos if u.endswith("/image-to-video"))
        self.assertEqual((corpo["model"], corpo["resolution"], corpo["end_seconds"]), ("minimax-h3", "480p", 4))
        self.assertEqual((url, cred), ("https://video.mp4", 96))

    def test_free_desliga_raciocinio(self):
        enviados = []

        class Falso:
            async def chat(self, key, corpo):
                enviados.append(corpo)
                return 200, {"choices": [{"message": {"content": "{}"}}], "usage": {"cost": 0}}
        with patch.dict(geradores.PROVIDERS, {"openrouter": Falso()}):
            asyncio.run(geradores.texto("k", {"id": "nvidia/nemotron-3.5-super-vl:free"}, "p", None, 0.2))
            asyncio.run(geradores.texto("k", {"id": "google/gemini-3.1-flash-lite"}, "p", None, 0.2))
        self.assertEqual(enviados[0].get("reasoning"), {"enabled": False})
        self.assertNotIn("reasoning", enviados[1])


if __name__ == "__main__":
    unittest.main()
