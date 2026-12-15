"""Razão financeiro: pagamentos simulados, franquia, reservas concorrentes, duplicidade, orçamento por pedido, teto
mensal de gasto real (falha fechada), pendências e a separação entre simulado e real. Sem rede; banco temporário."""
import os
import sys
import tempfile
import threading
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import financeiro  # noqa: E402
import planos  # noqa: E402

AGORA = 1_800_000_000


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.p = patch.object(financeiro, "caminho", lambda: Path(self.pasta.name) / "f.db")
        self.p.start()
        self.essencial = planos.PADRAO["essencial"] | {"orcamento_video_micro": financeiro.usd_micro("0.25")}
        self.c = financeiro.criar_cliente("Teste", agora=AGORA)["id"]

    def tearDown(self):
        self.p.stop()
        self.pasta.cleanup()

    def pagar(self, chave="pag-1", cid=None, agora=AGORA):
        return financeiro.pagar_simulado(cid or self.c, self.essencial, chave, agora=agora)

    def reservar(self, video="v" * 32, chave="ped-1", orcamento=100_000, simulado=True, agora=AGORA + 10):
        return financeiro.reservar_pedido(self.c, video, chave, orcamento, simulado, agora=agora)


class Dinheiro(unittest.TestCase):
    def test_micro_e_centavos_sem_float(self):
        self.assertEqual(financeiro.usd_micro("0.000001"), 1)
        self.assertEqual(financeiro.usd_micro("0.0000011", para_cima=True), 2)
        self.assertEqual(financeiro.usd_micro(Decimal("0.1") + Decimal("0.2")), 300_000)
        self.assertEqual(financeiro.centavos("59.90"), 5990)
        self.assertEqual(financeiro.micro_em_usd(1_234_567), "1.234567")


class Franquia(Base):
    def test_pagamento_simulado_concede_60_e_repetir_nao_concede_de_novo(self):
        self.pagar()
        self.assertEqual(financeiro.resumo_cliente(self.c, agora=AGORA + 1)["videos_restantes"], 30)
        again = self.pagar()
        self.assertTrue(again["repetido"])
        r = financeiro.resumo_cliente(self.c, agora=AGORA + 1)
        self.assertEqual((r["videos_total"], r["videos_restantes"], r["renovacao_paga"]), (30, 30, False))

    def test_sem_plano_ativo_recusa(self):
        with self.assertRaises(financeiro.Recusa) as e:
            self.reservar()
        self.assertEqual(e.exception.status, 402)

    def test_reserva_entrega_e_falha(self):
        self.pagar()
        p = self.reservar()
        r = financeiro.resumo_cliente(self.c, agora=AGORA + 20)
        self.assertEqual((r["videos_restantes"], r["videos_em_producao"]), (29, 1))
        financeiro.concluir_pedido(p["id"])
        r = financeiro.resumo_cliente(self.c, agora=AGORA + 20)
        self.assertEqual((r["videos_usados"], r["videos_restantes"]), (1, 29))
        p2 = self.reservar(video="w" * 32, chave="ped-2")
        financeiro.falhar_pedido(p2["id"], "teste")
        financeiro.concluir_pedido(p2["id"])               # falhou não vira entregue depois
        self.assertEqual(financeiro.pedido(p2["id"])["estado"], "falhou")
        self.assertEqual(financeiro.resumo_cliente(self.c, agora=AGORA + 20)["videos_restantes"], 29)

    def test_chave_repetida_devolve_o_mesmo_pedido(self):
        self.pagar()
        a = self.reservar()
        b = self.reservar()
        self.assertEqual(a["id"], b["id"])
        self.assertTrue(b["repetido"])
        self.assertEqual(financeiro.resumo_cliente(self.c, agora=AGORA + 20)["videos_restantes"], 29)
        with self.assertRaises(financeiro.Recusa):           # a mesma chave não serve para outro vídeo
            self.reservar(video="x" * 32)

    def test_um_pedido_em_producao_por_video(self):
        self.pagar()
        self.reservar()
        with self.assertRaises(financeiro.Recusa) as e:
            self.reservar(chave="ped-outro")
        self.assertEqual(e.exception.status, 409)

    def test_franquia_esgotada(self):
        financeiro.pagar_simulado(self.c, self.essencial | {"videos_mes": 2}, "pag-2", agora=AGORA)
        for i in range(2):
            financeiro.concluir_pedido(self.reservar(video=f"{i:032x}", chave=f"ped-{i}")["id"])
        with self.assertRaises(financeiro.Recusa) as e:
            self.reservar(video="f" * 32, chave="ped-9")
        self.assertIn("acabaram", e.exception.mensagem)

    def test_reservas_concorrentes_nao_passam_da_franquia(self):
        financeiro.pagar_simulado(self.c, self.essencial | {"videos_mes": 3}, "pag-3", agora=AGORA)
        ok, recusas = [], []

        def tentar(i):
            try:
                ok.append(self.reservar(video=f"{i:032x}", chave=f"conc-{i}"))
            except financeiro.Recusa:
                recusas.append(i)
        fios = [threading.Thread(target=tentar, args=(i,)) for i in range(12)]
        for f in fios:
            f.start()
        for f in fios:
            f.join()
        self.assertEqual(len(ok), 3)
        self.assertEqual(len(recusas), 9)
        self.assertEqual(financeiro.resumo_cliente(self.c, agora=AGORA + 20)["videos_restantes"], 0)

    def test_renovacao_comeca_quando_o_periodo_atual_termina(self):
        self.pagar()
        self.pagar(chave="pag-renova", agora=AGORA + 100)
        r = financeiro.resumo_cliente(self.c, agora=AGORA + 200)
        self.assertTrue(r["renovacao_paga"])
        self.assertEqual(r["periodo_fim"], AGORA + financeiro.PERIODO_S)


