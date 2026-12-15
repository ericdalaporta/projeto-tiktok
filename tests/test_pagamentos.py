"""Asaas (desligado por padrão): webhooks simulados repetidos, atrasados, inválidos e fora de ordem; o plano só é
liberado por evento do servidor, uma vez por cobrança. Nenhuma chamada sai do computador."""
import asyncio
import json
import os
from unittest.mock import patch

import httpx

from tests import test_area_cliente
from tests.test_area_cliente import Base

import financeiro
import pagamentos
import planos

TOKEN = "token-de-teste-do-webhook-123"


def evento(eid, tipo, cob="pay_1", valor="59.90", ref=None):
    pag = {"id": cob, "value": valor}
    if ref:
        pag["externalReference"] = ref
    return {"id": eid, "event": tipo, "payment": pag}


class Webhook(Base):
    def setUp(self):
        super().setUp()
        self.env = patch.dict(os.environ, {"ASAAS_WEBHOOK_TOKEN": TOKEN})
        self.env.start()
        self.cid = financeiro.criar_cliente("Cliente pagante", simulado=False)["id"]
        with financeiro.transacao() as con:
            con.execute("INSERT INTO cobrancas (id, provedor, cliente, plano, valor_centavos, forma, referencia, estado, "
                        "criado, atualizado) VALUES ('pay_1', 'asaas', ?, 'essencial', 5990, 'pix', 'ref-1', "
                        "'pendente', 1, 1)", (self.cid,))

    def tearDown(self):
        self.env.stop()
        super().tearDown()

    def post(self, corpo, token=TOKEN):
        h = {"asaas-access-token": token} if token is not None else {}
        return self.c.post("/api/pagamentos/asaas/webhook", content=json.dumps(corpo), headers=h)

    def resumo(self):
        return financeiro.resumo_cliente(self.cid)

    def cobranca(self):
        return financeiro._ler("SELECT * FROM cobrancas WHERE id = 'pay_1'")[0]

    def test_token_ausente_ou_errado_nunca_muda_nada(self):
        self.assertEqual(self.post(evento("e1", "PAYMENT_RECEIVED"), token=None).status_code, 401)
        self.assertEqual(self.post(evento("e1", "PAYMENT_RECEIVED"), token="errado").status_code, 401)
        self.assertEqual(self.cobranca()["estado"], "pendente")
        self.assertEqual(financeiro._ler("SELECT * FROM eventos_pagamento"), [])

    def test_sem_token_configurado_o_webhook_nao_existe(self):
        with patch.dict(os.environ, {"ASAAS_WEBHOOK_TOKEN": ""}):
            self.assertEqual(self.post(evento("e1", "PAYMENT_RECEIVED")).status_code, 404)

    def test_corpo_invalido(self):
        r = self.c.post("/api/pagamentos/asaas/webhook", content="{x", headers={"asaas-access-token": TOKEN})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.post({"event": "PAYMENT_RECEIVED"}).status_code, 400)       # sem id
        self.assertEqual(self.post([1, 2]).status_code, 400)

    def test_pago_libera_uma_vez_mesmo_com_evento_repetido_e_confirmed_mais_received(self):
        r = self.post(evento("e1", "PAYMENT_CONFIRMED", ref="ref-1"))
        self.assertEqual(r.json()["resultado"], "plano_liberado")
        self.assertEqual(self.post(evento("e1", "PAYMENT_CONFIRMED")).json()["resultado"], "repetido")
        self.assertEqual(self.post(evento("e2", "PAYMENT_RECEIVED")).json()["resultado"], "ja_paga")
        pags = financeiro._ler("SELECT * FROM pagamentos WHERE cliente = ?", (self.cid,))
        self.assertEqual(len(pags), 1)
        self.assertEqual((pags[0]["simulado"], pags[0]["estado"]), (0, "confirmado"))
        self.assertEqual(self.resumo()["videos_total"], planos.plano("essencial")["videos_mes"])

    def test_vencimento_atrasado_depois_de_pago_nao_desfaz(self):
        self.post(evento("e1", "PAYMENT_RECEIVED"))
        self.assertEqual(self.post(evento("e0", "PAYMENT_OVERDUE")).json()["resultado"], "ignorado_paga")
        self.assertEqual(self.cobranca()["estado"], "paga")

    def test_estorno_encerra_o_periodo_e_nada_volta(self):
        self.post(evento("e1", "PAYMENT_RECEIVED"))
        self.assertGreater(self.resumo()["videos_restantes"], 0)
        self.assertEqual(self.post(evento("e2", "PAYMENT_REFUNDED")).json()["resultado"], "estornada")
        self.assertEqual(self.resumo()["videos_restantes"], 0)                 # sem período ativo
        self.assertEqual(self.post(evento("e3", "PAYMENT_RECEIVED")).json()["resultado"], "ignorado_estornada")
        self.assertEqual(len(financeiro._ler("SELECT * FROM pagamentos WHERE cliente = ?", (self.cid,))), 1)

    def test_fora_de_ordem_estorno_antes_do_pagamento_nunca_libera(self):
        self.assertEqual(self.post(evento("e9", "PAYMENT_DELETED")).json()["resultado"], "removida")
        self.assertEqual(self.post(evento("e1", "PAYMENT_RECEIVED")).json()["resultado"], "ignorado_removida")
        self.assertEqual(self.resumo()["videos_total"], 0)

    def test_valor_ou_referencia_divergente_nao_libera(self):
        self.assertEqual(self.post(evento("e1", "PAYMENT_RECEIVED", ref="outra")).json()["resultado"],
                         "referencia_divergente")
        self.assertEqual(self.post(evento("e2", "PAYMENT_RECEIVED", valor="1.00")).json()["resultado"],
                         "valor_divergente")
        self.assertEqual(self.resumo()["videos_total"], 0)

    def test_cobranca_desconhecida_fica_registrada_sem_efeito(self):
        r = self.post(evento("e1", "PAYMENT_RECEIVED", cob="pay_x"))
        self.assertEqual((r.status_code, r.json()["resultado"]), (200, "cobranca_desconhecida"))

    def test_navegador_nao_libera_plano(self):
        # nenhuma rota do cliente aceita "paguei": só o pagamento simulado da demonstração existe na área do cliente
        r = self.cliente("POST", "/api/pagamentos/asaas/webhook", json=evento("e1", "PAYMENT_RECEIVED"))
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.resumo()["videos_total"], 0)


