"""Testes sem rede e sem custo: montagem do pedido de vídeo pelo esquema, estimativas por modo e créditos.
Rode com: python -m unittest discover -s tests"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["TSS_WEB"] = "1"
os.environ.setdefault("COTACAO_USD_BRL", "5.40")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import creditos  # noqa: E402
import hospedagem  # noqa: E402
import ias  # noqa: E402

# esquema como o fal publica o do LongCat (duração em quadros, 15 qps por padrão)
LONGCAT = {"post": "fal-ai/longcat-video/distilled/image-to-video/480p", "obrigatorios": ["image_url"], "campos": {
    "prompt": {"tipos": ["string"]}, "image_url": {"tipos": ["string"]},
    "num_frames": {"tipos": ["integer"], "min": 17, "max": 961, "default": 162},
    "fps": {"tipos": ["integer"], "min": 1, "max": 60, "default": 15}}}


def opcao(mid: str, **extra) -> dict:
    prov, rotulo, _, fin, usd, unidade, _, _ = ias.MODELOS[mid]
    return {"id": mid, "provider_id": prov, "rotulo": rotulo, "finalidade": fin, "usd": usd, "unidade": unidade, **extra}


class Video(unittest.TestCase):
    def test_longcat_em_quadros(self):
        entrada, cobrado = ias.pedido_video(LONGCAT, "hand grabs the bottle", "https://x/p.png", 3.0)
        self.assertEqual(entrada["image_url"], "https://x/p.png")
        # 15 qps; em quadros a cena é pedida exata (a folga de 0,25 s é só para durações fixas): movimento em
        # velocidade real e o mesmo número de segundos que a estimativa de custo conta
        self.assertEqual(entrada["num_frames"], 45)
        self.assertNotIn("duration", entrada)
        self.assertAlmostEqual(cobrado, 3.0)

    def test_custo_cena_longcat(self):
        o = opcao("fal-ai/longcat-video/distilled/image-to-video/480p", esquema=LONGCAT)
        segundos, usd = ias.custo_cena(o, 3.0)
        self.assertAlmostEqual(segundos, 3.0)
        self.assertAlmostEqual(usd, 0.015)

    def test_duracao_fixa_runware(self):
        o = opcao("minimax:h3@lite", duracoes=[float(s) for s in ias.DURACOES_FIXAS["runware"]])
        self.assertEqual(ias.custo_cena(o, 2.0), (4.0, 0.1))  # mínimo de 4 s cobrado


class Estimativa(unittest.TestCase):
    def escolha_economica(self) -> dict:
        return {"modo": "economico", "plano": ias.PLANO["economico"],
                "texto": {"in": 0.25e-6, "out": 1.5e-6, "imagem": 0},
                "quadro": opcao("fal-ai/flux-2/flash/edit"),
                "video": opcao("fal-ai/longcat-video/distilled/image-to-video/480p", esquema=LONGCAT),
                "voz": opcao("google/gemini-3.8-flash-lite-tts")}

    def test_economico_abaixo_da_meta(self):
        """Meta comercial: custo de produção abaixo de R$ 0,33 por vídeo (teto, com o texto no limite máximo)."""
        e = self.escolha_economica()
        for duracao in (15, 30):
            est = ias.estimar(e, duracao)
            self.assertLess(est["brl"], 0.35, est)
        self.assertLess(ias.estimar(e, 15)["brl"], 0.33)


class Creditos(unittest.TestCase):
    def test_reserva_cobranca_e_saldo(self):
        conta = "teste-saldo"
        creditos.adicionar(conta, 30)
        creditos.reservar(conta, "v1", 20)
        self.assertEqual(creditos.saldo(conta)["disponivel"], 10)
        with self.assertRaises(creditos.SaldoInsuficiente):
            creditos.reservar(conta, "v2", 11)                # não deixa gastar acima do saldo
        cobrado = creditos.cobrar(conta, "v1", 0.002, "v1", "cena", "teste")
        self.assertEqual(cobrado, creditos.de_usd(0.002))
        creditos.liberar("v1")
        self.assertEqual(creditos.saldo(conta)["disponivel"], 30 - cobrado)

    def test_nunca_negativo(self):
        conta = "teste-negativo"
        creditos.adicionar(conta, 2)
        creditos.cobrar(conta, "x", 1.0, "x", "cena", "teste")
        self.assertEqual(creditos.saldo(conta)["saldo"], 0)

    def test_falha_nao_cobra(self):
        conta = "teste-falha"
        creditos.adicionar(conta, 5)
        creditos.falha(conta, "vf", "cena", "teste", "erro do provedor")
        self.assertEqual(creditos.saldo(conta)["saldo"], 5)
        r = next(x for x in creditos.relatorio() if x["video"] == "vf")
        self.assertEqual((r["falhas"], r["usd"]), (1, 0.0))

    def test_saldo_insuficiente_e_402(self):
        self.assertTrue(issubclass(creditos.SaldoInsuficiente, hospedagem.Recusado))


if __name__ == "__main__":
    unittest.main()