class Orcamento(Base):
    def test_orcamento_do_pedido_acima_do_teto_do_plano_recusa(self):
        self.pagar()
        with self.assertRaises(financeiro.Recusa) as e:
            self.reservar(orcamento=financeiro.usd_micro("0.26"))
        self.assertEqual(e.exception.status, 503)
        self.assertNotIn("US$", e.exception.mensagem)            # o motivo técnico fica no laboratório

    def test_autorizar_gasto_respeita_o_reservado_e_as_pendencias(self):
        self.pagar()
        p = self.reservar(orcamento=100_000)
        aut = financeiro.autorizar_gasto(p["id"], 60_000)
        financeiro.abrir_pendencia(p["id"], "fal", "m", "req-1", 60_000, autorizacao=aut)   # troca reserva → pendência
        self.assertEqual([x["id_provedor"] for x in financeiro.painel()["pendencias"]], ["req-1"])
        with self.assertRaises(financeiro.Recusa):            # 60k pendente + 60k novo > 100k
            financeiro.autorizar_gasto(p["id"], 60_000)
        financeiro.registrar_gasto(p["id"], self.c, "cena", "fal", "m", 55_000, "informado", False, id_provedor="req-1")
        self.assertEqual(financeiro.painel()["pendencias"], [])  # o gasto fecha a pendência do mesmo pedido no provedor
        aut = financeiro.autorizar_gasto(p["id"], 45_000)
        with self.assertRaises(financeiro.Recusa):
            financeiro.autorizar_gasto(p["id"], 45_001)
        financeiro.liberar_autorizacao(aut)
        financeiro.autorizar_gasto(p["id"], 45_000)

    def test_autorizacoes_simultaneas_nao_passam_pela_mesma_folga(self):
        """Cenas em paralelo do mesmo pedido: antes, cada uma só CONFERIA a folga e todas passavam juntas."""
        self.pagar()
        p = self.reservar(orcamento=100_000)
        ok, recusas, porta = [], [], threading.Barrier(8)

        def cena():
            porta.wait()
            try:
                ok.append(financeiro.autorizar_gasto(p["id"], 30_000))
            except financeiro.Recusa:
                recusas.append(1)
        th = [threading.Thread(target=cena) for _ in range(8)]
        for t in th:
            t.start()
        for t in th:
            t.join()
        self.assertEqual((len(ok), len(recusas)), (3, 5))   # 3 × 30k cabem em 100k; a 4ª não
        self.assertEqual(len(set(ok)), 3)

    def test_gasto_registrado_fecha_a_reserva_e_conta_no_lugar_dela(self):
        self.pagar()
        p = self.reservar(orcamento=100_000)
        aut = financeiro.autorizar_gasto(p["id"], 90_000)
        financeiro.registrar_gasto(p["id"], self.c, "narracao", "elevenlabs", "v", 20_000, "tabela", False,
                                   autorizacao=aut)
        self.assertEqual(financeiro.painel()["pendencias"], [])
        financeiro.autorizar_gasto(p["id"], 80_000)          # 20k gasto + 80k = 100k: cabe exatamente

    def test_chamada_interrompida_mantem_a_reserva(self):
        """Sem registro nem liberação (processo caiu no meio): a reserva continua contando. Falha fechada."""
        self.pagar()
        p = self.reservar(orcamento=100_000)
        financeiro.autorizar_gasto(p["id"], 70_000)
        with self.assertRaises(financeiro.Recusa):
            financeiro.autorizar_gasto(p["id"], 40_000)
        pend = financeiro.painel()["pendencias"]
        self.assertEqual((pend[0]["provedor"], pend[0]["estimado_micro"]), (financeiro.AUTORIZACAO, 70_000))

    def test_liberar_reserva_vazia_ou_repetida_nao_falha(self):
        self.pagar()
        p = self.reservar(orcamento=100_000)
        aut = financeiro.autorizar_gasto(p["id"], 10_000)
        financeiro.liberar_autorizacao("")
        financeiro.liberar_autorizacao(aut)
        financeiro.liberar_autorizacao(aut)
        self.assertEqual(financeiro.painel()["pendencias"], [])

    def test_gasto_depois_de_terminado_nao_e_autorizado(self):
        self.pagar()
        p = self.reservar()
        financeiro.falhar_pedido(p["id"], "x")
        with self.assertRaises(financeiro.Recusa):
            financeiro.autorizar_gasto(p["id"], 1)

    def test_gasto_acima_do_orcamento_fica_registrado_e_marcado(self):
        self.pagar()
        p = self.reservar(orcamento=10_000)
        financeiro.registrar_gasto(p["id"], self.c, "cena", "fal", "m", 12_000, "informado", False)
        g = financeiro.painel()["pedidos"][0]["gastos"][0]
        self.assertEqual((g["usd_micro"], g["acima_do_orcamento"]), (12_000, 1))

    def test_pendencia_sem_resultado_continua_visivel_ate_encerrar(self):
        financeiro.abrir_pendencia(None, "fal", "m", "req-9", 5_000)
        financeiro.abrir_pendencia(None, "fal", "m", "req-9", 5_000)    # repetida não duplica
        self.assertEqual(len(financeiro.painel()["pendencias"]), 1)
        financeiro.encerrar_pendencia("fal", "req-9")
        self.assertEqual(financeiro.painel()["pendencias"], [])


