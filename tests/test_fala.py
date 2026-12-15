"""Texto falado (fala.py): o que vai para a voz é dito em português, sem mudar roteiro nem legenda. Sem rede."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402
import fala  # noqa: E402
import simulacao  # noqa: E402
from providers import ProviderError  # noqa: E402


class PorExtenso(unittest.TestCase):
    def test_numeros(self):
        casos = {1: "um", 21: "vinte e um", 100: "cem", 101: "cento e um", 1001: "mil e um", 1020: "mil e vinte",
                 1100: "mil e cem", 1299: "mil duzentos e noventa e nove", 2500: "dois mil e quinhentos",
                 101000: "cento e um mil", 1000000: "um milhão", 1000100: "um milhão e cem"}
        for n, esperado in casos.items():
            self.assertEqual(fala.por_extenso(n), esperado, n)

    def test_reais(self):
        casos = {"Por R$ 49,90 no carrinho.": "Por quarenta e nove reais e noventa centavos no carrinho.",
                 "De R$ 1.299,90": "De mil duzentos e noventa e nove reais e noventa centavos",
                 "Só R$ 1,00": "Só um real", "R$ 0,99": "noventa e nove centavos", "R$ 9,9": "nove reais e noventa centavos",
                 "R$ 2.000,05": "dois mil reais e cinco centavos", "R$ 1.000.000": "um milhão de reais"}
        for t, esperado in casos.items():
            self.assertEqual(fala.preparar(t), esperado, t)


class Medidas(unittest.TestCase):
    def test_unidades_grudadas(self):
        casos = {"Garrafa de 500ml e 1L.": "Garrafa de 500 mililitros e 1 litro.",
                 "Memória 16GB DDR4 3200MHz": "Memória 16 gigas DDR4 3200 megahertz",
                 "Carregador 20W, 220V": "Carregador 20 watts, 220 volts", "Cabo USB-C de 2m": "Cabo USB C de 2 metros",
                 "Bateria 5000mAh": "Bateria 5000 miliampères-hora", "4,5L": "4,5 litros",
                 "50% mais leve": "50 por cento mais leve", "1.500 avaliações": "1500 avaliações", "Kit nº 3": "Kit número 3"}
        for t, esperado in casos.items():
            self.assertEqual(fala.preparar(t), esperado, t)

    def test_o_que_nao_e_unidade_fica(self):
        for t in ("Celular 5G", "Tamanho M e G", "Modelo A15", "Conjunto com 3 peças", "DDR4"):
            self.assertEqual(fala.preparar(t), t)

    def test_uma_linha_por_cena_continua(self):
        self.assertEqual(fala.preparar("Por R$ 10\nSó 1L\nfim").count("\n"), 2)


class NaNarracao(unittest.TestCase):
    def test_a_voz_recebe_o_texto_falado_e_o_roteiro_nao_muda(self):
        ditos = []

        async def voz(opcao, texto):
            ditos.append(texto)
            raise ProviderError("parou aqui (teste)", 503)       # nada é gerado
        v = {"id": "t" * 32, "voz": "feminina", "duracao": 15,
             "roteiro": {"cenas": [{"narracao": "Por R$ 49,90 no carrinho."}, {"narracao": "São 500ml."}]}}
        opcao = {"id": "voz-simulada", "provider_id": simulacao.PROVEDOR, "usd": 0.0, "unidade": "1k caracteres"}
        with patch.object(simulacao, "voz", voz), patch.object(criador, "_falhou", lambda *a, **k: None):
            with self.assertRaises(ProviderError):
                asyncio.run(criador.narrar(v, {}, {"voz": opcao}))
        self.assertEqual(ditos, ["Por quarenta e nove reais e noventa centavos no carrinho.\nSão 500 mililitros."])
        self.assertEqual(v["roteiro"]["cenas"][0]["narracao"], "Por R$ 49,90 no carrinho.")


if __name__ == "__main__":
    unittest.main()
