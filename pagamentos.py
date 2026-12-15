"""Pagamentos reais pelo Asaas: contrato do adaptador, DESLIGADO por padrão. Nenhuma cobrança real sai daqui sem
PAGAMENTOS_REAIS=1 e ambiente de produção; nenhum plano é liberado por algo que o navegador diga.

O que já existe (e é testado com webhooks simulados):
  - o corpo da cobrança (Pix, boleto ou cartão) e a criação dela na API do Asaas (sandbox por padrão; produção só com
    a trava aberta), com a referência externa que liga a cobrança ao cliente e ao plano;
  - o webhook: valida o cabeçalho `asaas-access-token` (o token que NÓS definimos no painel; nunca a chave da API),
    guarda o evento pelo `id` antes de processar (o Asaas entrega "pelo menos uma vez": o mesmo evento pode chegar de
    novo) e processa numa transação;
  - a máquina de estados da cobrança, que aceita eventos repetidos, atrasados e fora de ordem:
        pendente → vencida → paga → (estornada | contestada)   e   pendente → removida
    só PAYMENT_CONFIRMED / PAYMENT_RECEIVED liberam o plano (uma vez por cobrança, mesmo que os dois cheguem);
    estorno ou contestação encerram o período daquele pagamento; nada volta de um estado final;
    valor diferente do cobrado não libera nada (fica registrado para conferência).

Fontes (2026-12-15): https://docs.asaas.com/docs/sobre-os-webhooks, https://docs.asaas.com/docs/webhook-para-cobrancas,
https://docs.asaas.com/docs/como-implementar-idempotencia-em-webhooks, https://docs.asaas.com/docs/sandbox.
Ainda a conferir na conta real: o nome do cabeçalho da chave da API (usado aqui: `access_token`) e os campos exatos do
cliente; a criação do cliente no Asaas (CPF/CNPJ) depende do cadastro de clientes, que ainda não existe.
"""
from __future__ import annotations

import hmac
import json
import os
import time
import uuid
from typing import Optional

import httpx
from fastapi import APIRouter, Request

import financeiro
import planos
from common import error

router = APIRouter()
PROVEDOR = "asaas"
AMBIENTES = {"sandbox": "https://api-sandbox.asaas.com/v3", "producao": "https://api.asaas.com/v3"}
FORMAS = {"pix": "PIX", "boleto": "BOLETO", "cartao": "CREDIT_CARD"}
PAGO = ("PAYMENT_CONFIRMED", "PAYMENT_RECEIVED")
FINAIS = {"PAYMENT_REFUNDED": "estornada", "PAYMENT_CHARGEBACK_REQUESTED": "contestada",
          "PAYMENT_DELETED": "removida"}
TERMINAIS = {"estornada", "contestada", "removida"}


def configuracao() -> dict:
    """Só presença (nunca o valor) das credenciais e se cobranças reais estão liberadas."""
    amb = os.environ.get("ASAAS_AMBIENTE", "sandbox")
    amb = amb if amb in AMBIENTES else "sandbox"
    return {"ambiente": amb, "base": AMBIENTES[amb], "chave_presente": bool(os.environ.get("ASAAS_API_KEY")),
            "token_webhook_presente": bool(os.environ.get("ASAAS_WEBHOOK_TOKEN")),
            "reais_liberados": amb == "producao" and os.environ.get("PAGAMENTOS_REAIS") == "1"}


def corpo_cobranca(cliente_asaas: str, plano: dict, forma: str, referencia: str, vencimento: str) -> dict:
    """O pedido de cobrança de UM período do plano. `referencia` (externalReference) é o que o webhook usa para achar
    a cobrança; o valor vem SEMPRE do plano no servidor."""
    if forma not in FORMAS:
        raise financeiro.Recusa(400, "Forma de pagamento inválida.")
    return {"customer": cliente_asaas, "billingType": FORMAS[forma], "value": float(plano["preco_centavos"]) / 100,
            "dueDate": vencimento, "externalReference": referencia,
            "description": f"Plano {plano['nome']} — {plano['videos_mes']} vídeos por 30 dias"}


async def criar_cobranca(cid: str, plano_id: str, forma: str, cliente_asaas: str, vencimento: str,
                         transporte: Optional[httpx.AsyncBaseTransport] = None, agora: Optional[float] = None) -> dict:
    """Cria a cobrança no Asaas e grava `cobrancas` (estado pendente). Produção só com PAGAMENTOS_REAIS=1."""
    cfg = configuracao()
    if cfg["ambiente"] == "producao" and not cfg["reais_liberados"]:
        raise financeiro.Recusa(403, "Cobranças reais estão desligadas (PAGAMENTOS_REAIS).")
    if not cfg["chave_presente"]:
        raise financeiro.Recusa(503, "Pagamento indisponível: o servidor não tem a chave do Asaas.")
    plano = planos.plano(plano_id)
    if not plano or not financeiro.cliente(cid):
        raise financeiro.Recusa(404, "Plano ou cliente não encontrado.")
    referencia = f"cenara:{cid}:{plano_id}:{uuid.uuid4().hex[:12]}"
    corpo = corpo_cobranca(cliente_asaas, plano, forma, referencia, vencimento)
    async with httpx.AsyncClient(base_url=cfg["base"], timeout=20, transport=transporte, follow_redirects=False) as c:
        r = await c.post("/payments", json=corpo, headers={"access_token": os.environ["ASAAS_API_KEY"]})
    if r.status_code >= 400:
        raise financeiro.Recusa(502, "O provedor de pagamento recusou a cobrança. Tente de novo em instantes.")
    dados = r.json()
    agora_i = int(agora if agora is not None else time.time())
    with financeiro.transacao() as con:
        con.execute("INSERT INTO cobrancas (id, provedor, cliente, plano, valor_centavos, forma, referencia, estado, "
                    "criado, atualizado) VALUES (?, ?, ?, ?, ?, ?, ?, 'pendente', ?, ?)",
                    (str(dados["id"]), PROVEDOR, cid, plano_id, int(plano["preco_centavos"]), forma, referencia,
                     agora_i, agora_i))
    return {"id": dados["id"], "referencia": referencia, "estado": "pendente",
            "pix": dados.get("invoiceUrl") or ""}


