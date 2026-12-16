"""Controles de operação (Missão 8): registros sem segredos e cópia de segurança consistente dos bancos."""
import io
import logging
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import operacao


class Registros(unittest.TestCase):
    def test_redige_valores_do_ambiente_e_formatos_de_credencial(self):
        with patch.dict(os.environ, {"FAL_KEY": "abcd1234-efgh-5678:ijklmnop", "ASAAS_WEBHOOK_TOKEN": "tok-webhook-123456"}):
            t = operacao.redigir("falhou com abcd1234-efgh-5678:ijklmnop e tok-webhook-123456")
        self.assertNotIn("abcd1234", t)
        self.assertNotIn("tok-webhook", t)
        casos = {
            "Authorization: Key 0123456789abcdef0123": "0123456789abcdef",
            'headers={"access_token": "$aact_YTU5YTE0M2M2N2I4MTliNzk0"}': "YTU5YTE0",
            "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig": "eyJhbGci",
            "chave sk-proj-0123456789abcdefghij recusada": "sk-proj",
            "api_key=sup3rs3cr3tv4lu3": "sup3rs3cr3t",
        }
        for texto, segredo in casos.items():
            self.assertNotIn(segredo, operacao.redigir(texto), texto)
        comum = "Vídeo 3 pronto em 12 s; ffmpeg ok; chave do pedido pedido-123"
        self.assertEqual(operacao.redigir(comum), comum)                      # texto comum não muda

    def test_traceback_registrado_sai_sem_o_segredo(self):
        operacao.instalar_filtro_de_segredos()
        saida = io.StringIO()
        h = logging.StreamHandler(saida)
        h.setFormatter(logging.Formatter("%(message)s"))
        log = logging.getLogger("teste-operacao")
        log.addHandler(h)
        self.addCleanup(log.removeHandler, h)
        with patch.dict(os.environ, {"ELEVENLABS_API_KEY": "el-segredo-0987654321"}):
            try:
                raise RuntimeError("recusado: el-segredo-0987654321 / Authorization: Key 0123456789abcdef0123")
            except RuntimeError:
                log.exception("falha ao chamar o provedor com %s", "el-segredo-0987654321")
        texto = saida.getvalue()
        self.assertIn("RuntimeError", texto)
        self.assertNotIn("el-segredo", texto)
        self.assertNotIn("0123456789abcdef", texto)


class CopiaDeSeguranca(unittest.TestCase):
    def test_backup_consistente_conferido_e_adulteracao_detectada(self):
        with tempfile.TemporaryDirectory() as d:
            dados = Path(d) / "dados"
            dados.mkdir()
            con = sqlite3.connect(dados / "financeiro.db")
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("CREATE TABLE clientes (id TEXT)")
            con.executemany("INSERT INTO clientes VALUES (?)", [(f"c{i}",) for i in range(50)])
            con.commit()                                                     # conexão aberta, como o app
            (dados / "files").mkdir()
            (dados / "files" / "grande.mp4").write_bytes(b"x" * 1000)
            pasta = operacao.backup(Path(d) / "copia", dados=dados)
            con.close()
            self.assertEqual(operacao.conferir(pasta), {"financeiro.db": "ok"})
            self.assertFalse((pasta / "files").exists())                     # mídia não entra
            copia = sqlite3.connect(pasta / "financeiro.db")
            self.assertEqual(copia.execute("SELECT COUNT(*) FROM clientes").fetchone()[0], 50)
            copia.close()
            with open(pasta / "financeiro.db", "ab") as f:
                f.write(b"adulterado")
            self.assertEqual(operacao.conferir(pasta)["financeiro.db"], "sha256 diferente do manifesto")


    def test_midia_incremental_nunca_apaga_e_detecta_adulteracao(self):
        with tempfile.TemporaryDirectory() as d:
            dados, espelho = Path(d) / "dados", Path(d) / "espelho"
            (dados / "files" / "sub").mkdir(parents=True)
            (dados / "files" / "video.mp4").write_bytes(b"v" * 500)
            (dados / "files" / "sub" / "foto.png").write_bytes(b"p" * 40)
            (dados / "files" / "pela-metade.mp4.part").write_bytes(b"?")            # envio em andamento: fica fora
            r = operacao.backup_midia(espelho, dados=dados)
            self.assertEqual((r["copiados"], r["iguais"], r["total"]), (2, 0, 2))
            self.assertFalse((espelho / "files" / "pela-metade.mp4.part").exists())
            self.assertEqual(operacao.backup_midia(espelho, dados=dados)["copiados"], 0)    # nada novo: nada copiado
            (dados / "files" / "video.mp4").unlink()                                 # apagado no app...
            (dados / "files" / "novo.mp4").write_bytes(b"n" * 10)
            r = operacao.backup_midia(espelho, dados=dados)
            self.assertEqual((r["copiados"], r["total"]), (1, 3))
            self.assertTrue((espelho / "files" / "video.mp4").is_file())             # ...continua no espelho
            self.assertEqual(operacao.conferir_midia(espelho), {"ok": 3, "problemas": {}})
            (espelho / "files" / "sub" / "foto.png").write_bytes(b"adulterado")
            self.assertEqual(operacao.conferir_midia(espelho)["problemas"], {"sub/foto.png": "sha256 diferente do manifesto"})


if __name__ == "__main__":
    unittest.main()
