"""Biblioteca de vozes: nomes amigáveis sem nada técnico para o cliente, prévia guardada (nunca gerada de novo ao
tocar), regras de visibilidade e aprovação e as vozes de desenvolvimento só com autorização. Sem rede."""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import financeiro  # noqa: E402
import registro  # noqa: E402
import vozes  # noqa: E402


class Vozes(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        base = Path(self.pasta.name)
        (base / "vozes").mkdir()
        self.ps = [patch.object(financeiro, "caminho", lambda: base / "f.db"),
                   patch.object(vozes, "_pasta", lambda: base / "vozes")]
        for p in self.ps:
            p.start()

    def tearDown(self):
        for p in self.ps:
            p.stop()
        self.pasta.cleanup()

    def test_doze_vozes_elevenlabs_com_nome_e_estilo(self):
        eleven = [v for v in vozes.VOZES.values() if v["provedor"] == "elevenlabs"]
        self.assertEqual(len(eleven), 21)
        self.assertEqual(len({v["nome"] for v in eleven}), 21)
        for v in eleven:
            self.assertTrue(v["nome"] and v["descricao"] and v["estilo"] and v["genero"] in ("feminina", "masculina", "neutra"))
        self.assertEqual(vozes.modelo_de("julia"), registro.VOZ_PADRAO)
        self.assertEqual(vozes.modelo_de("julia", "elevenlabs/tts/eleven-v4"), "elevenlabs/tts/eleven-v4")

    def test_sem_previa_nada_aparece_e_nada_e_aprovado(self):
        self.assertEqual(vozes.para_cliente(), [])
        self.assertEqual(vozes.item("julia")["estado"], "pendente de validação")
        with self.assertRaises(ValueError):
            vozes.definir("julia", visivel=True)

    def test_previa_de_teste_aparece_marcada_e_nao_pode_ser_aprovada(self):
        vozes.guardar_previa("julia", b"RIFF....WAVE", "wav", "teste")
        vozes.definir("julia", visivel=True)
        lista = vozes.para_cliente()
        self.assertEqual([(v["id"], v["previa_teste"]) for v in lista], [("julia", True)])
        with self.assertRaises(ValueError):
            vozes.definir("julia", aprovada=True)
        self.assertEqual(vozes.pode_produzir("julia", simulado=True), "")
        self.assertIn("não aprovada", vozes.pode_produzir("julia", simulado=False))

    def test_previa_real_aprovada_e_teste_depois_tira_a_aprovacao(self):
        vozes.guardar_previa("gui", b"ID3....", "mp3", "real", "0.0032", registro.VOZ_PADRAO)
        vozes.definir("gui", visivel=True, aprovada=True)
        self.assertEqual(vozes.pode_produzir("gui", simulado=False), "")
        vozes.guardar_previa("gui", b"RIFF....WAVE", "wav", "teste")
        self.assertFalse(vozes.item("gui")["aprovada"])

    def test_para_cliente_nao_mostra_provedor_modelo_nem_nome_tecnico(self):
        for vid in vozes.VOZES:
            vozes.guardar_previa(vid, b"RIFF....WAVE", "wav", "teste")
            vozes.definir(vid, visivel=True)
        lista = vozes.para_cliente(desenvolvimento_autorizado=False)
        self.assertEqual(len(lista), 21)                              # as de desenvolvimento ficam de fora
        self.assertEqual(len(vozes.para_cliente(desenvolvimento_autorizado=True)), 23)     # 21 + 2 de desenvolvimento
        for v in lista:
            self.assertEqual(set(v), {"id", "nome", "descricao", "genero", "estilo", "categorias", "previa", "previa_teste", "idiomas",
                                          "destaque"})
            texto = str({k: x for k, x in v.items() if not isinstance(x, bool)}).lower()     # "False" contém "fal"
            for proibido in ("eleven", "fal", "gemini", "modelo", "usd", "custo", "provedor"):
                self.assertNotIn(proibido, texto, v)
            tecnico = vozes.VOZES[v["id"]]["voz"]                   # o nome da voz no provedor (quando é outro)
            if tecnico.lower() != v["nome"].lower():
                self.assertIsNone(re.search(rf"\b{tecnico}\b", str(v), re.I), v)

    def test_principais_sao_as_dez_curadas_cinco_de_cada_genero(self):
        for vid in vozes.VOZES:
            vozes.guardar_previa(vid, b"RIFF....WAVE", "wav", "teste")
            vozes.definir(vid, visivel=True)
        lista = vozes.para_cliente()
        principais = [v for v in lista if v["destaque"]]
        self.assertEqual({v["id"] for v in principais}, set(vozes.PRINCIPAIS))
        self.assertEqual(sorted(v["genero"] for v in principais), ["feminina"] * 5 + ["masculina"] * 5)
        # a voz no provedor é a mesma que o catálogo já usava (nada de ID inventado)
        self.assertEqual({vozes.VOZES[v]["voz"] for v in vozes.PRINCIPAIS},
                         {"Jessica", "Sarah", "Laura", "Aria", "Rachel", "Will", "Brian", "Roger", "Liam", "Daniel"})
        self.assertEqual(len(lista) - len(principais), 11)          # o resto fica em "Todas as vozes"

    def test_notas_seguem_a_rubrica_e_ignoram_o_resto(self):
        vozes.definir("julia", notas={"pronuncia": 4, "persuasao": 9, "cabe_em_10s": "-2", "qualquer": 5, "emocao": "x"})
        self.assertEqual(vozes.item("julia")["notas"], {"pronuncia": 4, "persuasao": 5, "cabe_em_10s": 0})

    def test_previa_fica_guardada_com_assinatura_da_frase_e_da_voz(self):
        meta = vozes.guardar_previa("sara", b"RIFF....WAVE", "wav", "teste")
        self.assertIn(vozes.assinatura("sara"), meta["arquivo"])
        self.assertEqual(vozes.previa("sara")["frase"], vozes.FRASE)
        self.assertNotEqual(vozes.assinatura("sara"), vozes.assinatura("sara", "outra frase"))

    def test_voz_de_desenvolvimento_exige_autorizacao(self):
        vozes.guardar_previa("clara", b"RIFF....WAVE", "wav", "teste")
        vozes.definir("clara", visivel=True)
        self.assertIn("desenvolvimento", vozes.pode_produzir("clara", simulado=True, desenvolvimento_autorizado=False))
        self.assertEqual(vozes.pode_produzir("clara", simulado=True, desenvolvimento_autorizado=True), "")
        self.assertEqual(vozes.modelo_de("clara"), "gemini-tts")

    def test_pedido_elevenlabs_vai_em_portugues_com_a_voz_exata(self):
        import ias
        # esquema do Eleven v4 Turbo no fal (text obrigatório, voice e language_code livres), como ias.verificar o lê
        esq = {"campos": {"text": {"tipos": ["string"]}, "voice": {"tipos": ["string"], "default": "Rachel"},
                          "language_code": {"tipos": ["string"]}}, "obrigatorios": ["text"]}
        for vid in ("julia", "sara", "gui", "bruno"):
            pedido = ias.pedido_voz(esq, vozes.FRASE, vozes.VOZES[vid]["voz"])
            self.assertEqual(pedido, {"text": vozes.FRASE, "voice": vozes.VOZES[vid]["voz"], "language_code": "pt"})
        self.assertEqual({vozes.VOZES[v]["genero"] for v in ("julia", "sara")}, {"feminina"})
        self.assertEqual({vozes.VOZES[v]["genero"] for v in ("gui", "bruno")}, {"masculina"})


if __name__ == "__main__":
    unittest.main()
