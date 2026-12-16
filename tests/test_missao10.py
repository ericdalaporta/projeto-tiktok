"""Missão 10: biblioteca com abas (rascunhos renomear/duplicar), planejamento de publicações, metadados do post,
chamada da narração sem carrinho, Produtos em alta e importação por link (segura, sem rede real nos testes).

Nada aqui gera vídeo, usa a franquia, reserva gasto ou chama provedor (os geradores ficam bloqueados pela Base)."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from tests.test_area_cliente import LOCAL, Base, png

import app as aplicativo
import criador
import financeiro
import rascunhos


class Comum(Base):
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


class RascunhosRenomearDuplicar(Comum):
    def criar(self, **dados) -> dict:
        r = self.c.post("/api/c/rascunhos", json={"etapa": 1, "dados": {"mode": "pov_review", "nome": "Garrafa", **dados}})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_renomear_muda_so_o_titulo_e_o_salvamento_automatico_nao_apaga(self):
        antes = self.estado_financeiro()
        item = self.criar(foto=self.enviar())
        r = self.c.patch(f"/api/c/rascunhos/{item['id']}", json={"titulo": "  Garrafa   para o Natal "})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["titulo"], "Garrafa para o Natal")
        aberto = self.c.get(f"/api/c/rascunhos/{item['id']}").json()
        self.assertEqual(aberto["dados"]["nome"], "Garrafa")             # o nome do produto (vai para o vídeo) não muda
        # o salvamento automático da criação manda só as escolhas: o título continua
        r = self.c.put(f"/api/c/rascunhos/{item['id']}", json={"etapa": 2, "dados": {**aberto["dados"], "titulo": "outro"}})
        self.assertEqual(r.json()["titulo"], "Garrafa para o Natal")
        self.assertEqual(self.c.get("/api/c/rascunhos").json()["rascunhos"][0]["titulo"], "Garrafa para o Natal")
        self.assertEqual(self.c.patch(f"/api/c/rascunhos/{item['id']}", json={"titulo": "   "}).status_code, 400)
        longo = self.c.patch(f"/api/c/rascunhos/{item['id']}", json={"titulo": "x" * 300}).json()["titulo"]
        self.assertEqual(len(longo), rascunhos.TITULO_MAX)
        self.assertEqual(self.estado_financeiro(), antes)

    def test_duplicar_cria_copia_independente_sem_franquia(self):
        antes = self.estado_financeiro()
        foto = self.enviar()
        item = self.criar(foto=foto)
        r = self.c.post(f"/api/c/rascunhos/{item['id']}/duplicar")
        self.assertEqual(r.status_code, 200, r.text)
        copia = r.json()
        self.assertNotEqual(copia["id"], item["id"])
        self.assertEqual((copia["titulo"], copia["etapa"], copia["modo"], copia["foto"]), ("Garrafa (cópia)", 1, "pov_review", foto))
        # editar a cópia não mexe no original
        self.c.put(f"/api/c/rascunhos/{copia['id']}", json={"etapa": 0, "dados": {"mode": "moda", "nome": "Outro"}})
        original = self.c.get(f"/api/c/rascunhos/{item['id']}").json()
        self.assertEqual((original["dados"]["mode"], original["dados"]["nome"], original["etapa"]), ("pov_review", "Garrafa", 1))
        self.assertEqual(len(self.c.get("/api/c/rascunhos").json()["rascunhos"]), 2)
        self.assertEqual(self.estado_financeiro(), antes)

    def test_duplicar_respeita_o_limite_e_o_dono(self):
        item = self.criar()
        o = self.outro()
        self.assertEqual(o.post(f"/api/c/rascunhos/{item['id']}/duplicar").status_code, 404)
        self.assertEqual(o.patch(f"/api/c/rascunhos/{item['id']}", json={"titulo": "meu"}).status_code, 404)
        self.assertEqual(self.c.get(f"/api/c/rascunhos/{item['id']}").json()["titulo"], "")
        with patch.object(rascunhos, "MAX_POR_CLIENTE", 1):
            self.assertEqual(self.c.post(f"/api/c/rascunhos/{item['id']}/duplicar").status_code, 409)

    def test_copia_de_copia_nao_passa_do_tamanho(self):
        item = self.criar(nome="n" * 80)
        a = self.c.post(f"/api/c/rascunhos/{item['id']}/duplicar").json()
        b = self.c.post(f"/api/c/rascunhos/{a['id']}/duplicar").json()
        self.assertTrue(b["titulo"].endswith("(cópia)"))
        self.assertLessEqual(len(b["titulo"]), rascunhos.TITULO_MAX)


if __name__ == "__main__":
    unittest.main()
