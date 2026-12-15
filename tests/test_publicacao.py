"""Fila de publicação no TikTok (simulada): consentimento ligado ao vídeo e aos metadados, idempotência, duplicidade,
agendamento em UTC, novas tentativas, token, cancelamento, retomada e posse. Sem rede e sem custo."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import library  # noqa: E402
import publicacao as pb  # noqa: E402

T0 = 1_800_000_000          # um instante fixo (UTC)


def corpo(**extra):
    base = {"privacidade": "PUBLIC_TO_EVERYONE", "legenda": "Olha este detalhe", "hashtags": ["tiktokshop"],
            "consentimento": True, "chave": "chave-" + os.urandom(6).hex(), "quando": "agora"}
    base.update(extra)
    return base


class Base(unittest.TestCase):
    def setUp(self):
        library.init()
        self.url = library.save_file(b"video-" + os.urandom(8), "video/mp4", "mp4")
        self.atual = {"v1": self.url}
        self.cliente = "cli_" + os.urandom(4).hex()
        self.conta = pb.conectar_simulada(self.cliente, "Loja Teste", agora=T0)["id"]

    def video_atual(self, vid):
        return self.atual.get(vid)

    def criar(self, **extra):
        return pb.criar(self.cliente, self.conta, "v1", self.url, 15.0, corpo(**extra), agora=T0)

    def rodar(self, t):
        return pb.processar(self.video_atual, agora=t)


class Regras(Base):
    def test_privacidade_sem_padrao_e_so_das_opcoes_da_conta(self):
        with self.assertRaises(pb.Recusa):
            self.criar(privacidade="")
        with self.assertRaises(pb.Recusa):
            self.criar(privacidade="FOLLOWER_OF_CREATOR")      # só para conta privada

    def test_sem_consentimento_nao_entra_na_fila(self):
        with self.assertRaises(pb.Recusa):
            self.criar(consentimento=False)

    def test_divulgacao_comercial(self):
        with self.assertRaises(pb.Recusa):                       # ligada sem dizer de quem é a marca
            self.criar(comercial={"ativo": True})
        with self.assertRaises(pb.Recusa):                       # conteúdo de marca não pode ser "só eu"
            self.criar(privacidade="SELF_ONLY", comercial={"ativo": True, "conteudo_de_marca": True})
        p = self.criar(comercial={"ativo": True, "sua_marca": True})
        self.assertTrue(p["comercial"]["sua_marca"])

    def test_rotulo_de_ia_sempre_ligado_e_interacoes_desligadas_por_padrao(self):
        p = self.criar(ia=False)
        self.assertTrue(p["ia"])
        meta = pb.metadados(corpo(), pb.criador(self.cliente, self.conta, T0), 15)
        self.assertFalse(meta["comentarios"] or meta["dueto"] or meta["stitch"])

    def test_legenda_longa_demais(self):
        with self.assertRaises(pb.Recusa):
            self.criar(legenda="a" * 2300)

    def test_horario_em_utc_e_com_fuso(self):
        from datetime import datetime, timezone
        agora = datetime(2027, 1, 20, tzinfo=timezone.utc).timestamp()
        s = pb.quando_utc("2027-02-01T12:00:00-03:00", agora=agora)
        self.assertEqual(datetime.fromtimestamp(s, timezone.utc).isoformat(), "2027-02-01T15:00:00+00:00")
        with self.assertRaises(pb.Recusa):
            pb.quando_utc("2027-02-01T12:00:00", agora=agora)                  # sem fuso: recusado
        with self.assertRaises(pb.Recusa):
            pb.quando_utc("2020-01-01T00:00:00Z", agora=agora)                 # passado
        with self.assertRaises(pb.Recusa):
            pb.quando_utc(pb._iso(int(agora) + 40 * 86400), agora=agora)       # longe demais


class Fila(Base):
    def test_publica_agora_e_concilia_status(self):
        p = self.criar()
        self.assertEqual(p["estado"], "agendada")
        self.rodar(T0)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "processando")
        self.rodar(T0 + 10)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "publicada")

    def test_mesma_chave_devolve_a_mesma_e_video_nao_duplica(self):
        c = corpo()
        a = pb.criar(self.cliente, self.conta, "v1", self.url, 15, c, agora=T0)
        b = pb.criar(self.cliente, self.conta, "v1", self.url, 15, c, agora=T0)
        self.assertEqual(a["id"], b["id"])
        with self.assertRaises(pb.Recusa):                       # outro clique, mesmo vídeo, mesma conta
            self.criar()

    def test_agendada_so_sai_na_hora(self):
        self.criar(quando=pb._iso(T0 + 3600))
        self.rodar(T0 + 60)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "agendada")
        self.rodar(T0 + 3600)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "processando")

    def test_video_trocado_depois_da_aprovacao_nao_e_publicado(self):
        self.criar(quando=pb._iso(T0 + 600))
        self.atual["v1"] = library.save_file(b"outro-video", "video/mp4", "mp4")   # remontado
        self.rodar(T0 + 600)
        p = pb.do_video(self.cliente, "v1")[0]
        self.assertEqual(p["estado"], "consentimento")
        self.assertIn("aprove de novo", p["erro"].lower())

    def test_arquivo_alterado_no_mesmo_endereco_tambem_e_barrado(self):
        self.criar(quando=pb._iso(T0 + 600))
        library.file_path(self.url).write_bytes(b"conteudo-diferente")
        self.rodar(T0 + 600)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "consentimento")

    def test_cancelar_agendada(self):
        p = self.criar(quando=pb._iso(T0 + 600))
        self.assertEqual(pb.cancelar(self.cliente, p["id"], agora=T0)["estado"], "cancelada")
        self.rodar(T0 + 600)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "cancelada")
        self.criar()                                            # cancelada não bloqueia uma nova aprovação

    def test_outro_cliente_nao_ve_nem_cancela(self):
        p = self.criar(quando=pb._iso(T0 + 600))
        with self.assertRaises(pb.Recusa):
            pb.cancelar("cli_intruso", p["id"], agora=T0)
        self.assertEqual(pb.do_video("cli_intruso", "v1"), [])
        with self.assertRaises(pb.Recusa):                      # nem publica na conta de outro
            pb.criar("cli_intruso", self.conta, "v1", self.url, 15, corpo(), agora=T0)


class Falhas(Base):
    def conta_com(self, simular):
        self.conta = pb.conectar_simulada(self.cliente, "Loja " + simular, simular=simular, agora=T0)["id"]

    def test_falha_temporaria_tenta_de_novo_com_espera(self):
        self.conta_com("falha_temporaria")
        self.criar()
        self.rodar(T0)
        p = pb.do_video(self.cliente, "v1")[0]
        self.assertEqual((p["estado"], p["tentativas"]), ("agendada", 1))
        self.rodar(T0 + 30)                                     # antes da espera: nada
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["tentativas"], 1)
        self.rodar(T0 + 60)
        self.rodar(T0 + 60 + 300)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "processando")

    def test_falha_definitiva_nao_repete(self):
        self.conta_com("falha_definitiva")
        self.criar()
        self.rodar(T0)
        p = pb.do_video(self.cliente, "v1")[0]
        self.assertEqual(p["estado"], "falhou")
        self.assertIn("legenda", p["erro"])

    def test_token_e_refresh_vencidos_pedem_para_reconectar(self):
        self.conta_com("token_vencido")
        self.criar()
        self.rodar(T0)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "reautorizar")
        self.assertTrue(pb.contas(self.cliente)[-1]["precisa_reconectar"])

    def test_token_vencido_e_renovado_sem_parar(self):
        self.criar(quando=pb._iso(T0 + 3 * 3600))               # o token de 2 h vence antes do horário
        self.rodar(T0 + 3 * 3600)
        self.assertEqual(pb.do_video(self.cliente, "v1")[0]["estado"], "processando")

    def test_reiniciar_no_meio_do_envio_nao_reenvia_sozinho(self):
        p = self.criar()
        with pb._tx() as con:                                   # o app caiu depois de marcar "enviando"
            pb._mudar(con, p["id"], "enviando", T0)
        pb.retomar(agora=T0 + 5)
        self.rodar(T0 + 10)
        r = pb.do_video(self.cliente, "v1")[0]
        self.assertEqual(r["estado"], "incerta")
        self.assertIn("Confira no TikTok", r["erro"])

    def test_limite_diario_da_conta(self):
        with pb._tx() as con:
            for k in range(pb.POSTS_POR_DIA):
                con.execute("INSERT INTO publicacoes (id, cliente, conta, video, arquivo, video_sha, metadados, "
                            "metadados_sha, consentimento, consentido_em, agendado, estado, proxima, chave, criado, "
                            "atualizado, publicado_em) VALUES (?, ?, ?, ?, '', ?, '{}', '', '', 0, 0, 'publicada', 0, "
                            "?, 0, 0, ?)", (f"x{k}{self.conta}", self.cliente, self.conta, f"o{k}", f"sha{k}",
                                            f"k{k}{self.conta}", T0 - 100))
        self.assertFalse(pb.criador(self.cliente, self.conta, T0)["pode_publicar"])
        with self.assertRaises(pb.Recusa):
            self.criar()

    def test_provedor_real_desligado(self):
        self.assertFalse(pb.REAL)
        with self.assertRaises(pb.FalhaProvedor):
            pb.ProvedorReal().iniciar({}, {})
        self.assertIsInstance(pb.provedor({"simulado": 0}), pb.ProvedorReal)


if __name__ == "__main__":
    unittest.main()
