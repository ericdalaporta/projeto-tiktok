"""Bases comerciais: cookie de administrador com validade assinada e teto diário de créditos de demonstração para
contas anônimas. Sem rede."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("TSS_WEB", "1")
os.environ.setdefault("COTACAO_USD_BRL", "5.40")
os.environ.setdefault("VISAO_BAIXAR", "0")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import creditos  # noqa: E402
import hospedagem  # noqa: E402

TOKEN = "um-token-de-teste-bem-longo"


class CookieDeAdministrador(unittest.TestCase):
    def setUp(self):
        self.p = patch.object(hospedagem, "ADMIN_TOKEN", TOKEN)
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_cookie_novo_vale(self):
        self.assertTrue(hospedagem.e_admin(hospedagem.selo_admin()))

    def test_cookie_vencido_nao_vale(self):
        velho = hospedagem.selo_admin(agora=time.time() - hospedagem.ADMIN_VALIDADE - 10)
        self.assertFalse(hospedagem.e_admin(velho))

    def test_validade_alterada_invalida_a_assinatura(self):
        validade, _, assinatura = hospedagem.selo_admin().partition(".")
        self.assertFalse(hospedagem.e_admin(f"{int(validade) + 3600}.{assinatura}"))

    def test_validade_longa_demais_nao_vale(self):
        self.assertFalse(hospedagem.e_admin(hospedagem.selo_admin(agora=time.time() + 30 * 24 * 3600)))

    def test_cookie_do_formato_antigo_e_lixo_nao_valem(self):
        import hashlib
        import hmac
        antigo = hmac.new(TOKEN.encode(), b"tss-admin-v1", hashlib.sha256).hexdigest()
        for c in (antigo, "", ".", "123.", "abc.def"):
            self.assertFalse(hospedagem.e_admin(c), c)

    def test_trocar_o_token_invalida_todos(self):
        selo = hospedagem.selo_admin()
        with patch.object(hospedagem, "ADMIN_TOKEN", TOKEN + "-novo"):
            self.assertFalse(hospedagem.e_admin(selo))

    def test_sem_token_ninguem_e_admin(self):
        with patch.object(hospedagem, "ADMIN_TOKEN", ""):
            self.assertEqual(hospedagem.selo_admin(), "")
            self.assertFalse(hospedagem.e_admin(""))


class CreditosDeDemonstracao(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())
        self.patches = [patch.object(creditos, "_arquivo", return_value=self.pasta / "creditos.jsonl"),
                        patch.object(creditos, "_saldos", {}), patch.object(creditos, "_reservas", {}),
                        patch.object(creditos, "_iniciais_dia", {}), patch.object(creditos, "_carregado", False)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()

    def test_teto_do_dia(self):
        with patch.object(creditos, "INICIAIS", 100), patch.object(creditos, "INICIAIS_POR_DIA", 2):
            saldos = [creditos.saldo("a" * 32)["saldo"], creditos.saldo("b" * 32)["saldo"], creditos.saldo("c" * 32)["saldo"]]
        self.assertEqual(saldos, [100, 100, 0])

    def test_teto_sobrevive_a_reinicio(self):
        with patch.object(creditos, "INICIAIS", 100), patch.object(creditos, "INICIAIS_POR_DIA", 1):
            creditos.saldo("a" * 32)
            creditos._saldos.clear()
            creditos._iniciais_dia.clear()
            creditos._carregado = False                       # como se o servidor tivesse reiniciado
            self.assertEqual(creditos.saldo("b" * 32)["saldo"], 0)
            self.assertEqual(creditos.saldo("a" * 32)["saldo"], 100)

    def test_sem_creditos_iniciais_nao_escreve_uma_linha_por_visitante(self):
        with patch.object(creditos, "INICIAIS", 0):
            for k in range(5):
                creditos.saldo(f"{k:032x}")
        self.assertFalse((self.pasta / "creditos.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
