"""Modo Moda: configuração, autorização da foto de pessoa, vídeo mudo (sem voz e sem reconhecimento de fala), texto
promocional opcional, tomada contínua com quadro de referência obrigatório, resolução nativa e aprovação por modo.
Produção SIMULADA (local), provedores bloqueados, dados temporários."""
import asyncio
import json
import unittest
from unittest.mock import patch

from tests.test_area_cliente import TEM_FFMPEG, Base

import comercial
import criador
import direcao
import financeiro
import moda
import planos
import registro
import simulacao


class Configuracao(unittest.TestCase):
    def test_modo_existe_e_nunca_e_escolhido_pelo_automatico(self):
        self.assertIn("moda", direcao.FORMATOS)
        self.assertEqual(direcao.FORMATO_DO_ESTILO["moda"], "moda")
        for risco in ({"nivel": "baixo"}, {"nivel": "alto", "motivos": ["liquido"]}):
            self.assertNotEqual(direcao.formato_efetivo("auto", {"apresentacao": "vestido"}, risco)["chave"], "moda")
        self.assertNotIn("moda", comercial.AUTO_POSSIVEIS)

    def test_seis_variacoes_dentro_de_um_modo(self):
        self.assertEqual(set(moda.ESTILOS), {"espelho", "celular", "pose", "apresentacao", "lookbook", "demonstracao"})

    def test_roteiro_deterministico_uma_cena_com_texto_opcional(self):
        v = {"opcoes": {"texto_tela": "Nossa, que linda!  Confira no carrinho.", "estilo_moda": "espelho"},
             "produto": {"nome": "Vestido floral"}}
        r = moda.roteiro(v)
        self.assertEqual(len(r["cenas"]), 1)
        self.assertEqual(r["cenas"][0]["narracao"], "Nossa, que linda! Confira no carrinho.")
        self.assertEqual(r["estilo"], "moda")
        self.assertIn("Vestido floral.", r["legenda_post"])
        self.assertEqual(moda.roteiro({"opcoes": {}})["cenas"][0]["narracao"], "")

    def test_pedidos_protegem_a_peca_e_a_pessoa(self):
        v = {"opcoes": {"estilo_moda": "espelho"}, "produto": {"aparencia": "vestido azul com estampa floral"}}
        q = moda.prompt_quadro(v, ["peca", "peca2"])
        self.assertIn("fictional adult woman", q)
        for termo in ("same color", "print", "neckline", "sleeves", "mirror"):
            self.assertIn(termo, q)
        q2 = moda.prompt_quadro(v, ["peca", "pessoa"])
        self.assertIn("authorized", q2)
        self.assertNotIn("fictional", q2)
        pv = moda.prompt_video(v)
        self.assertIn("One continuous", pv)
        self.assertIn("nobody speaks", pv)

    def test_quem_veste_mulher_ou_homem_e_textos_neutros(self):
        v = {"opcoes": {"estilo_moda": "lookbook", "pessoa_moda": "homem"}, "produto": {"aparencia": "camisa de linho"}}
        self.assertIn("fictional adult man", moda.prompt_quadro(v, ["peca"]))
        self.assertIn("fictional adult woman", moda.prompt_quadro({"opcoes": {"pessoa_moda": "x"}}, ["peca"]))
        for _, explicacao, cena, mov in moda.ESTILOS.values():   # o estilo não decide o gênero de quem veste
            self.assertNotRegex(explicacao, r"\bEla\b")
            self.assertNotRegex(cena + " " + mov, r"(?i)\b(she|her|he|his|him)\b")

    def test_custo_projetado_e_modelo_que_nao_cobre_a_tomada(self):
        c10 = moda.custo(10, "fal-ai/longcat-video/distilled/image-to-video/720p")
        self.assertTrue(c10["viavel"])
        self.assertGreater(c10["video_usd"], c10["quadro_usd"])
        self.assertFalse(moda.custo(10, "tbc/mischief-1/image-to-video")["viavel"])   # 5 s por pedido
        c20 = moda.custo(20, "fal-ai/ltx-2.3/image-to-video/fast")
        self.assertTrue(c20["viavel"])
        self.assertGreater(c20["total_usd"], c10["total_usd"])