class Adaptador(Base):
    def test_corpo_da_cobranca_usa_o_preco_do_servidor(self):
        c = pagamentos.corpo_cobranca("cus_1", planos.plano("pro"), "pix", "ref-9", "2026-12-20")
        self.assertEqual((c["billingType"], c["value"], c["externalReference"]), ("PIX", 99.9, "ref-9"))
        with self.assertRaises(financeiro.Recusa):
            pagamentos.corpo_cobranca("cus_1", planos.plano("pro"), "bitcoin", "r", "2026-12-20")

    def test_producao_sem_trava_aberta_recusa_e_sandbox_grava_pendente(self):
        cid = financeiro.criar_cliente("Cliente", simulado=False)["id"]
        with patch.dict(os.environ, {"ASAAS_AMBIENTE": "producao", "ASAAS_API_KEY": "x", "PAGAMENTOS_REAIS": ""}):
            with self.assertRaises(financeiro.Recusa) as ctx:
                asyncio.run(pagamentos.criar_cobranca(cid, "essencial", "pix", "cus_1", "2026-12-20"))
            self.assertEqual(ctx.exception.status, 403)
        enviados = []

        def responder(req: httpx.Request):
            enviados.append(req)
            return httpx.Response(200, json={"id": "pay_sandbox_1", "invoiceUrl": "https://sandbox/fatura"})
        # o transporte é simulado (MockTransport): a rede de proteção da suíte sai só neste bloco
        with patch.dict(os.environ, {"ASAAS_AMBIENTE": "sandbox", "ASAAS_API_KEY": "chave-sandbox"}), \
                patch.object(httpx.AsyncClient, "send", test_area_cliente._envio[0]):
            r = asyncio.run(pagamentos.criar_cobranca(cid, "essencial", "pix", "cus_1", "2026-12-20",
                                                      transporte=httpx.MockTransport(responder)))
        self.assertEqual(str(enviados[0].url), "https://api-sandbox.asaas.com/v3/payments")
        self.assertEqual(enviados[0].headers["access_token"], "chave-sandbox")
        self.assertEqual(json.loads(enviados[0].content)["value"], 79.99)
        self.assertEqual(r["estado"], "pendente")
        self.assertEqual(financeiro._ler("SELECT estado FROM cobrancas WHERE id = 'pay_sandbox_1'")[0]["estado"],
                         "pendente")
        self.assertEqual(financeiro.resumo_cliente(cid)["videos_total"], 0)    # criar cobrança não libera nada

    def test_configuracao_so_mostra_presenca(self):
        with patch.dict(os.environ, {"ASAAS_API_KEY": "segredo-nao-mostrar", "ASAAS_AMBIENTE": "x"}):
            cfg = pagamentos.configuracao()
        self.assertEqual(cfg["ambiente"], "sandbox")
        self.assertTrue(cfg["chave_presente"])
        self.assertNotIn("segredo-nao-mostrar", json.dumps(cfg))
        self.assertFalse(cfg["reais_liberados"])
