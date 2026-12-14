"""Camada de visão local (visao.py) e sua integração: sinais, concordância com a revisão por IA, versões anteriores
das cenas, legendas com tempos reconhecidos, paralaxe opcional e saldo da Magic Hour. Nenhuma chamada externa, nenhum
download de modelo (VISAO_BAIXAR=0), nenhuma geração real: tudo que cobra ou gera é simulado."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ["VISAO_BAIXAR"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402
import ias  # noqa: E402
import visao  # noqa: E402

TEM_CV = visao.np is not None and visao.cv2 is not None


def _produto(np, cv2, w=480, h=854):
    """Um produto desenhado com textura (o alinhamento precisa de pontos), num fundo com textura."""
    rng = np.random.default_rng(7)
    img = np.clip(rng.normal(120, 25, (h, w, 3)), 0, 255).astype(np.uint8)
    img = cv2.GaussianBlur(img, (0, 0), 2)
    cv2.rectangle(img, (120, 200), (360, 650), (40, 40, 190), -1)
    for k in range(9):
        cv2.line(img, (130 + 25 * k, 640), (200 + 25 * k, 210), (240, 240, 240), 4)
    cv2.putText(img, "NOVA", (150, 300), cv2.FONT_HERSHEY_DUPLEX, 1.6, (255, 255, 255), 3)
    for k in range(30):
        cv2.line(img, (230 + 4 * k, 560), (230 + 4 * k, 610), (0, 0, 0) if k % 3 else (255, 255, 255), 2)
    return img


@unittest.skipUnless(TEM_CV, "numpy/OpenCV não instalados")
class MedidasLocais(unittest.TestCase):
    def setUp(self):
        self.np, self.cv2 = visao.np, visao.cv2
        self.img = _produto(self.np, self.cv2)
        self.mascara = patch.object(visao, "mascara", return_value=None)   # sem modelo: a foto inteira
        self.mascara.start()
        self.ref = visao.Referencia(self.img)

    def tearDown(self):
        self.mascara.stop()

    def _perspectiva(self, img, giro=0.06):
        h, w = img.shape[:2]
        src = self.np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        dst = self.np.float32([[w * giro, h * 0.02], [w * (1 - giro / 2), 0], [w, h], [w * giro / 2, h * (1 - 0.02)]])
        return self.cv2.warpPerspective(img, self.cv2.getPerspectiveTransform(src, dst), (w, h),
                                        borderMode=self.cv2.BORDER_REFLECT)

    def test_mudanca_de_angulo_nao_e_defeito(self):
        q = visao.comparar_quadro(self.ref, self._perspectiva(self.img))
        self.assertTrue(q["alinhamento"]["confiavel"])
        self.assertGreater(q["ssim_local"], visao.LIMIARES["ssim_local"])
        self.assertEqual([s["tipo"] for s in visao.sinais({"quadros": [q]})], [])

    def test_peca_alterada_aparece_depois_de_alinhar(self):
        defeito = self.img.copy()
        self.cv2.circle(defeito, (240, 420), 60, (190, 200, 210), -1)        # "dedo"/peça que não existe na foto
        q = visao.comparar_quadro(self.ref, self._perspectiva(defeito))
        self.assertIn("forma", [s["tipo"] for s in visao.sinais({"quadros": [q]})])

    def test_luz_mais_escura_nao_vira_borrao_nem_cor(self):
        escura = self.cv2.convertScaleAbs(self.img, alpha=0.7, beta=0)
        q = visao.comparar_quadro(self.ref, escura)
        self.assertGreater(q["nitidez_rel"], visao.LIMIARES["nitidez_rel"])
        self.assertEqual([s["tipo"] for s in visao.sinais({"quadros": [q]})], [])

    def test_borrao_e_cor(self):
        q = visao.comparar_quadro(self.ref, self.cv2.GaussianBlur(self.img, (0, 0), 2.2))
        self.assertIn("nitidez", [s["tipo"] for s in visao.sinais({"quadros": [q]})])
        q = visao.comparar_quadro(self.ref, self.cv2.GaussianBlur(self.img, (0, 0), 6))   # nem alinha: não confere
        self.assertTrue(visao.sinais({"quadros": [q]}))
        lab = self.cv2.cvtColor(self.img.astype(self.np.float32) / 255, self.cv2.COLOR_BGR2Lab)
        lab[..., 1] += 25
        lab[..., 2] += 20
        colorido = self.np.clip(self.cv2.cvtColor(lab, self.cv2.COLOR_Lab2BGR) * 255, 0, 255).astype(self.np.uint8)
        q = visao.comparar_quadro(self.ref, colorido)
        self.assertIn("cor", [s["tipo"] for s in visao.sinais({"quadros": [q]})])

    def test_salto_brusco_e_panoramica_suave(self):
        def deslocado(dx):
            m = self.np.float32([[1, 0, dx], [0, 1, 0]])
            return self.cv2.warpAffine(self.img, m, (480, 854), borderMode=self.cv2.BORDER_REFLECT)
        suave = [self.cv2.resize(deslocado(2 * k), (192, 342)) for k in range(24)]
        self.assertEqual(visao.movimento(suave, 24)["saltos"], [])
        brusco = [self.cv2.resize(deslocado(0 if k < 12 else 45), (192, 342)) for k in range(24)]
        self.assertTrue(visao.movimento(brusco, 24)["saltos"])


class Sinais(unittest.TestCase):
    def test_concordancia_com_a_revisao_por_ia(self):
        forma = [{"tipo": "forma", "descricao": "x"}]
        ok = {"estado": "feita", "ok": True}
        ruim = {"estado": "feita", "ok": False}
        self.assertEqual(visao.combinar(ok, [])["acordo"], "concordam")
        self.assertEqual(visao.combinar(ok, forma)["acordo"], "divergem")      # IA aprovou, a medição achou algo
        self.assertEqual(visao.combinar(ruim, [])["acordo"], "divergem")       # IA reprovou, a medição não confirma
        self.assertEqual(visao.combinar(ruim, forma)["acordo"], "concordam")
        self.assertEqual(visao.combinar(ok, [{"tipo": "nao_confere", "descricao": "y"}])["acordo"], "incerto")
        self.assertEqual(visao.combinar({"estado": "indisponivel"}, forma)["acordo"], "so_local")
        self.assertEqual(visao.combinar(ok, None)["estado"], "sem_local")

    def test_sem_nota_unica_e_alinhamento_fraco_nao_acusa_forma(self):
        q = {"alinhamento": {"ok": True, "confiavel": False}, "ssim_local": 0.1, "pior_regiao": "alto"}
        tipos = [s["tipo"] for s in visao.sinais({"quadros": [q]})]
        self.assertNotIn("forma", tipos)
        perdeu = [{"alinhamento": {"ok": True, "confiavel": True}, "ssim_local": 0.9},
                  {"alinhamento": {"ok": False}}]
        self.assertEqual([s["tipo"] for s in visao.sinais({"quadros": perdeu})], ["nao_confere"])
        nenhum = [{"alinhamento": {"ok": False}}] * 3
        self.assertEqual([s["tipo"] for s in visao.sinais({"quadros": nenhum})], ["nao_verificavel"])

    def test_borrao_explica_a_forma(self):
        q = {"alinhamento": {"ok": True, "confiavel": True}, "ssim_local": 0.2, "pior_regiao": "", "nitidez_rel": 0.1}
        self.assertEqual([s["tipo"] for s in visao.sinais({"quadros": [q]})], ["nitidez"])


class Leitura(unittest.TestCase):
    def test_so_confianca_alta_e_nunca_inventa(self):
        if not TEM_CV:
            self.skipTest("numpy/OpenCV não instalados")
        img = _produto(visao.np, visao.cv2)
        respostas = [[("Asgard", 91.0), ("A66A", 41.0)], [], [("ASGRAV", 52.0)], []] * 2
        with patch.object(visao, "tesseract", return_value="tesseract"), \
                patch.object(visao, "mascara", return_value=None), \
                patch.object(visao, "_ocr_tsv", side_effect=respostas):
            r = visao.ler_textos(img)
        self.assertEqual(r["estado"], "lido")
        self.assertEqual([t["texto"] for t in r["textos"]], ["Asgard"])
        self.assertIn("A66A", r["duvidosos"])
        self.assertTrue(visao.confere_marca("asgard", r)["confere"])
        errado = {"estado": "lido", "textos": [{"texto": "EXD", "confianca": 83}]}   # leitura firme e errada (real)
        self.assertIsNone(visao.confere_marca("Asgard", errado)["confere"])          # não vira "marca trocada"
        with patch.object(visao, "tesseract", return_value="tesseract"), \
                patch.object(visao, "mascara", return_value=None), \
                patch.object(visao, "_ocr_tsv", return_value=[("A66A", 40.0)]):
            r = visao.ler_textos(img)
        self.assertEqual(r["estado"], "inconclusivo")
        self.assertIsNone(visao.confere_marca("Asgard", r))                 # inconclusivo: não afirma nada

    def test_sem_tesseract_fica_indisponivel(self):
        with patch.object(visao, "tesseract", return_value=None):
            self.assertEqual(visao.ler_textos(None)["estado"], "indisponivel")


class Legendas(unittest.TestCase):
    def test_tempos_reconhecidos_e_reserva_proporcional(self):
        texto = "PC lento? Veja esse kit"
        g = criador.blocos(texto, 0.0, 2.0, [0.1, 0.4, 1.0, 1.3, 1.6])
        inicios = [a for x in g for a, _ in x["tempos"]]
        self.assertEqual(inicios, [0.1, 0.4, 1.0, 1.3, 1.6])
        self.assertLessEqual(g[-1]["fim"], 2.0)
        fora = criador.blocos(texto, 0.5, 2.0, [0.0, 0.1, 5.0, 5.0, 5.0])  # nunca sai da cena e segue em ordem
        t = [a for x in fora for a, _ in x["tempos"]]
        self.assertEqual(t, sorted(t))
        self.assertGreaterEqual(t[0], 0.5)
        self.assertEqual(criador.blocos(texto, 0.0, 2.0, [0.1]), criador.blocos(texto, 0.0, 2.0))   # não bate: reserva

    def test_alinhamento_das_palavras_com_o_roteiro(self):
        inicios, fracao = visao.alinhar_palavras("Veja esse kit DDR4 Asgard".split(),
                                                 [("Veja", 0.2), ("esse", 0.5), ("kit", 0.7), ("DDR4", 1.0),
                                                  ("as", 1.4), ("guardas", 1.5)])
        self.assertEqual(inicios[:4], [0.2, 0.5, 0.7, 1.0])
        self.assertGreater(inicios[4], 1.0)                                  # não reconhecida: interpolada
        self.assertAlmostEqual(fracao, 0.8)

    def test_tempos_guardados_e_incerto_usa_o_metodo_antigo(self):
        v = {"roteiro": {"cenas": [{"narracao": "Veja esse kit"}]}, "narracao": {"url": "/files/n.wav"}}
        resposta = {"ok": True, "inicios": [0.1, 0.4, 0.7], "reconhecidas": 1.0, "modelo": "whisper-small"}
        with patch.object(criador.library, "file_path", return_value=Path("n.wav")), \
                patch.object(visao, "disponivel", return_value=True), \
                patch.object(visao, "tempos_das_palavras", return_value=resposta) as tw:
            self.assertEqual(asyncio.run(criador.tempos_da_narracao(v)), [0.1, 0.4, 0.7])
            asyncio.run(criador.tempos_da_narracao(v))
            self.assertEqual(tw.call_count, 1)                               # mesma narração e texto: não refaz
        v["narracao"] = {"url": "/files/outra.wav"}
        with patch.object(criador.library, "file_path", return_value=Path("n.wav")), \
                patch.object(visao, "disponivel", return_value=True), \
                patch.object(visao, "tempos_das_palavras", return_value={**resposta, "ok": False}):
            self.assertIsNone(asyncio.run(criador.tempos_da_narracao(v)))
        with patch.object(criador.library, "file_path", return_value=Path("n.wav")), \
                patch.object(visao, "disponivel", return_value=True), \
                patch.object(visao, "tempos_das_palavras", side_effect=RuntimeError("falha nativa")):
            v["narracao"] = {"url": "/files/terceira.wav"}
            self.assertIsNone(asyncio.run(criador.tempos_da_narracao(v)))


class VersoesDaCena(unittest.TestCase):
    def test_refazer_guarda_a_anterior_e_restaurar_nao_cobra(self):
        cena = {"id": "c2", "clipe": {"url": "/files/antigo.mp4", "sig": "s1"}, "qc": {"sig": "s1", "nota": 8.0}}
        criador.guardar_anterior(cena)
        cena["clipe"] = {"url": "/files/novo.mp4", "sig": "s1"}
        cena.pop("qc")
        self.assertEqual(cena["anteriores"][0]["clipe"]["url"], "/files/antigo.mp4")
        self.assertEqual(cena["anteriores"][0]["qc"]["nota"], 8.0)
        v = {"id": "vr", "roteiro": {"cenas": [cena]}}

        async def corpo(_pedido):
            return {"url": "/files/antigo.mp4"}
        with patch.object(criador, "carregar", return_value=v), \
                patch.object(criador.library, "file_path", return_value=Path("x.mp4")), \
                patch.object(criador, "json_body", side_effect=corpo), \
                patch.object(criador, "salvar"), patch.object(criador, "publico", side_effect=lambda x: x), \
                patch.object(criador.geradores, "video") as gerar, patch.object(criador, "_gastar") as gastar:
            asyncio.run(criador.restaurar_cena("vr", "c2", None))
        self.assertEqual(cena["clipe"]["url"], "/files/antigo.mp4")
        self.assertEqual(cena["qc"]["nota"], 8.0)
        self.assertEqual([a["clipe"]["url"] for a in cena["anteriores"]], ["/files/novo.mp4"])
        gerar.assert_not_called()
        gastar.assert_not_called()

    def test_no_maximo_tres_versoes(self):
        cena = {}
        for k in range(5):
            cena["clipe"] = {"url": f"/files/{k}.mp4"}
            criador.guardar_anterior(cena)
        self.assertEqual([a["clipe"]["url"] for a in cena["anteriores"]], ["/files/4.mp4", "/files/3.mp4", "/files/2.mp4"])


class RevisaoComMedicao(unittest.TestCase):
    def _revisar(self, local, resposta, modelo_ok=True):
        cena = {"clipe": {"url": "/files/c.mp4", "sig": "s1"}, "movimento": "turn"}
        v = {"id": "v", "produto": {}, "produto_img": "/files/ref.png", "roteiro": {"cenas": [cena]}}

        async def quadros(*_a, **_k):
            return Path("revisao.png")

        async def modelo(*_a, **_k):
            return {"id": "m:free"} if modelo_ok else None

        async def falso(*_a, **_k):
            return resposta

        async def medir(*_a, **_k):
            return local
        with patch.object(criador, "quadros_para_revisao", side_effect=quadros), \
                patch.object(criador, "_modelo_revisao", side_effect=modelo), \
                patch.object(criador, "perguntar", side_effect=falso), \
                patch.object(criador, "evidencias_locais", side_effect=medir), \
                patch.object(criador.library, "file_path", side_effect=lambda u: Path(u)), \
                patch.object(criador, "salvar"):
            asyncio.run(criador.revisar_cena(v, cena, {}))
        return cena["qc"]

    def test_divergencia_marcada_e_sem_ia_fica_so_a_medicao(self):
        sinal = {"sinais": [{"tipo": "forma", "descricao": "trecho baixo-direita"}], "medidas": {}}
        qc = self._revisar(sinal, {"nota": 8, "problemas": []})
        self.assertEqual((qc["ok"], qc["local"]["acordo"]), (True, "divergem"))
        qc = self._revisar(sinal, None, modelo_ok=False)
        self.assertEqual((qc["estado"], qc["local"]["acordo"]), ("indisponivel", "so_local"))
        qc = self._revisar(None, {"nota": 9, "problemas": []})                 # camada ausente: como antes
        self.assertNotIn("local", qc)


class Paralaxe(unittest.TestCase):
    def test_desligada_nao_muda_videos_antigos_e_sem_modelo_volta_ao_zoom(self):
        v = {"roteiro": {"cenas": [{"narracao": "a"}], "gancho": "g"}, "narracao": {"url": "/n", "limites": []},
             "quadro_base": "/q", "produto_img": "/p"}
        with patch.object(criador, "config", return_value={**criador.CONFIG_PADRAO}):
            antes = criador.assinatura_render(v)
        with patch.object(criador, "config", return_value={**criador.CONFIG_PADRAO, "paralaxe": True}):
            self.assertNotEqual(criador.assinatura_render(v), antes)
        chamadas = []

        async def ff(*a, **_k):
            chamadas.append(a)
        with patch.object(criador, "config", return_value={**criador.CONFIG_PADRAO, "paralaxe": True}), \
                patch.object(visao, "disponivel", return_value=True), \
                patch.object(visao, "quadros_paralaxe", return_value=None), patch.object(criador, "ff", side_effect=ff):
            nome = asyncio.run(criador.foto_em_movimento(Path("f.png"), 1.0, 0, tempfile.mkdtemp(), "s.mp4"))
        self.assertEqual(nome, "s.mp4")
        self.assertTrue(any("zoompan" in " ".join(map(str, c)) for c in chamadas))


class SaldoExterno(unittest.TestCase):
    def test_sem_resposta_do_saldo_nao_gasta(self):
        e = {"video": {"provider_id": "magichour"}}

        async def falha(_key):
            raise criador.ProviderError("rede", 502)
        with patch.object(criador.geradores, "saldo_magichour", side_effect=falha), \
                patch.object(ias, "chave_de", return_value="k"):
            with self.assertRaises(criador.ProviderError) as erro:
                asyncio.run(criador._conferir_saldo_externo({}, e, [{"externo": 96}]))
        self.assertEqual(erro.exception.status, 503)
        self.assertIn("Nada foi enviado", erro.exception.message)


class Comparativo(unittest.TestCase):
    def test_site_nao_expoe_a_bancada(self):
        with patch.object(criador.hospedagem, "ATIVO", True):
            r = asyncio.run(criador.comparativo("index.html"))
        self.assertEqual(r.status_code, 404)
        r = asyncio.run(criador.comparativo("../../.env"))
        self.assertEqual(r.status_code, 404)


if __name__ == "__main__":
    unittest.main()