class TetoReal(Base):
    def test_teto_zero_recusa_producao_real_e_aceita_simulada(self):
        self.pagar()
        self.assertEqual(financeiro.teto_mensal_micro(), 0)
        with self.assertRaises(financeiro.Recusa) as e:
            self.reservar(simulado=False)
        self.assertIn("teto", e.exception.motivo)
        self.reservar(simulado=True)

    def test_teto_conta_o_gasto_do_mes_e_o_que_esta_reservado(self):
        self.pagar()
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("0.30")))
        a = self.reservar(simulado=False, orcamento=financeiro.usd_micro("0.20"))
        with self.assertRaises(financeiro.Recusa):           # 0,20 reservado + 0,20 > 0,30
            self.reservar(video="b" * 32, chave="ped-b", simulado=False, orcamento=financeiro.usd_micro("0.20"))
        financeiro.registrar_gasto(a["id"], self.c, "cena", "fal", "m", financeiro.usd_micro("0.05"), "informado", False)
        financeiro.concluir_pedido(a["id"])                 # sobra liberada: só 0,05 foi gasto de verdade
        self.reservar(video="b" * 32, chave="ped-b", simulado=False, orcamento=financeiro.usd_micro("0.20"))

    def test_painel_separa_receita_simulada_gasto_simulado_e_real(self):
        self.pagar()
        p = self.reservar()
        financeiro.registrar_gasto(p["id"], self.c, "cena", "simulacao", "m", 7_000, "simulado", True)
        financeiro.registrar_gasto(None, None, "previa_voz", "fal", "v", 1_000, "tabela", False)
        financeiro.registrar_saldo("fal", "4.98", "USD", "teste")
        d = financeiro.painel()
        self.assertEqual((d["receita_simulada_centavos"], d["gasto_simulado_micro"], d["gasto_real_micro"]), (7999, 7_000, 1_000))
        self.assertEqual(financeiro.ultimo_saldo("fal")["valor"], "4.98")
        cliente = next(c for c in d["clientes"] if c["id"] == self.c)
        self.assertEqual((cliente["gasto_simulado_micro"], cliente["gasto_real_micro"]), (7_000, 0))

    def test_origem_invalida_e_recusada(self):
        with self.assertRaises(ValueError):
            financeiro.registrar_gasto(None, None, "x", "fal", "m", 1, "achismo", False)


