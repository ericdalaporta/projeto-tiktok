"""Missão 9: regressões da auditoria do pipeline (arquivo final conferido antes de ficar pronto)."""
import asyncio
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_area_cliente import TEM_FFMPEG

import criador

BOM = {"w": 1080, "h": 1920, "vcodec": "h264", "pix_fmt": "yuv420p", "fps": 30.0, "audio": True, "acodec": "aac", "dur": 10.02}


class ArquivoFinal(unittest.TestCase):
    def test_final_certo_passa(self):
        self.assertEqual(criador.problemas_do_final(BOM, 10.0), [])

    def test_cada_defeito_e_recusado(self):
        casos = {"w": 720, "vcodec": "hevc", "pix_fmt": "yuv444p", "fps": 24.0, "audio": False, "acodec": "mp3",
                 "dur": 0.4}
        for campo, valor in casos.items():
            self.assertTrue(criador.problemas_do_final({**BOM, campo: valor}, 10.0), campo)
        self.assertTrue(criador.problemas_do_final({**BOM, "dur": 6.1}, 10.0))          # truncado
        self.assertTrue(criador.problemas_do_final({**BOM, "dur": 14.0}, 10.0))         # longo demais
        self.assertEqual(criador.problemas_do_final({**BOM, "dur": 10.8}, 10.0), [])    # folga de 1 s

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_sonda_le_um_mp4_de_verdade(self):
        with tempfile.TemporaryDirectory() as d:
            arq = Path(d, "x.mp4")
            subprocess.run([criador._exe("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=2",
                            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "2", "-c:v", "libx264",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", str(arq)], check=True)
            info = asyncio.run(criador.sonda(arq))
            self.assertEqual(criador.problemas_do_final(info, 2.0), [], info)
            mudo = Path(d, "mudo.mp4")
            subprocess.run([criador._exe("ffmpeg"), "-v", "error", "-i", str(arq), "-an", "-c", "copy", str(mudo)], check=True)
            self.assertIn("sem faixa de áudio AAC", criador.problemas_do_final(asyncio.run(criador.sonda(mudo)), 2.0))


if __name__ == "__main__":
    unittest.main()


class TextoDoPost(unittest.TestCase):
    """A descrição sai da própria resposta do roteiro (nenhuma chamada paga a mais), sem promessa de carrinho/link e
    com a linha de IA; 3 a 6 hashtags válidas; "Restaurar texto sugerido" não custa nada."""

    def v(self, legenda, tags, idioma="pt-BR", nome="Garrafa Térmica Azul"):
        return {"produto": {"nome": nome}, "idioma": idioma,
                "roteiro": {"legenda_post": legenda, "hashtags": tags,
                            "cenas": [{"narracao": "Olha o encaixe da tampa.", "texto_tela": ""},
                                      {"narracao": "Confira no carrinho deste vídeo.", "texto_tela": ""}]}}

    def test_tira_carrinho_e_link_mantem_ia_e_hashtags_validas(self):
        import comercial
        v = self.v("Tampa que encaixa firme. Corre no carrinho laranja! Link na bio.",
                   ["#garrafa", "#Garrafa", "#garrafa térmica", "sem cerquilha", "#123", "#x!", "#casa", "#cozinha",
                    "#viagem", "#trabalho"])
        comercial._legenda_do_post(v)
        r = v["roteiro"]
        self.assertTrue(r["legenda_post"].startswith("Tampa que encaixa firme."))
        self.assertNotRegex(r["legenda_post"].lower(), r"carrinh|link")
        self.assertTrue(r["legenda_post"].endswith("Vídeo criado com IA."))
        self.assertEqual(r["legenda_post"].count("Vídeo criado com IA."), 1)
        self.assertTrue(3 <= len(r["hashtags"]) <= 6, r["hashtags"])
        self.assertIn("#achadinhos", r["hashtags"])
        self.assertNotIn("#tiktokshop", r["hashtags"])          # Missão 10: sem loja do TikTok
        self.assertEqual(len({h.casefold() for h in r["hashtags"]}), len(r["hashtags"]))
        for h in r["hashtags"]:
            self.assertRegex(h, r"^#\w+$")
        self.assertEqual((r["legenda_sugerida"], r["hashtags_sugeridas"]), (r["legenda_post"], r["hashtags"]))
        self.assertTrue(comercial.fala_cita_carrinho(v))

    def test_sem_sugestao_usa_o_nome_e_completa_tres_hashtags(self):
        import comercial
        v = self.v("", [], idioma="en")
        comercial._legenda_do_post(v)
        r = v["roteiro"]
        self.assertEqual(r["legenda_post"], "Garrafa Térmica Azul.\n\nVideo made with AI.")
        self.assertEqual(len(r["hashtags"]), 3)
        self.assertIn("#garrafa", r["hashtags"])        # a palavra principal do nome, nada inventado

    def test_hashtags_do_cliente_normalizadas(self):
        import comercial
        self.assertEqual(comercial.hashtags_validas("#a, b  #a #ç_x #!!", 10), ["#a", "#b", "#ç_x"])
        self.assertEqual(len(comercial.hashtags_validas([f"#t{i}" for i in range(20)], 10)), 10)



class EnvioDeRascunho(unittest.TestCase):
    """Rascunho para a caixa de entrada do TikTok (simulado): capacidades declaradas, estados honestos (rascunho nunca é
    "publicado"), idempotência, duplicidade, posse, pessoa real bloqueada e o provedor real desligado. Sem rede."""

    def setUp(self):
        import os
        import library
        import publicacao as pb
        import envio_tiktok as et
        self.pb, self.et = pb, et
        library.init()
        self.url = library.save_file(b"video-" + os.urandom(8), "video/mp4", "mp4")
        self.cliente = "cli_" + os.urandom(4).hex()
        self.conta = pb.conectar_simulada(self.cliente, "Loja Teste", agora=1_800_000_000)["id"]

    def chave(self):
        import os
        return "rasc-" + os.urandom(6).hex()

    def test_capacidades_e_real_desligado(self):
        et = self.et
        self.assertFalse(et.REAL)
        for nome, cap in et.CAPACIDADES.items():
            self.assertFalse(cap.legenda_transferida, nome)     # modo upload não leva a descrição
            self.assertFalse(cap.ancora_produto, nome)          # âncora exige outra API: ninguém tem
            self.assertFalse(cap.post_direto, nome)
        with self.assertRaises(self.pb.FalhaProvedor):
            et.RascunhoReal().iniciar({}, {"id": "x"})

    def test_estados_honestos(self):
        et = self.et
        self.assertEqual(et.estado_do_status("SEND_TO_USER_INBOX"), "aguardando_cliente")
        self.assertEqual(et.estado_do_status("PUBLISH_COMPLETE"), "desconhecido")       # sem id do post não prova
        self.assertEqual(et.estado_do_status("PUBLISH_COMPLETE", "7312"), "publicado_verificado")
        self.assertEqual(et.estado_do_status("FAILED"), "falhou")
        self.assertEqual(et.estado_do_status("ALGO_NOVO"), "desconhecido")
        with self.assertRaises(ValueError):
            et.mudar("preparado", "publicado_verificado")
        with self.assertRaises(ValueError):
            et.mudar("falhou", "upload_iniciado")
        self.assertEqual(set(et.ESTADOS), {"preparado", "upload_iniciado", "enviado", "aguardando_cliente",
                                           "publicado_verificado", "falhou", "desconhecido"})
        self.assertNotIn("public", et.ESTADOS["aguardando_cliente"].lower())

    def test_fluxo_simulado_idempotente_e_sem_duplicar(self):
        et, t0 = self.et, 1_800_000_000
        k = self.chave()
        e = et.preparar(self.cliente, self.conta, "v1", self.url, k, False, agora=t0)
        self.assertEqual((e["estado"], e["simulado"], e["legenda_transferida"]), ("upload_iniciado", True, False))
        self.assertEqual(et.preparar(self.cliente, self.conta, "v1", self.url, k, False, agora=t0)["id"], e["id"])
        with self.assertRaises(self.pb.Recusa):
            et.preparar(self.cliente, self.conta, "v1", self.url, self.chave(), False, agora=t0)
        self.assertEqual(et.conciliar(self.cliente, "v1", agora=t0 + 1)[0]["estado"], "upload_iniciado")
        self.assertEqual(et.conciliar(self.cliente, "v1", agora=t0 + 5)[0]["estado"], "aguardando_cliente")
        # a simulação nunca afirma que o cliente publicou
        self.assertEqual(et.conciliar(self.cliente, "v1", agora=t0 + 9999)[0]["estado"], "aguardando_cliente")
        self.assertEqual(et.conciliar("outro_cliente", "v1", agora=t0 + 5), [])

    def test_pessoa_real_e_conta_de_outro_recusadas(self):
        et = self.et
        with self.assertRaises(self.pb.Recusa) as ctx:
            et.preparar(self.cliente, self.conta, "v1", self.url, self.chave(), True)
        self.assertEqual(ctx.exception.status, 403)
        with self.assertRaises(self.pb.Recusa):
            et.preparar("outro_cliente", self.conta, "v1", self.url, self.chave(), False)

    def test_falha_do_provedor_fica_falhou_e_permite_tentar_de_novo(self):
        et, pb = self.et, self.pb
        conta = pb.conectar_simulada(self.cliente, "Falha", simular="falha_definitiva", agora=1_800_000_000)["id"]
        e = et.preparar(self.cliente, conta, "v1", self.url, self.chave(), False)
        self.assertEqual(e["estado"], "falhou")
        self.assertTrue(e["erro"])
        self.assertEqual(et.preparar(self.cliente, conta, "v1", self.url, self.chave(), False)["estado"], "falhou")
