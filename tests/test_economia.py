"""Economia da Missão 7: arquitetura de cenas, custo por modo e o simulador de planos com todos os custos.
Tudo determinístico sobre a tabela de preços; nada aqui é medido nem chama provedor."""
import unittest
from decimal import Decimal as D

import economia as e


class Arquitetura(unittest.TestCase):
    def test_mischief_em_tres_cenas_cobra_15_s_por_10_s(self):
        tres = e.arquitetura(e.MISCHIEF, 10, 3)
        duas = e.arquitetura(e.MISCHIEF, 10, 2)
        self.assertEqual((tres["cobrado_s"], duas["cobrado_s"]), (15.0, 10.0))
        self.assertGreater(tres["video_usd"], duas["video_usd"])
        self.assertFalse(e.arquitetura(e.MISCHIEF, 10, 1)["viavel"])      # 5 s por pedido: 10 s viraria foto

    def test_ltx_cobra_minimo_de_6_s_por_clipe(self):
        self.assertEqual(e.arquitetura(e.LTX_1080, 10, 1)["cobrado_s"], 10.0)
        self.assertEqual(e.arquitetura(e.LTX_1080, 10, 3)["cobrado_s"], 18.0)
        self.assertEqual(e.melhor_arquitetura(e.LTX_1080, 10)["cenas"], 1)

    def test_longcat_quase_nao_muda_com_as_cenas(self):
        um, tres = e.arquitetura(e.LONGCAT, 10, 1), e.arquitetura(e.LONGCAT, 10, 3)
        self.assertLess(tres["video_usd"] - um["video_usd"], D("0.005"))

    def test_comparacao_traz_inviaveis_com_motivo(self):
        linhas = e.comparar_arquiteturas(20, [e.PRUNA_1080])
        um = next(x for x in linhas if x["cenas"] == 1)
        self.assertFalse(um["viavel"])
        self.assertIn("10 s", um["motivo"])


class CustoPorModo(unittest.TestCase):
    def test_mudo_sem_voz_e_pov_com_quadro_mais_caro(self):
        narrado = e.custo_video(10, e.LONGCAT, "narrado")
        mudo = e.custo_video(10, e.LONGCAT, "mudo")
        pov = e.custo_video(10, e.LONGCAT, "pov_quadro")
        self.assertEqual(mudo["voz_usd"], 0)
        self.assertGreater(narrado["total_usd"], mudo["total_usd"])
        self.assertGreater(pov["total_usd"], narrado["total_usd"])
        self.assertGreater(pov["quadro_usd"], 0)

    def test_moda_uma_tomada_sem_voz(self):
        m = e.custo_video(10, e.LONGCAT, "moda")
        self.assertTrue(m["viavel"])
        self.assertEqual((m["cenas"], m["voz_usd"]), (1, 0))
        self.assertFalse(e.custo_video(10, e.MISCHIEF, "moda")["viavel"])   # Mischief não faz 10 s de uma vez

    def test_mix_precisa_somar_um_e_reparte_quando_um_modo_nao_cabe(self):
        with self.assertRaises(ValueError):
            e.custo_medio(10, e.LONGCAT, {"narrado": "0.5"})
        r = e.custo_medio(10, e.MISCHIEF, {"narrado": "0.5", "moda": "0.5"})
        self.assertTrue(r["avisos"])                                          # Moda fora, e isso é dito
        self.assertEqual(set(r["partes"]), {"narrado"})


class Simulador(unittest.TestCase):
    def test_todos_os_custos_entram(self):
        r = e.simular_plano("59.90", 30, 10, e.LONGCAT)
        pc = r["por_cliente"]
        self.assertEqual(pc["taxa_pagamento_brl"], "1.59")                   # Pix do Asaas
        self.assertEqual(pc["impostos_brl"], "3.59")                          # 6% ilustrativo
        self.assertGreater(D(pc["reembolsos_brl"]), 0)
        liquida = D("59.90") - D("1.59") - D("3.59") - D(pc["reembolsos_brl"])
        self.assertEqual(D(pc["receita_liquida_brl"]), liquida)
        self.assertEqual([f["clientes"] for f in r["faixas"]], [10, 100, 1000, 10000])

    def test_afiliado_reduz_a_receita(self):
        sem = e.simular_plano("79.99", 30, 10, e.LONGCAT)
        com = e.simular_plano("79.99", 30, 10, e.LONGCAT, afiliado_pct="0.30", parte_afiliados="0.5")
        self.assertEqual(D(com["por_cliente"]["comissao_afiliado_brl"]), (D("79.99") * D("0.30") * D("0.5")).quantize(D("0.01")))
        self.assertLess(D(com["por_cliente"]["receita_liquida_brl"]), D(sem["por_cliente"]["receita_liquida_brl"]))

    def test_cartao_cobra_percentual(self):
        r = e.simular_plano("100", 30, 10, e.LONGCAT, pagamento="cartao")
        self.assertEqual(r["por_cliente"]["taxa_pagamento_brl"], "3.48")      # 2,99% + R$ 0,49

    def test_uso_cheio_custa_mais_que_uso_parcial(self):
        cheio = e.simular_plano("79.99", 60, 15, e.LONGCAT, uso=1)
        parcial = e.simular_plano("79.99", 60, 15, e.LONGCAT, uso="0.6")
        self.assertLess(D(cheio["faixas"][1]["contribuicao_brl"]), D(parcial["faixas"][1]["contribuicao_brl"]))

    def test_premium_1080p_nativo_nao_cabe_com_60_videos(self):
        r = e.simular_plano("199.90", 60, 20, e.LTX_1080, modelo_moda=e.LTX_1080)
        self.assertLess(D(r["faixas"][1]["contribuicao_brl"]), 0)
        self.assertLess(D(r["custo_max_sustentavel_por_video_brl"]), D(r["custo_video_total_brl"]))

    def test_propostas_inclui_plano_novo_em_todas_as_franquias(self):
        rotulos = {x["rotulo"] for x in e.propostas()}
        for v in (20, 30, 40, 50, 60):
            self.assertIn(f"R$ 79,99 · {v} vídeos · 10 s", rotulos)

    def test_moda_tres_formatos_com_e_sem_prova_virtual(self):
        linhas = e.moda_economia()
        b10 = next(x for x in linhas if x["duracao_s"] == 10 and x["pipeline"].startswith("B"))
        c10 = next(x for x in linhas if x["duracao_s"] == 10 and x["pipeline"].startswith("C"))
        self.assertGreater(D(c10["total_usd"]), D(b10["total_usd"]))
        self.assertTrue(any(x["resolucao"] == "1080p" for x in linhas))


if __name__ == "__main__":
    unittest.main()
