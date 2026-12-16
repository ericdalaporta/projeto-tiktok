"""Rascunhos da criação (Missão 8): guardar/abrir/editar/apagar não é pedido de produção — não usa franquia, não
reserva gasto, não chama provedor (os geradores estão bloqueados pela Base) e cada rascunho só é visto pelo dono."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from tests.test_area_cliente import LOCAL, Base, png

import app as aplicativo
import criador
import financeiro
import rascunhos


class Rascunhos(Base):
    def setUp(self):
        super().setUp()
        self.conta = self.preparar()

    def enviar(self, c=None) -> str:
        r = (c or self.c).post("/api/c/envio", files={"file": ("p.png", png(), "image/png")})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["url"]

    def outro(self) -> TestClient:
        o = TestClient(aplicativo.app, client=LOCAL, base_url="http://127.0.0.1")
        o.__enter__()
        self.addCleanup(o.__exit__, None, None, None)
        self.assertEqual(o.get("/api/c/conta").status_code, 200)       # outro navegador = outro cliente
        return o

    def estado_financeiro(self) -> tuple:
        cid = self.c.cookies.get("tss_cliente")
        r = financeiro.resumo_cliente(cid)
        return (r["videos_restantes"], r["videos_usados"], r["videos_em_producao"],
                len(financeiro._ler("SELECT id FROM pedidos")), len(financeiro._ler("SELECT id FROM gastos")),
                len(financeiro._ler("SELECT id FROM cobrancas")), len(criador._running), len(criador._meus()))

    def test_guardar_abrir_editar_apagar_sem_tocar_na_franquia_nem_no_gasto(self):
        antes = self.estado_financeiro()
        foto = self.enviar()
        r = self.c.post("/api/c/rascunhos", json={"etapa": 1, "dados": {
            "mode": "moda", "foto": foto, "nome": "Vestido", "estilo_moda": "lookbook", "texto_tela": "Confira no carrinho",
            "autorizacao_pessoa": True, "campo_estranho": "x", "estilo_legenda": "nao-existe"}})
        self.assertEqual(r.status_code, 200, r.text)
        item = r.json()
        d = item["dados"]
        self.assertEqual((item["etapa"], d["mode"], d["foto"], d["estilo_moda"]), (1, "moda", foto, "lookbook"))
        self.assertEqual(d["pessoa_moda"], "")                              # sem escolha: continua sem escolha
        self.assertFalse(d["autorizacao_pessoa"])                        # autorização nunca fica guardada
        self.assertNotIn("campo_estranho", d)
        self.assertEqual(d["estilo_legenda"], "padrao")
        lista = self.c.get("/api/c/rascunhos").json()["rascunhos"]
        self.assertEqual([x["id"] for x in lista], [item["id"]])
        self.assertNotIn("dados", lista[0])
        r = self.c.put(f"/api/c/rascunhos/{item['id']}", json={"etapa": 2, "dados": {**d, "nome": "Vestido midi"}})
        self.assertEqual((r.status_code, r.json()["dados"]["nome"], r.json()["etapa"]), (200, "Vestido midi", 2))
        self.assertEqual(self.c.get(f"/api/c/rascunhos/{item['id']}").json()["dados"]["nome"], "Vestido midi")
        self.assertEqual(self.c.delete(f"/api/c/rascunhos/{item['id']}").status_code, 200)
        self.assertEqual(self.c.get(f"/api/c/rascunhos/{item['id']}").status_code, 404)
        self.assertEqual(self.estado_financeiro(), antes)                # nada de franquia, pedido, gasto ou cobrança
        self.assertEqual(self.c.get("/api/c/conta").json()["conta"]["videos_restantes"], self.conta["videos_restantes"])

    def test_outro_cliente_nao_ve_nao_edita_nao_apaga_e_nao_usa_as_fotos(self):
        foto = self.enviar()
        rid = self.c.post("/api/c/rascunhos", json={"dados": {"mode": "pov_review", "foto": foto}}).json()["id"]
        o = self.outro()
        self.assertEqual(o.get("/api/c/rascunhos").json()["rascunhos"], [])
        self.assertEqual(o.get(f"/api/c/rascunhos/{rid}").status_code, 404)
        self.assertEqual(o.put(f"/api/c/rascunhos/{rid}", json={"dados": {}}).status_code, 404)
        self.assertEqual(o.delete(f"/api/c/rascunhos/{rid}").status_code, 404)
        r = o.post("/api/c/rascunhos", json={"dados": {"mode": "pov_review", "foto": foto}})
        self.assertEqual(r.status_code, 400)                             # a foto é do primeiro cliente
        self.assertEqual(self.c.get(f"/api/c/rascunhos/{rid}").status_code, 200)

    def test_foto_inexistente_ou_que_nao_e_imagem_e_recusada(self):
        for url in ("/files/" + "0" * 32 + ".png", "https://exemplo.com/a.png", "../financeiro.db"):
            r = self.c.post("/api/c/rascunhos", json={"dados": {"foto": url}})
            self.assertEqual(r.status_code, 400, url)
        self.assertEqual(self.c.post("/api/c/rascunhos", json={"dados": "texto"}).status_code, 400)

    def test_sem_sessao_nao_ha_rascunho(self):
        o = TestClient(aplicativo.app, client=LOCAL, base_url="http://127.0.0.1")
        with o:
            self.assertEqual(o.get("/api/c/rascunhos").status_code, 401)

    def test_limite_por_cliente(self):
        with patch.object(rascunhos, "MAX_POR_CLIENTE", 2):
            for _ in range(2):
                self.assertEqual(self.c.post("/api/c/rascunhos", json={"dados": {}}).status_code, 200)
            self.assertEqual(self.c.post("/api/c/rascunhos", json={"dados": {}}).status_code, 409)

    def test_conta_nao_expoe_o_id_da_sessao(self):
        cid = self.c.cookies.get("tss_cliente")
        conta = self.c.get("/api/c/conta")
        self.assertNotIn(cid, conta.text)
        ref = conta.json()["conta"]["cliente"]["ref"]
        self.assertNotEqual(ref, self.outro().get("/api/c/conta").json()["conta"]["cliente"]["ref"])


if __name__ == "__main__":
    unittest.main()
