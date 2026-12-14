"""Pedido ao modelo de vídeo limitado pelo risco e pela correção, teto confirmado de créditos externos, comparação justa
entre versões de uma cena e narração Gemini em todos os modos. Sem chamadas externas."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("TSS_WEB", "1")
os.environ.setdefault("COTACAO_USD_BRL", "5.40")
os.environ.setdefault("VISAO_BAIXAR", "0")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402
import direcao  # noqa: E402
import hospedagem  # noqa: E402
import ias  # noqa: E402

ALTO = {"nivel": "alto", "motivos": ["conectores", "texto"], "explicacao": ["contatos", "texto"]}
BAIXO = {"nivel": "baixo", "motivos": [], "explicacao": []}


class DirecaoDoClipe(unittest.TestCase):
    def test_produto_dificil_sem_giro_e_sem_orbita(self):
        acao, cam = direcao.direcao_do_clipe({"movimento": "the hand turns the box sideways to reveal the back"},
                                             ALTO, "orbit")
        self.assertEqual(acao, direcao.SEGURA)
        self.assertIn(cam, direcao.CAMERAS_PERMITIDAS["alto"])

    def test_correcao_forma_para_a_camera_mesmo_em_produto_simples(self):
        acao, cam = direcao.direcao_do_clipe({"movimento": "the hand rotates the mug", "camera": "orbit",
                                              "correcao": ["forma"]}, BAIXO, "orbit")
        self.assertEqual((acao, cam), (direcao.SEGURA, "estavel"))

    def test_sem_risco_nem_correcao_nada_muda(self):
        self.assertEqual(direcao.direcao_do_clipe({"movimento": "the hand rotates the mug", "camera": "orbit"},
                                                  BAIXO, "push_in"), ("the hand rotates the mug", "orbit"))

    def test_salto_pede_um_avanco(self):
        self.assertEqual(direcao.direcao_do_clipe({"movimento": "x", "camera": "pan", "correcao": ["salto"]},
                                                  BAIXO, "pan")[1], "push_in")

    def test_cena_nao_e_alterada(self):
        cena = {"movimento": "turns it sideways", "camera": "orbit", "correcao": ["forma"]}
        direcao.direcao_do_clipe(cena, ALTO, "orbit")
        self.assertEqual(cena, {"movimento": "turns it sideways", "camera": "orbit", "correcao": ["forma"]})

    def test_prompt_minimax_sem_orbita_com_correcao(self):
        v = {"roteiro": {"estilo": "pov_casa", "cenas": []}, "produto": {"nome": "caneca", "aparencia": "caneca branca"}}
        cena = {"movimento": "Hand turns the mug sideways, the camera follows with a slight orbit", "camera": "orbit",
                "correcao": ["forma"]}
        with patch.object(criador, "entendimento", return_value={"risco": BAIXO}):
            p = criador.prompt_video(v, cena, 1, {"id": "minimax-h3"})
        self.assertIn("[Static shot]", p)
        self.assertNotIn("orbit", p.lower())


class TetoExterno(unittest.TestCase):
    def _itens(self):
        return [{"etapa": "cena", "usd": 0.0, "creditos": 0, "externo": 96, "externo_unidade": "créditos Magic Hour",
                 "chamadas": 1}]

    def _reservar(self, body):
        v = {"id": "c" * 32, "sessao": ""}
        with patch.object(criador, "_gratuito_ok", return_value=0.0):
            criador._reservar(v, v["id"], {}, self._itens(), body)
        criador._soltar(v["id"])

    def test_sem_teto_externo_recusa(self):
        with self.assertRaises(hospedagem.Recusado):
            self._reservar({"confirmado": True, "max_creditos": 0})

    def test_plano_maior_que_o_confirmado_recusa(self):
        with self.assertRaises(hospedagem.Recusado):
            self._reservar({"confirmado": True, "max_creditos": 0, "max_externo": 95})

    def test_teto_igual_ao_plano_passa(self):
        self._reservar({"confirmado": True, "max_creditos": 0, "max_externo": 96})


class ComparacaoDeVersoes(unittest.TestCase):
    def test_conferencia_local(self):
        qc = {"local": {"medidas": {"quadros": [{"alinhado": True, "ssim_local": 0.8}, {"alinhado": False},
                                                {"alinhado": True, "ssim_local": 0.6}]}}}
        self.assertEqual(direcao.conferencia_local(qc), {"conferem": 2, "total": 3, "semelhanca": 0.7})
        self.assertIsNone(direcao.conferencia_local({"estado": "feita"}))

    def test_ia_e_medicao_no_mesmo_sentido_e_defeito(self):
        qc = {"estado": "feita", "ok": True, "problemas": [{"tipo": "deformacao", "gravidade": "leve"}],
              "local": {"estado": "feita", "sinais": [{"tipo": "nao_confere"}]}}
        self.assertEqual(direcao.veredito(qc)["chave"], "provavel_defeito")
        so_duvida = {"estado": "feita", "ok": True, "problemas": [{"tipo": "maos", "gravidade": "leve"}],
                     "local": {"estado": "feita", "sinais": [{"tipo": "nao_confere"}]}}
        self.assertEqual(direcao.veredito(so_duvida)["chave"], "incerto")

    def test_versao_antiga_sem_medicao_e_medida(self):
        cena = {"anteriores": [{"clipe": {"url": "/files/a.mp4"}, "qc": {"estado": "feita", "problemas": []}},
                               {"clipe": {"url": "/files/b.mp4"}, "qc": {"estado": "feita", "local": {"estado": "feita"}}}]}

        async def quadros(*a):
            return Path("x.png")

        async def ev(*a):
            return {"sinais": [], "medidas": {"quadros": [{"alinhado": True, "ssim_local": 0.9}]}}
        with patch.object(criador.library, "file_path", return_value=Path("a.mp4")), \
                patch.object(criador, "quadros_para_revisao", side_effect=quadros), \
                patch.object(criador, "evidencias_locais", side_effect=ev):
            n = asyncio.run(criador.medir_anteriores(cena, Path("ref.png")))
        self.assertEqual(n, 1)                                  # só a que não tinha medição
        self.assertEqual(cena["anteriores"][0]["qc"]["local"]["medidas"]["quadros"][0]["ssim_local"], 0.9)


def _ver(*ids):
    ver = {"fal": {}, "openrouter": {}, "outros": {}}
    for mid in ids:
        r = ias._base(mid)
        r.update(ativo=True, verificado=True, licenca="personal" if r["prov"] == "magichour" else "commercial")
        ver["fal" if r["prov"] == "fal" else "outros"][mid] = r
    return ver


class NarracaoEmTodosOsModos(unittest.TestCase):
    def escolher(self, modo, env, ver):
        sem_fal = lambda cookies, pid: "" if pid == "fal" else "k"      # noqa: E731
        with patch.dict(os.environ, env), patch.object(ias, "chave_de", side_effect=sem_fal), \
                patch.object(ias, "chave", return_value={"estado": "nao_testada"}):
            return ias.escolher(ver, modo, {})

    def test_sem_fal_a_voz_gemini_continua(self):
        ver = _ver("google/gemini-3.8-flash-lite-tts", "elevenlabs/tts/eleven-v4-turbo", "elevenlabs/tts/eleven-v4",
                   "gemini-tts")
        for modo in ("economico", "equilibrado", "premium"):
            e = self.escolher(modo, {"GEMINI_SEM_FATURAMENTO": "1", "TSS_WEB": "0"}, ver)
            self.assertEqual((e.get("voz") or {}).get("id"), "gemini-tts", modo)

    def test_gemini_sem_cota_confirmada_nao_entra(self):
        ver = _ver("gemini-tts")
        e = self.escolher("economico", {"GEMINI_SEM_FATURAMENTO": "0", "TSS_WEB": "0"}, ver)
        self.assertIsNone(e.get("voz"))

    def test_com_fal_a_preferencia_do_modo_se_mantem(self):
        self.assertEqual(ias.POR_MODO["premium"]["voz"][0], "elevenlabs/tts/eleven-v4")
        for modo in ias.POR_MODO:
            self.assertEqual(ias.POR_MODO[modo]["voz"][-1], "gemini-tts", modo)


if __name__ == "__main__":
    unittest.main()
