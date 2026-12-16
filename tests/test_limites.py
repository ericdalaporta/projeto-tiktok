"""Limite de requisições (Missão 8): janela deslizante por cliente e por endereço, configurável pelo ambiente, que
nunca confia em cabeçalho de encaminhamento e que recusa ANTES de gravar ou produzir qualquer coisa."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from tests.test_area_cliente import LOCAL, Base, png

import app as aplicativo
import financeiro
import limites


def req(ip="203.0.113.7"):
    return SimpleNamespace(client=SimpleNamespace(host=ip))


class Janela(unittest.TestCase):
    def setUp(self):
        limites.zerar()
        self.addCleanup(limites.zerar)

    def test_permite_n_e_recusa_o_seguinte_ate_a_janela_passar(self):
        with patch.dict(os.environ, {"LIMITE_ENVIO_CLIENTE": "3/60", "LIMITE_ENVIO_IP": "0"}):
            for i in range(3):
                limites.conferir("envio", req(), "c1", agora=1000 + i)
            with self.assertRaises(limites.Excedido) as e:
                limites.conferir("envio", req(), "c1", agora=1010)
            self.assertEqual(e.exception.espera, 50)                       # a primeira sai em 1060
            limites.conferir("envio", req(), "c2", agora=1010)              # outro cliente: conta separada
            limites.conferir("envio", req(), "c1", agora=1060)              # a janela andou

    def test_recusado_nao_conta(self):
        with patch.dict(os.environ, {"LIMITE_PRODUCAO_CLIENTE": "1/10", "LIMITE_PRODUCAO_IP": "0"}):
            limites.conferir("producao", req(), "c1", agora=0)
            for t in range(1, 9):
                with self.assertRaises(limites.Excedido):
                    limites.conferir("producao", req(), "c1", agora=t)
            limites.conferir("producao", req(), "c1", agora=10)             # insistir não prolonga a espera

    def test_trocar_de_cookie_esbarra_no_limite_do_endereco(self):
        with patch.dict(os.environ, {"LIMITE_ENVIO_CLIENTE": "100/60", "LIMITE_ENVIO_IP": "2/60"}):
            limites.conferir("envio", req(), "a", agora=0)
            limites.conferir("envio", req(), "b", agora=1)
            with self.assertRaises(limites.Excedido):
                limites.conferir("envio", req(), "c", agora=2)
            limites.conferir("envio", req("198.51.100.9"), "c", agora=2)  # outro endereço

    def test_configuracao_pelo_ambiente_e_desligar(self):
        with patch.dict(os.environ, {"LIMITE_RASCUNHO_CLIENTE": "abc", "LIMITE_RASCUNHO_IP": "0"}):
            self.assertEqual(limites.regras("rascunho"), (None, None))      # valor inválido não vira limite zero
        with patch.dict(os.environ, {"LIMITES": "0", "LIMITE_CONTA_IP": "1/60"}):
            for t in range(5):
                limites.conferir("conta", req(), agora=t)
        self.assertEqual(limites.regras("conta")[1], (30, 600))             # padrão

    def test_cookie_nao_fica_em_claro_e_memoria_e_podada(self):
        with patch.dict(os.environ, {"LIMITE_ENVIO_CLIENTE": "5/60", "LIMITE_ENVIO_IP": "0"}):
            limites.conferir("envio", req(), "segredo-do-cookie", agora=0)
            self.assertFalse(any("segredo" in k for k in limites._filas))
            with patch.object(limites, "MAX_CHAVES", 3):
                for i in range(6):
                    limites.conferir("envio", req(), f"c{i}", agora=10_000 + i)   # as antigas (vencidas) saem
            self.assertEqual(len(limites._filas), 6)                      # a de 10 mil segundos atrás saiu


class Rotas(Base):
    def test_envio_alem_do_limite_recusa_com_retry_after_sem_gravar(self):
        self.preparar()
        with patch.dict(os.environ, {"LIMITE_ENVIO_CLIENTE": "2/600"}):
            for _ in range(2):
                self.assertEqual(self.c.post("/api/c/envio", files={"file": ("p.png", png(), "image/png")}).status_code, 200)
            antes = len(financeiro._ler("SELECT url FROM envios"))
            r = self.c.post("/api/c/envio", files={"file": ("p.png", png(), "image/png")})
            self.assertEqual(r.status_code, 429)
            self.assertIn("Espere", r.json()["error"]["message"])
            self.assertGreater(int(r.headers["Retry-After"]), 0)
            self.assertEqual(len(financeiro._ler("SELECT url FROM envios")), antes)

    def test_producao_alem_do_limite_recusa_antes_de_reservar(self):
        self.preparar()
        with patch.dict(os.environ, {"LIMITE_PRODUCAO_CLIENTE": "1/600"}):
            limites.conferir("producao", SimpleNamespace(client=SimpleNamespace(host="127.0.0.1")),
                             self.c.cookies.get("tss_cliente"))
            r = self.c.post("/api/c/anuncios", json={"chave": "pedido-limite-1", "confirmado": True})
            self.assertEqual(r.status_code, 429)
            self.assertEqual(financeiro._ler("SELECT id FROM pedidos"), [])

    def test_cabecalho_de_encaminhamento_nao_muda_o_endereco(self):
        with patch.dict(os.environ, {"LIMITE_CONTA_IP": "2/600"}):
            for i in range(2):
                novo = TestClient(aplicativo.app, client=LOCAL, base_url="http://127.0.0.1")
                self.assertEqual(novo.get("/api/c/conta").status_code, 200)
            falso = TestClient(aplicativo.app, client=LOCAL, base_url="http://127.0.0.1")
            r = falso.get("/api/c/conta", headers={"X-Forwarded-For": "198.51.100.1", "X-Real-IP": "198.51.100.2"})
            self.assertEqual(r.status_code, 429)                            # o mesmo endereço de verdade
            self.assertIsNone(r.cookies.get("tss_cliente"))                 # nenhuma conta criada
            self.assertEqual(self.c.get("/api/c/conta").status_code, 429)   # sem cookie: também conta nova

    def test_rascunho_tem_limite(self):
        self.preparar()
        with patch.dict(os.environ, {"LIMITE_RASCUNHO_CLIENTE": "1/600"}):
            self.assertEqual(self.c.post("/api/c/rascunhos", json={"dados": {}, "etapa": 0}).status_code, 200)
            self.assertEqual(self.c.post("/api/c/rascunhos", json={"dados": {}, "etapa": 0}).status_code, 429)
            self.assertEqual(len(financeiro._ler("SELECT id FROM rascunhos")), 1)


if __name__ == "__main__":
    unittest.main()
