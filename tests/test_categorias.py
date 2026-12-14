"""Regras gerais que a validação em seis categorias (eletrônicos, cosméticos, roupas, calçados, utensílios e acessórios)
mostrou faltar: risco apoiado no que se vê, ações compatíveis com a foto, alegações sem apoio e queda para outro modelo
gratuito. Sem chamadas externas."""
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
import ias  # noqa: E402
from providers import ProviderError  # noqa: E402


def _graves(produto: dict, narracao: str, info: str = "") -> list[str]:
    v = {"produto": produto, "info": info}
    return [i["descricao"] for i in direcao.conferir_roteiro(v, {"cenas": [{"narracao": narracao, "texto_tela": ""}]})
            if i["gravidade"] == "grave"]


class Classificacao(unittest.TestCase):
    def test_plural_conta(self):
        self.assertEqual(direcao.classificar({"categoria": "fones de ouvido com fio", "nome": "fones brancos"}),
                         "eletronicos")

    def test_conta_gotas_e_cosmetico(self):
        self.assertEqual(direcao.classificar({"categoria": "frasco conta-gotas", "nome": "frasco âmbar"}), "cosmeticos")


class RiscoApoiadoNaFoto(unittest.TestCase):
    def test_risco_da_ia_sem_parte_visivel_nao_conta(self):
        r = direcao.risco_visual({"categoria": "caneca", "nome": "caneca preta", "aparencia": "caneca preta lisa",
                                  "riscos_ia": ["conectores", "transparente"], "riscos_onde": {}})
        self.assertNotIn("conectores", r["motivos"])
        self.assertEqual(r["nivel"], "baixo")

    def test_risco_da_ia_com_parte_visivel_conta(self):
        r = direcao.risco_visual({"categoria": "memória RAM", "nome": "módulo", "aparencia": "placa verde",
                                  "riscos_ia": ["conectores"], "riscos_onde": {"conectores": "pinos dourados na borda"}})
        self.assertIn("conectores", r["motivos"])

    def test_analise_antiga_usa_a_categoria_como_filtro(self):
        r = direcao.risco_visual({"categoria": "caneca", "nome": "caneca", "aparencia": "caneca preta",
                                  "riscos_ia": ["conectores"], "riscos_onde": None})
        self.assertNotIn("conectores", r["motivos"])


class AcaoCompativelComAFoto(unittest.TestCase):
    def test_produto_apoiado_nao_ganha_maos(self):
        cenas = [{"tipo": "ia", "movimento": "A hand picks up the mug and tilts it toward the light", "camera": "push_in"}]
        mud = direcao.ajustar_cenas(cenas, {"nivel": "baixo", "explicacao": []}, apresentacao="sobre_superficie")
        self.assertEqual(cenas[0]["movimento"], direcao.SO_CAMERA["outro"])
        self.assertTrue(mud)

    def test_apontar_para_icone_inventado_tambem_sai(self):
        self.assertIsNotNone(direcao.acao_para_apresentacao(
            "The camera stays steady as the creator subtly points to the shopping cart icon", "vestido"))

    def test_produto_na_mao_mantem_a_acao(self):
        self.assertIsNone(direcao.acao_para_apresentacao("The hand tilts the bottle slightly", "na_mao"))

    def test_rotulo_em_ingles_sai_do_texto(self):
        self.assertEqual(criador._sem_rotulo("IN ENGLISH: The camera slowly moves closer."),
                         "The camera slowly moves closer.")


class AlegacoesSemApoio(unittest.TestCase):
    FONE = {"nome": "fones de ouvido brancos", "categoria": "fone de ouvido", "aparencia": "fones brancos com fio"}

    def test_compatibilidade_e_medida_inventadas(self):
        g = _graves(self.FONE, "O cabo tem um bom comprimento para usar no computador ou no seu celular.")
        self.assertTrue(any("compatibilidade" in x for x in g))
        self.assertTrue(any("medida" in x for x in g))

    def test_uso_com_bebida_quente_sem_apoio(self):
        g = _graves({"nome": "caneca preta", "categoria": "caneca"}, "Perfeita para qualquer bebida quente do dia.")
        self.assertTrue(g)

    def test_material_inventado(self):
        self.assertTrue(_graves({"nome": "caneca preta", "categoria": "caneca"}, "Garanta sua caneca de cerâmica."))

    def test_material_que_esta_nos_dados_passa(self):
        self.assertFalse(_graves({"nome": "caneca", "categoria": "caneca", "aparencia": "caneca de cerâmica preta"},
                                 "Garanta sua caneca de cerâmica."))

    def test_uma_ideia_nos_dados_nao_apoia_outra_do_mesmo_grupo(self):
        frasco = {"nome": "frasco âmbar", "categoria": "frasco conta-gotas",
                  "caracteristicas": ["vidro âmbar para proteção contra luz"]}
        self.assertFalse(_graves(frasco, "Protege contra a luz."))
        self.assertTrue(_graves(frasco, "A tampa permite uma aplicação bem precisa."))

    def test_ventilacao_inventada(self):
        self.assertTrue(_graves({"nome": "tênis branco", "categoria": "tênis", "aparencia": "tecido tramado"},
                                "Sente só como a ventilação parece ser ótima."))


class QuedaParaOutroModeloGratuito(unittest.TestCase):
    def test_429_no_openrouter_cai_para_o_gemini_e_registra_quem_respondeu(self):
        ver = {"openrouter": {}, "fal": {}, "outros": {}}
        livre = {"id": "x:free", "provider_id": "openrouter", "ativo": True}
        google = {"id": "gemini-texto", "provider_id": "gemini", "ativo": True}
        v = {"id": "t1", "dono": "local", "gastos": []}
        with patch.object(ias, "verificar", AsyncMock(return_value=ver)), \
                patch.object(ias, "_opcao", side_effect=lambda _v, mid: google if mid == "gemini-texto" else None), \
                patch.object(ias, "texto_gratis", return_value=True), \
                patch.object(ias, "chave_de", return_value="k"), \
                patch.object(criador, "_falhou"), patch.object(criador, "_gastar") as gastou, \
                patch.object(criador.geradores, "texto", AsyncMock(side_effect=ProviderError("cota", 429))), \
                patch.object(criador.geradores, "texto_gemini", AsyncMock(return_value='{"ok": 1}')) as gem:
            dados = asyncio.run(criador.perguntar(v, {}, livre, "p", "roteiro"))
        self.assertEqual(dados["_modelo"], "gemini-texto")
        gem.assert_awaited_once()
        self.assertEqual(gastou.call_args.args[1], 0.0)

    def test_modelo_pago_nunca_cai_para_outro(self):
        pago = {"id": "pago/x", "provider_id": "openrouter", "ativo": True}
        with patch.object(ias, "chave_de", return_value="k"), patch.object(criador, "_falhou"), \
                patch.object(criador.geradores, "texto", AsyncMock(side_effect=ProviderError("cota", 429))), \
                patch.object(criador.geradores, "texto_gemini", AsyncMock()) as gem:
            with self.assertRaises(ProviderError):
                asyncio.run(criador.perguntar({"id": "t2"}, {}, pago, "p", "roteiro"))
        gem.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
