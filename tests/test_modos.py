"""Os seis modos de criação e o idioma do vídeo (docs/POV.md): cada modo muda de verdade o roteiro, o pedido ao
modelo de vídeo, a regra de mãos e o custo; o idioma do vídeo muda roteiro, voz, legendas e post. Sem rede e sem
custo."""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import comercial  # noqa: E402
import criador  # noqa: E402
import direcao  # noqa: E402
import financeiro  # noqa: E402
import ias  # noqa: E402
import simulacao  # noqa: E402
from test_area_cliente import TEM_FFMPEG, Base  # noqa: E402
from test_pov import BAIXO, PEGA, projeto  # noqa: E402

MODOS = ("pov_unboxing", "pov_review", "ugc_review", "cinematico", "demonstracao")
O = {"id": "fal-ai/longcat-video/distilled/image-to-video/480p"}


class Modos(unittest.TestCase):
    def test_seis_modos_com_nome_e_explicacao(self):
        self.assertEqual(set(direcao.FORMATOS), {"auto", "moda", *MODOS})   # Moda: Missão 7 (tests/test_moda.py)
        for k, (nome, desc) in direcao.FORMATOS.items():
            self.assertTrue(nome and len(desc) > 30, k)
        self.assertFalse(any(re.search(r"\bmodelo\b|\bfal\b|kling|wan|seedance", d, re.I)
                             for _, d in direcao.FORMATOS.values()))

    def test_nomes_antigos_continuam_aceitos(self):
        self.assertEqual(direcao.chave_formato("pov_demonstracao"), "pov_review")
        self.assertEqual(direcao.chave_formato("vitrine"), "cinematico")
        self.assertEqual(comercial.opcoes_do_pedido({"formato": "vitrine"})["formato"], "cinematico")

    def test_cada_modo_tem_bloco_de_roteiro_proprio(self):
        blocos = {m: criador._bloco_formato(projeto(m), 4) for m in MODOS}
        self.assertEqual(len(set(blocos.values())), len(MODOS))
        self.assertIn("UGC REVIEW", blocos["ugc_review"])
        self.assertIn("gancho", blocos["ugc_review"])
        self.assertIn("Nenhuma mão", blocos["cinematico"])
        self.assertIn("inspeção", blocos["pov_review"])
        self.assertIn("funções", blocos["demonstracao"])

    def test_cada_modo_muda_o_pedido_de_video(self):
        pedidos = {}
        for m in MODOS:
            v = projeto(m)
            pedidos[m] = criador.prompt_video(v, v["roteiro"]["cenas"][0], 0, O)
        self.assertEqual(len(set(pedidos.values())), len(MODOS))
        self.assertIn("No hands and no people", pedidos["cinematico"])
        self.assertIn("rim light", pedidos["cinematico"])
        self.assertIn("arm's length", pedidos["ugc_review"])
        self.assertIn("forearms", pedidos["pov_review"])
        self.assertIn("side at table height", pedidos["demonstracao"])
        for m in ("pov_review", "ugc_review", "demonstracao"):        # sem mão na foto: entram pela borda
            self.assertIn("bottom edge", pedidos[m], m)

    def test_regra_de_maos_por_modo(self):
        for m in ("pov_review", "ugc_review", "demonstracao"):
            c = [{"tipo": "ia", "movimento": PEGA, "camera": "push_in"}]
            direcao.ajustar_cenas(c, BAIXO, "", "isolado", m)
            self.assertTrue(c[0]["movimento"].startswith(direcao.POV_ENTRADA), m)
        c = [{"tipo": "ia", "movimento": PEGA, "camera": "push_in"}]
        direcao.ajustar_cenas(c, BAIXO, "", "isolado", "cinematico")
        self.assertNotIn("hand", c[0]["movimento"].lower().replace("no hands", ""))

    def test_automatico_explica_a_escolha_sem_nome_de_modelo(self):
        for prod, emb, esperado in (({"apresentacao": "isolado"}, False, "pov_review"),
                                    ({"apresentacao": "isolado"}, True, "pov_unboxing"),
                                    ({"apresentacao": "vestido"}, False, "cinematico")):
            ef = direcao.formato_efetivo("auto", prod, BAIXO, emb)
            self.assertEqual(ef["chave"], esperado)
            self.assertTrue(ef["aviso"].startswith("Escolhemos"))

    def test_demonstracao_sem_funcoes_avisa(self):
        lim = direcao.limitacoes("demonstracao", {"apresentacao": "na_mao"}, BAIXO, False, False)
        self.assertTrue(any("funções" in x for x in lim))

    def test_ugc_sem_narracao_e_recusado(self):
        with self.assertRaises(financeiro.Recusa) as e:
            comercial.opcoes_do_pedido({"formato": "ugc_review", "narracao": False})
        self.assertEqual(e.exception.status, 400)

    def test_quadro_pov_so_nos_modos_pov(self):
        self.assertEqual(comercial.SEM_QUADRO, {"cinematico", "demonstracao"})
        self.assertTrue(direcao.POV.isdisjoint(comercial.SEM_QUADRO))