class Pedido(Base):
    def corpo(self, **extra):
        return {"formato": "moda", "foto": self.foto(), "narracao": False, "estilo_moda": "espelho",
                "pessoa_moda": "mulher", **extra}

    def test_moda_recusa_narracao_e_pessoa_sem_autorizacao(self):
        self.preparar()
        with self.assertRaises(financeiro.Recusa):
            comercial.opcoes_do_pedido({**self.corpo(), "narracao": True})
        with self.assertRaises(financeiro.Recusa):
            comercial.opcoes_do_pedido(self.corpo(pessoa=self.foto()))
        o = comercial.opcoes_do_pedido(self.corpo(pessoa=self.foto(), autorizacao_pessoa=True,
                                                  texto_tela="Confira no carrinho"))
        self.assertEqual((o["narracao"], o["legendas"], o["texto_tela"]), (False, True, "Confira no carrinho"))
        self.assertFalse(comercial.opcoes_do_pedido(self.corpo())["legendas"])     # sem texto: nada na tela
        with self.assertRaises(financeiro.Recusa):                                  # pessoa só na Moda
            comercial.opcoes_do_pedido({"formato": "pov_review", "pessoa": self.foto()})
        with self.assertRaises(financeiro.Recusa):
            comercial.opcoes_do_pedido(self.corpo(texto_tela="x" * 91))

    def test_quem_veste_e_duplicar(self):
        self.preparar()
        self.assertEqual(comercial.opcoes_do_pedido(self.corpo(pessoa_moda="homem"))["pessoa_moda"], "homem")
        for vazio in ({}, {"pessoa_moda": ""}, {"pessoa_moda": None}):     # sem escolha explícita: recusado
            corpo = {k: v for k, v in self.corpo().items() if k != "pessoa_moda"} | vazio
            with self.assertRaises(financeiro.Recusa):
                comercial.opcoes_do_pedido(corpo)
        with self.assertRaises(financeiro.Recusa):
            comercial.opcoes_do_pedido(self.corpo(pessoa_moda="crianca"))
        o = comercial.opcoes_do_pedido(self.corpo(estilo_moda="pose", texto_tela="Linho", pessoa_moda="homem",
                                                  pessoa=self.foto(), autorizacao_pessoa=True))
        r = comercial._configuracao({"print": "/files/x.png", "opcoes": o, "pessoa_img": o["pessoa"], "narracao_ativa": False})
        # com a foto autorizada, quem veste é a pessoa da foto: o duplicado pede a escolha de novo (nada de padrão)
        self.assertEqual((r["formato"], r["estilo_moda"], r["texto_tela"], r["pessoa_moda"]), ("moda", "pose", "Linho", ""))
        self.assertNotIn("pessoa", r)          # a autorização vale para um vídeo: a foto da pessoa não é copiada
        self.assertFalse(r["narracao"])

    def test_producao_usa_uma_tomada_e_exige_o_quadro(self):
        self.preparar()
        prod = asyncio.run(comercial.montar_producao(planos.plano("essencial"), "", {}, sim=True,
                                                     opcoes=comercial.opcoes_do_pedido(self.corpo())))
        self.assertTrue(prod["ok"], prod)
        self.assertEqual(prod["config"]["cenas"], 1)
        self.assertEqual(prod["config"]["quadro_modelo"], moda.QUADRO_MODELO)
        self.assertFalse(prod["config"]["narracao"])
        self.assertEqual(prod["config"]["voz_modelo"], "")
        self.assertEqual(registro.VIDEO[prod["config"]["modelo_video"]]["resolucao"], "720p")
        # produção real sem o modelo do quadro aprovado: recusa (nunca vira foto animada)
        real = asyncio.run(comercial.montar_producao(planos.plano("essencial"), "", {}, sim=False,
                                                     opcoes=comercial.opcoes_do_pedido(self.corpo())))
        self.assertFalse(real["ok"])

    def test_quadro_da_moda_aprovado_por_modo(self):
        financeiro.definir("modelos_aprovados", json.dumps({moda.QUADRO_MODELO: {"modos": ["pov_review"]}}))
        self.assertNotIn(moda.QUADRO_MODELO, comercial.aprovados("moda"))
        financeiro.definir("modelos_aprovados", json.dumps({moda.QUADRO_MODELO: {"modos": ["moda"]}}))
        self.assertIn(moda.QUADRO_MODELO, comercial.aprovados("moda"))

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_api_direta_sem_quem_veste_e_recusada_antes_de_reservar(self):
        self.preparar()
        corpo = {k: v for k, v in self.corpo(chave="moda-sem-pessoa-01", confirmado=True).items() if k != "pessoa_moda"}
        r = self.cliente("POST", "/api/c/anuncios", json=corpo)
        self.assertEqual(r.status_code, 400, r.text)
        self.assertIn("quem veste", r.json()["error"]["message"])
        self.assertEqual(financeiro._ler("SELECT id FROM pedidos"), [])
        self.assertEqual(financeiro._ler("SELECT id FROM gastos"), [])

    def test_fluxo_simulado_mudo_com_texto_e_sem_voz(self):
        self.preparar()
        chamadas = []

        async def voz(*a, **k):
            chamadas.append("voz")
            raise AssertionError("Moda não narra")
        corpo = self.corpo(chave="moda-clique-0001", confirmado=True, texto_tela="Nossa, que linda! Confira no carrinho.",
                           nome="Vestido floral")
        with patch.object(simulacao, "voz", voz), \
                patch.object(criador.visao, "tempos_das_palavras", side_effect=AssertionError("sem reconhecimento")):
            r = self.cliente("POST", "/api/c/anuncios", json=corpo)
            self.assertEqual(r.status_code, 200, r.text)
            a = self.esperar(r.json()["id"])
        self.assertEqual(a["estado"], "pronto", a)
        self.assertEqual(chamadas, [])
        self.assertFalse(a["narracao"])
        self.assertEqual([e["id"] for e in a["etapas"]], ["analise", "roteiro", "quadro_moda", "cenas", "montagem"])
        v = criador.carregar(a["id"])
        self.assertEqual(len(v["roteiro"]["cenas"]), 1)
        self.assertTrue(v["roteiro"]["cenas"][0]["imagem"]["pov"])               # quadro de referência feito
        self.assertGreaterEqual(v["render"]["gerado_s"], 10 - 0.05)              # vídeo gerado, nunca foto animada
        etapas = [g["etapa"] for g in financeiro.gastos_do_pedido(v["pedido"])]
        self.assertIn("quadro", etapas)
        self.assertNotIn("narracao", etapas)
        # descrição do post sem promessa de carrinho (quem adiciona o produto é o cliente, no TikTok); o texto na tela
        # fala do carrinho, então a revisão avisa (Missão 9)
        self.assertNotIn("carrinho", a["legenda"].lower())
        self.assertTrue(a["legenda"].endswith("Vídeo criado com IA."))
        self.assertTrue(a["chamada_carrinho"])
        self.assertTrue(3 <= len(a["hashtags"]) <= 6, a["hashtags"])
        # vídeo com foto de pessoa real: nem rascunho nem publicação pela Cenara
        v["opcoes"]["pessoa"] = "/files/pessoa.png"
        criador.salvar(v)
        for rota, corpo in ((f"/api/c/anuncios/{a['id']}/rascunho-tiktok", {"conta": "x", "chave": "rasc-pessoa-01"}),
                            (f"/api/c/anuncios/{a['id']}/publicacoes", {"conta": "x", "chave": "pub-pessoa-01"})):
            r = self.cliente("POST", rota, json=corpo)
            self.assertEqual(r.status_code, 403, (rota, r.text))
            self.assertIn("pessoa real", r.json()["error"]["message"])
        self.assertTrue(self.cliente("GET", f"/api/c/anuncios/{a['id']}/rascunho-tiktok").json()["pessoa_real"])
        self.conferir_sem_vazamento()


if __name__ == "__main__":
    unittest.main()