class Demonstracao(Base):
    """Missão 8: a demonstração mostra a franquia da oferta atual, sem migração destrutiva."""

    def _antigo(self, chave, cid=None, videos=60, simulado=True):
        financeiro.pagar_simulado(cid or self.c, self.essencial | {"videos_mes": videos}, chave, agora=AGORA)
        with financeiro.transacao() as con:
            if not simulado:
                con.execute("UPDATE pagamentos SET simulado = 0 WHERE chave = ?", (chave,))

    def test_periodo_simulado_antigo_passa_para_a_franquia_do_plano(self):
        self._antigo("pag-60")
        self.assertEqual(financeiro.resumo_cliente(self.c, agora=AGORA + 5)["videos_total"], 60)
        self.assertEqual(planos.alinhar_franquias_simuladas(agora=AGORA + 5), 1)
        r = financeiro.resumo_cliente(self.c, agora=AGORA + 5)
        self.assertEqual((r["videos_total"], r["videos_restantes"]), (planos.todos()["essencial"]["videos_mes"], 30))
        self.assertEqual(planos.alinhar_franquias_simuladas(agora=AGORA + 5), 0)            # idempotente
        self.assertEqual(len(financeiro._ler("SELECT * FROM pagamentos")), 1)               # nada apagado

    def test_nunca_abaixo_do_que_ja_foi_usado(self):
        self._antigo("pag-60")
        with financeiro.transacao() as con:
            pe = con.execute("SELECT id FROM periodos").fetchone()["id"]
            for i in range(33):
                con.execute("INSERT INTO pedidos (id, cliente, periodo, video, chave, estado, orcamento_micro, simulado, "
                            "criado, atualizado) VALUES (?, ?, ?, ?, ?, 'entregue', 0, 1, ?, ?)",
                            (f"p{i}", self.c, pe, "v" * 32, f"k{i}", AGORA, AGORA))
        planos.alinhar_franquias_simuladas(agora=AGORA + 5)
        r = financeiro.resumo_cliente(self.c, agora=AGORA + 5)
        self.assertEqual((r["videos_total"], r["videos_restantes"]), (33, 0))

    def test_cliente_real_pagamento_real_e_periodo_vencido_nao_mudam(self):
        real = financeiro.criar_cliente("Real", simulado=False, agora=AGORA)["id"]
        self._antigo("pag-real-cli", cid=real)
        self._antigo("pag-real", simulado=False)
        outro = financeiro.criar_cliente("Vencido", agora=AGORA)["id"]
        self._antigo("pag-velho", cid=outro)
        self.assertEqual(planos.alinhar_franquias_simuladas(agora=AGORA + financeiro.PERIODO_S + 5), 0)  # todos vencidos
        self.assertEqual(planos.alinhar_franquias_simuladas(agora=AGORA + 5), 1)            # só o do cliente vencido
        self.assertEqual(financeiro.resumo_cliente(real, agora=AGORA + 5)["videos_total"], 60)
        self.assertEqual(financeiro.resumo_cliente(self.c, agora=AGORA + 5)["videos_total"], 60)


if __name__ == "__main__":
    unittest.main()
