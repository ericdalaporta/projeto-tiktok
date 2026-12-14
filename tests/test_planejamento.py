"""Planejamento da produção por cena: prioridade (gancho, demonstração), cena só de câmera na foto com profundidade,
mapa de como cada cena será feita e plano menor quando o saldo da conta do provedor não cobre o plano (sempre escolhido
pela pessoa, nunca aplicado sozinho). Sem chamadas externas."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("TSS_WEB", "1")
os.environ.setdefault("COTACAO_USD_BRL", "5.40")
os.environ.setdefault("VISAO_BAIXAR", "0")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402
import direcao  # noqa: E402
import hospedagem  # noqa: E402,F401
from providers import ProviderError  # noqa: E402

MH = {"provider_id": "magichour", "id": "minimax-h3"}


def _cenas():
    return [{"id": "a", "movimento": "The hand tilts the product"},
            {"id": "b", "movimento": direcao.SO_CAMERA["outro"], "ia": True},
            {"id": "c", "movimento": "The hand moves the product closer", "ia": True},
            {"id": "d", "movimento": "The hand rests the product on the table"}]


def _itens(ids, cada=96):
    return [{"etapa": "cena", "cena": i, "externo": cada, "externo_unidade": "créditos Magic Hour", "usd": 0.0,
             "creditos": 0, "chamadas": 1} for i in ids] + \
        [{"etapa": "montagem", "cena": None, "externo": 0, "externo_unidade": "", "usd": 0.0, "creditos": 0, "chamadas": 0}]


class Prioridade(unittest.TestCase):
    def test_gancho_demonstracao_apoio_e_so_camera_por_ultimo(self):
        ordem = criador.prioridade_das_cenas(_cenas())
        self.assertEqual(ordem, [(0, "gancho"), (2, "demonstracao"), (3, "apoio"), (1, "so_camera")])

    def test_cena_so_de_camera_que_ja_tem_clipe_nao_perde_a_vaga(self):
        cenas = _cenas()
        cenas[1]["clipe"] = {"url": "/files/x.mp4"}
        self.assertIn((1, "demonstracao"), criador.prioridade_das_cenas(cenas)[:3])

    def test_marcar_ia_segue_a_prioridade(self):
        v = {"modo": "economico", "roteiro": {"cenas": [{**c, "quadro": "produto"} for c in _cenas()]}}
        criador.marcar_ia(v)                                     # econômico: 2 cenas de IA
        self.assertEqual([c["tipo"] for c in v["roteiro"]["cenas"]], ["ia", "foto", "ia", "foto"])


class Distribuicao(unittest.TestCase):
    def test_cada_cena_diz_como_e_por_que(self):
        cenas = _cenas()
        cenas[3]["so_foto"] = True
        for c, t in zip(cenas, ("ia", "foto", "ia", "ia")):
            c["tipo"] = t
        d = criador.distribuicao({"roteiro": {"cenas": cenas}}, _itens(["a"]))
        self.assertEqual([x["como"] for x in d], ["ia", "foto", "foto", "foto"])
        self.assertIn("profundidade", d[1]["motivo"])
        self.assertIn("você escolheu", d[3]["motivo"])
        self.assertEqual(d[0]["papel"], criador.PAPEIS["gancho"])


class PlanoMenorPorSaldo(unittest.TestCase):
    def alt(self, saldo, ids=("a", "c")):
        v = {"roteiro": {"cenas": _cenas()}}
        with patch.object(criador.geradores, "saldo_magichour", AsyncMock(return_value=saldo)), \
                patch.object(criador.ias, "chave_de", return_value="k"):
            return asyncio.run(criador.alternativa_por_saldo(v, {}, {"video": MH}, _itens(ids)))

    def test_saldo_suficiente_sem_alternativa(self):
        self.assertIsNone(self.alt(192))

    def test_saldo_para_uma_cena_mantem_o_gancho(self):
        a = self.alt(100)
        self.assertEqual((a["cenas_ia"], a["cenas_foto"], a["foto_nas_cenas"]), ([1], [3], ["c"]))
        self.assertEqual(a["total"]["externo"], 96)
        self.assertEqual((a["saldo"], a["precisa"]), (100, 192))

    def test_saldo_para_nenhuma_cena_so_fotos_sem_custo(self):
        a = self.alt(90)
        self.assertEqual((a["cenas_ia"], a["total"]["externo"]), ([], 0))
        self.assertFalse(a["total"]["precisa_confirmar"])

    def test_saldo_que_nao_da_para_conferir_nao_inventa_plano(self):
        v = {"roteiro": {"cenas": _cenas()}}
        with patch.object(criador.geradores, "saldo_magichour", AsyncMock(side_effect=ProviderError("x", 503))), \
                patch.object(criador.ias, "chave_de", return_value="k"):
            self.assertIsNone(asyncio.run(criador.alternativa_por_saldo(v, {}, {"video": MH}, _itens(["a"]))))

    def test_outro_provedor_nao_consulta_saldo(self):
        saldo = AsyncMock(return_value=0)
        with patch.object(criador.geradores, "saldo_magichour", saldo):
            r = asyncio.run(criador.alternativa_por_saldo({"roteiro": {"cenas": _cenas()}}, {},
                                                          {"video": {"provider_id": "runware"}}, _itens(["a"])))
        self.assertIsNone(r)
        saldo.assert_not_awaited()


class EstadoRealDaCobranca(unittest.TestCase):
    """O que o app diz sobre cobrança acompanha o estado da tarefa remota (enviada ou não)."""

    def _plano(self, tarefa):
        import time
        cena = {"id": "a", "tipo": "ia", "quadro": "produto", "tarefa": tarefa}
        v = {"id": "e" * 32, "roteiro": {"cenas": [cena]}}
        with patch.object(criador, "assinatura_cena", return_value="s"), \
                patch.object(criador, "segundos_ia", return_value=4), \
                patch.object(criador.ias, "custo_cena", return_value=(4, 0.0)):
            return criador.plano(v, {"video": {**MH, "rotulo": "MiniMax", "provedor": "Magic Hour"}}, "video", [])

    def test_pedido_ja_enviado_e_retomado_sem_custo_novo(self):
        import time
        itens = self._plano({"sig": "s", "modelo": "magichour:minimax-h3", "em": int(time.time()), "cobrado": False,
                             "prov": "magichour", "id": "r1"})
        cena = next(i for i in itens if i["etapa"] == "cena")
        self.assertEqual((cena["externo"], cena["chamadas"]), (0, 0))
        self.assertIn("sem novo envio", cena["rotulo"])
        self.assertFalse(criador.total(itens)["precisa_confirmar"])

    def test_sem_tarefa_o_custo_aparece_inteiro(self):
        cena = next(i for i in self._plano({}) if i["etapa"] == "cena")
        self.assertEqual(cena["externo"], 96)

    def test_erro_depois_do_envio_nao_diz_que_nada_foi_cobrado(self):
        import erros
        msg = erros.da_cena("Too many requests", 429, enviada=True)
        self.assertNotIn("Nada foi cobrado", msg)
        self.assertIn("pode já ter acontecido", msg)
        self.assertEqual(erros.da_cena("Too many requests", 429), erros.MENSAGENS["limite"])
        self.assertTrue(all("Nada foi cobrado" not in m for m in erros.MENSAGENS.values()))


if __name__ == "__main__":
    unittest.main()
