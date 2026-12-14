"""Contratos simulados do piloto. Nenhuma chamada externa."""
import asyncio
import base64
import os
import unittest
from unittest.mock import AsyncMock, patch

import creditos
import criador
import geradores
import hospedagem
import ias
from providers import gemini


class Piloto(unittest.TestCase):
    def test_bloqueio_no_servidor(self):
        with patch.dict(os.environ, TSS_SOMENTE_GRATUITO="1"), patch.object(ias, "verificar") as catalogo:
            self.assertEqual(criador.config()["modo"], "gratuito")
            with self.assertRaises(criador.ProviderError):
                asyncio.run(criador.escolher({"modo": "economico"}, {}))
            catalogo.assert_not_called()
        with self.assertRaises(hospedagem.Recusado):
            criador._reservar({}, "teste", {"acima_orcamento": True}, [
                {"usd": .1, "creditos": 1, "chamadas": 1}], {})

    def test_gratuito_exige_preco_zero_e_conta_as_duas_chamadas(self):
        mid = "google/gemma-4-31b-it:free"
        modelo = {"id": mid, "architecture": {"input_modalities": ["image"]}}
        with patch.object(ias, "_get", return_value={"data": [modelo]}):
            for preco in ({}, {"prompt": "0", "completion": "0", "request": "0.1"}):
                modelo["pricing"] = preco
                self.assertFalse(asyncio.run(ias._verificar_openrouter())[mid]["ativo"])
            modelo["pricing"] = {"prompt": "0", "completion": "0"}
            opcao = asyncio.run(ias._verificar_openrouter())[mid]
            self.assertTrue(opcao["ativo"])
            item = criador.plano({}, {"texto": opcao}, "criacao", [])[0]
            self.assertEqual((item["chamadas"], item["creditos"]), (2, 0))

    def test_gemini_estilo_separado_e_wav(self):
        wav = gemini.kit.wav(bytes(100), 24000)
        blob = {"data": base64.b64encode(wav).decode(), "mimeType": "audio/wav"}
        retorno = {"candidates": [{"content": {"parts": [{"inlineData": blob}]}}]}
        with patch.object(gemini.kit, "ok_json", AsyncMock(return_value=retorno)) as chamada:
            audio = asyncio.run(gemini.Gemini().speech("", "", "Aoede", "Olá", "Natural"))
        self.assertEqual(audio.content, wav)
        parte = chamada.call_args.kwargs["json"]["contents"][0]["parts"][0]
        self.assertEqual(parte, {"text": "Olá", "speechMetadata": {"style": "Natural"}})

    def test_envio_incerto_preserva_identificador(self):
        tarefas = []
        with patch.object(geradores.kit, "call", AsyncMock()) as enviar, patch.object(geradores.kit, "body_of", return_value={}):
            enviar.return_value.status_code = 503
            with self.assertRaises(geradores.ProviderError) as erro:
                asyncio.run(geradores.runware("", {}, lambda: False, ao_enviar=tarefas.append))
            self.assertNotIsInstance(erro.exception, geradores.FalhaRemota)
            self.assertEqual(tarefas[0]["id"], enviar.call_args.kwargs["json"][0]["taskUUID"])

    def test_relatorio_nao_soma_bonus_duas_vezes(self):
        comum = {"tipo": "consumo", "video": "v", "t": 1}
        with patch.object(creditos, "_ler", return_value=[
            {**comum, "usd": .05, "informado": True, "promocional": True}, {**comum, "usd": .01}
        ]):
            r = creditos.relatorio()[0]
        self.assertEqual((r["usd"], r["usd_estimado"], r["usd_informado"], r["usd_bonus"]), (.06, .01, .05, .05))