class Idioma(unittest.TestCase):
    def test_opcoes_validam_idioma_e_estilo_de_legenda(self):
        o = comercial.opcoes_do_pedido({"formato": "auto", "idioma": "en", "estilo_legenda": "minima"})
        self.assertEqual((o["idioma"], o["estilo_legenda"]), ("en", "minima"))
        for ruim in ({"idioma": "fr"}, {"estilo_legenda": "neon"}):
            with self.assertRaises(financeiro.Recusa):
                comercial.opcoes_do_pedido(ruim)

    def test_roteiro_pede_o_idioma_do_video(self):
        self.assertNotIn("IDIOMA DO VÍDEO", criador.prompt_roteiro(projeto("pov_review")))
        t = criador.prompt_roteiro(projeto("pov_review", idioma="en"))
        self.assertIn("IDIOMA DO VÍDEO", t)
        self.assertIn("inglês", t)

    def test_chamada_e_post_no_idioma(self):
        rot = {"cenas": [{"narracao": "Grab it now. Link in bio!", "texto_tela": "In the cart"}]}
        direcao.corrigir_roteiro(rot, [], "en")
        self.assertEqual(rot["cenas"][0], {"narracao": "Grab it now.", "texto_tela": ""})    # sem chamada nova
        v = projeto("pov_review", idioma="es")
        v["roteiro"].update(legenda_post="Mira esto.", hashtags=["#hogar"])
        comercial._legenda_do_post(v)
        self.assertIn("Video creado con IA.", v["roteiro"]["legenda_post"])
        self.assertIn("#hallazgos", v["roteiro"]["hashtags"])
        self.assertNotIn("#achadinhos", v["roteiro"]["hashtags"])

    def test_fala_em_portugues_por_extenso_so_em_portugues(self):
        v = projeto("pov_review")
        v["roteiro"]["cenas"][0]["narracao"] = "Custa R$ 49,90."
        self.assertNotIn("49,90", criador.falado(v))
        v["idioma"] = "en"
        v["roteiro"]["cenas"][0]["narracao"] = "It costs $49.90."
        self.assertIn("49.90", criador.falado(v))

    def test_pedido_de_voz_leva_o_idioma(self):
        esq = {"campos": {"text": {"tipos": ["string"]}, "language_code": {"tipos": ["string"]}}, "obrigatorios": []}
        with patch.object(ias, "_completar", lambda e, x: x):
            self.assertEqual(ias.pedido_voz(esq, "Hi", "", idioma="en")["language_code"], "en")
            self.assertEqual(ias.pedido_voz(esq, "Oi", "")["language_code"], "pt")
            enum = {**esq, "campos": {**esq["campos"], "language_code": {"enum": ["pt-BR", "en-US", "es-419"]}}}
            self.assertEqual(ias.pedido_voz(enum, "Hola", "", idioma="es")["language_code"], "es-419")

    def test_roteiro_simulado_no_idioma(self):
        en, es = simulacao.roteiro("Lamp", 3, "en"), simulacao.roteiro("Lámpara", 3, "es")
        self.assertIn("comments", en)                       # o fechamento no idioma do vídeo, sem carrinho (Missão 10)
        self.assertIn("comentarios", es)
        self.assertNotRegex(en + es, r"(?i)\bcart\b|carrito|tiktokshop")


class FluxoModos(Base):
    def criar(self, chave, **extra):
        corpo = {"chave": chave, "foto": self.foto(), "nome": "Garrafa Azul", "confirmado": True, "formato": "auto",
                 **extra}
        return self.cliente("POST", "/api/c/anuncios", json=corpo)

    def test_conta_descreve_modos_e_idiomas_sem_nome_tecnico(self):
        self.preparar()
        c = self.cliente("GET", "/api/c/conta").json()
        self.assertEqual(set(c["formatos"]), set(direcao.FORMATOS))
        self.assertTrue(c["formatos"]["ugc_review"]["precisa_narracao"])
        self.assertEqual(c["formatos"]["cinematico"]["maos"], "nenhuma")
        self.assertEqual(set(c["idiomas"]), {"pt-BR", "en", "es"})

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_video_em_ingles_ugc(self):
        self.preparar()
        r = self.cliente("POST", "/api/c/anuncios/resumo", json={"foto": self.foto(), "formato": "ugc_review",
                                                                   "voz": "julia", "idioma": "en"}).json()
        self.assertTrue(r["pode_criar"], r)
        self.assertEqual((r["modo"], r["idioma"]), ("ugc_review", "en"))
        self.assertTrue(any("pronúncia" in a for a in r["avisos"]))      # nada de prometer pronúncia validada
        a = self.criar("clique-modo-en", formato="ugc_review", voz="julia", idioma="en",
                       estilo_legenda="contraste").json()
        fim = self.esperar(a["id"])
        self.assertEqual(fim["estado"], "pronto", fim)
        self.assertEqual((fim["modo"], fim["idioma"], fim["estilo_legenda"]), ("ugc_review", "en", "contraste"))
        self.assertIn("Video made with AI.", fim["legenda"])
        self.assertTrue(any("comments" in f for f in fim["falas"]))       # a fala em inglês
        self.assertFalse(any(direcao.chamada_proibida(f) for f in fim["falas"]))
        v = criador.carregar(a["id"])
        self.assertEqual(v["roteiro"]["estilo"], "ugc_review")
        self.conferir_sem_vazamento()


if __name__ == "__main__":
    unittest.main()