def processar_evento(evento: dict, agora: Optional[float] = None) -> dict:
    """Um evento do webhook, numa transação: grava o `id` (repetido = nada a fazer) e aplica a transição. Devolve o
    resultado (que também fica guardado no evento)."""
    eid = str(evento.get("id") or "").strip()
    tipo = str(evento.get("event") or "").strip()
    pag = evento.get("payment") or {}
    cob_id = str(pag.get("id") or "").strip()
    if not eid or not tipo or not cob_id:
        raise financeiro.Recusa(400, "evento sem id, tipo ou cobrança")
    agora_i = int(agora if agora is not None else time.time())
    with financeiro.transacao() as con:
        if con.execute("SELECT 1 FROM eventos_pagamento WHERE id = ?", (eid,)).fetchone():
            return {"resultado": "repetido"}
        resultado = _aplicar(con, tipo, cob_id, pag, agora_i)
        con.execute("INSERT INTO eventos_pagamento (id, provedor, evento, cobranca, resultado, recebido) "
                    "VALUES (?, ?, ?, ?, ?, ?)", (eid, PROVEDOR, tipo, cob_id, resultado, agora_i))
    return {"resultado": resultado}


def _aplicar(con, tipo: str, cob_id: str, pag: dict, agora: int) -> str:
    cob = con.execute("SELECT * FROM cobrancas WHERE id = ? AND provedor = ?", (cob_id, PROVEDOR)).fetchone()
    if not cob:
        return "cobranca_desconhecida"
    if pag.get("externalReference") and pag["externalReference"] != cob["referencia"]:
        return "referencia_divergente"
    estado = cob["estado"]

    def mudar(novo: str, **extra) -> None:
        sets = ", ".join(["estado = ?", "atualizado = ?"] + [f"{k} = ?" for k in extra])
        con.execute(f"UPDATE cobrancas SET {sets} WHERE id = ?", (novo, agora, *extra.values(), cob_id))

    if tipo in PAGO:
        if estado in TERMINAIS:
            return f"ignorado_{estado}"                       # estorno chegou antes: não libera depois
        if estado == "paga":
            return "ja_paga"                                  # CONFIRMED e RECEIVED da mesma cobrança: uma vez só
        try:
            valor = round(float(pag.get("value")) * 100)
        except (TypeError, ValueError):
            valor = -1
        if valor != cob["valor_centavos"]:
            mudar("valor_divergente")
            return "valor_divergente"
        plano = planos.plano(cob["plano"])
        if not plano:
            return "plano_inexistente"
        p = financeiro.registrar_pagamento(con, cob["cliente"], plano, f"{PROVEDOR}:{cob_id}", simulado=False,
                                           estado="confirmado", agora=agora, valor_centavos=valor)
        mudar("paga", pagamento=p["id"])
        return "plano_liberado"
    if tipo in FINAIS:
        if estado in TERMINAIS:
            return f"ignorado_{estado}"
        novo = FINAIS[tipo]
        if cob["pagamento"]:
            financeiro.encerrar_periodo(con, cob["pagamento"], novo, agora)
        mudar(novo)
        return novo
    if tipo == "PAYMENT_OVERDUE":
        if estado == "pendente":
            mudar("vencida")
            return "vencida"
        return f"ignorado_{estado}"                           # vencimento atrasado depois de pago: nada muda
    return "ignorado_evento"                                  # eventos que não mudam o plano (criada, atualizada…)


@router.post("/api/pagamentos/asaas/webhook")
async def webhook(request: Request):
    """Sem token configurado, o webhook não existe (404). Token errado: 401. Corpo inválido: 400 (o Asaas tenta de
    novo; um evento malformado nunca muda nada). Evento guardado: 200, inclusive repetido e desconhecido."""
    esperado = os.environ.get("ASAAS_WEBHOOK_TOKEN", "")
    if not esperado:
        return error(404, "Não encontrado.")
    recebido = request.headers.get("asaas-access-token", "")
    if not hmac.compare_digest(recebido.encode(), esperado.encode()):
        return error(401, "Token do webhook inválido.")
    try:
        evento = json.loads(await request.body())
    except ValueError:
        return error(400, "JSON inválido.")
    if not isinstance(evento, dict):
        return error(400, "JSON inválido.")
    try:
        return processar_evento(evento)
    except financeiro.Recusa as exc:
        return error(exc.status, exc.mensagem)
