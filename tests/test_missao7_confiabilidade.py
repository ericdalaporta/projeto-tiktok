"""Missão 7, P0: fila de produção, recuperação, piloto (franquia por rodada, orçamento completo, quadro POV, embalagem,
fase 1080p, reservas órfãs, início simultâneo), aprovação por modo e resolução nativa nos pedidos. Tudo com provedores
bloqueados e dados temporários; nenhuma chamada paga."""
import asyncio
import json
import os
import unittest
from decimal import Decimal
from decimal import Decimal as D
from pathlib import Path
from unittest.mock import AsyncMock, patch

from tests.test_area_cliente import Base

import comercial
import criador
import financeiro
import geradores
import moda
import piloto
import planos
import registro
import visao
from providers import ProviderError


class FranquiaDoPiloto(Base):
    def test_rodadas_repetidas_nao_esgotam_e_a_chave_e_idempotente(self):
        cid = financeiro.criar_cliente("Piloto do laboratório", simulado=False)["id"]
        p = piloto.plano_de_teste()
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("10")))
        for rodada in range(4):                         # antes: 4 vídeos por mês; a 3ª rodada era recusada
            financeiro.conceder_videos(cid, p, 3, f"r{rodada}", "teste")
            self.assertTrue(financeiro.conceder_videos(cid, p, 3, f"r{rodada}", "teste")["repetido"])
            for k in range(3):
                financeiro.reservar_pedido(cid, f"v{rodada}{k}", f"k{rodada}{k}", financeiro.usd_micro("0.30"), False)
        r = financeiro.resumo_cliente(cid)
        self.assertEqual((r["videos_total"], r["videos_em_producao"]), (12, 12))

    def test_cliente_simulado_nao_recebe_concessao(self):
        cid = financeiro.criar_cliente("Cliente", simulado=True)["id"]
        with self.assertRaises(financeiro.Recusa):
            financeiro.conceder_videos(cid, piloto.plano_de_teste(), 2, "x", "teste")

    def test_rodada_1080p_sobe_o_teto_por_video_do_periodo(self):
        cid = financeiro.criar_cliente("Piloto do laboratório", simulado=False)["id"]
        financeiro.conceder_videos(cid, piloto.plano_de_teste(), 2, "a", "720p")
        p1080 = piloto.plano_de_teste("1080p", 1)
        financeiro.conceder_videos(cid, p1080, 1, "b", "1080p")
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("10")))
        financeiro.reservar_pedido(cid, "v1", "k1", p1080["orcamento_video_micro"], False)   # não é recusado


class OrcamentoDoPiloto(unittest.TestCase):
    def test_conta_todos_os_anuncios_inclusive_o_b_e_a_fase_2(self):
        e = piloto.estimativa()
        anuncios = [i for i in e["itens"] if i["tipo"].startswith("anúncio")]
        fase1 = sum(len(piloto.anuncios_da_rodada(m)) for m in piloto.MODOS)
        self.assertEqual(fase1, 10)                     # 4 modos × 2 modelos + 2 anúncios B nos POV
        self.assertEqual(len(anuncios), fase1 + len(piloto.CANDIDATOS_1080P))
        self.assertEqual(e["anuncios"], len(anuncios))
        com_quadro = [i for i in anuncios if "quadro" in i["tipo"]]
        self.assertEqual(len(com_quadro), len(piloto.POV_COM_QUADRO))
        a = next(i for i in anuncios if i["id"].startswith("pov_review:") and i["id"].endswith(":A")
                 and piloto.MODELO_DO_QUADRO in i["id"])
        for b in com_quadro:                            # o B custa o vídeo E os quadros (antes: só os quadros)
            self.assertGreater(Decimal(b["usd"]), Decimal(a["usd"]))
        self.assertLessEqual(Decimal(e["esperado_usd"]), Decimal(e["total_usd"]))
        self.assertEqual(Decimal(e["teto_usd"]), (Decimal(e["total_usd"]) * piloto.FOLGA).quantize(Decimal("0.0001")))
        self.assertEqual(set(e["por_provedor_usd"]), {"fal"})   # a Runware saiu do piloto executável
        self.assertTrue(e["fora_do_piloto"])

    def test_fase_2_e_tomada_continua_nativa(self):
        for item in piloto.anuncios_da_rodada("pov_review", 2):
            p = piloto.plano_de_teste(item["resolucao"], item["cenas"])
            self.assertEqual((p["resolucao_alvo"], planos.cenas(p)), ("1080p", 1))
            self.assertTrue(planos.resolucao_ok(item["modelo"], "1080p"))
            self.assertTrue(planos.custo_previsto(p, item["modelo"])["total_usd"].is_finite())

    def test_tres_cenas_no_ltx_custariam_mais_que_uma(self):
        mid = piloto.CANDIDATOS_1080P[0][0]
        tres = planos.custo_previsto(piloto.plano_de_teste("1080p", 3), mid, narracao=False)["video_usd"]
        uma = planos.custo_previsto(piloto.plano_de_teste("1080p", 1), mid, narracao=False)["video_usd"]
        self.assertLess(uma, tres)                      # mínimo de 6 s por clipe no LTX


class Cenas(unittest.TestCase):
    def test_plano_com_cenas_fixas_e_validacao(self):
        p = planos._validar({**planos.PADRAO["essencial"], "cenas": 2})
        self.assertEqual(planos.cenas(p), 2)
        self.assertEqual(planos.cenas(planos._validar(planos.PADRAO["essencial"])), 3)
        with self.assertRaises(ValueError):
            planos._validar({**planos.PADRAO["essencial"], "cenas": 9})

    def test_mischief_em_duas_cenas_cobra_menos_segundos(self):
        mid = "tbc/mischief-1/image-to-video"
        tres = planos.custo_previsto(planos._validar(planos.PADRAO["essencial"]), mid, narracao=False)
        duas = planos.custo_previsto(planos._validar({**planos.PADRAO["essencial"], "cenas": 2}), mid, narracao=False)
        self.assertLess(duas["video_usd"], tres["video_usd"])   # 3 × 5 s cobrados contra 2 × 5 s

    def test_n_cenas_do_projeto(self):
        self.assertEqual(criador.n_cenas({"duracao": 10}), 3)
        self.assertEqual(criador.n_cenas({"duracao": 10, "n_cenas": 1}), 1)
        self.assertEqual(criador.n_cenas({"duracao": 10, "n_cenas": "x"}), 3)


class RotaDoPiloto(Base):
    def _liberar(self):
        est = piloto.estimativa()
        return [patch.object(piloto, "resumo", lambda *a, **k: {"liberado": True, "travas": [], "estimativa": est}),
                patch.object(comercial, "produzir_piloto", AsyncMock())]

    async def _prod_ok(self, plano, voz, cookies, sim=None, forcar="", opcoes=None, forcar_quadro=""):
        return {"ok": True, "motivo": "", "escolha": {"plano": {"ia_max": 3}},
                "config": {"plano": "essencial", "modelo_video": forcar, "quadro_modelo": forcar_quadro,
                           "pipeline": opcoes["pipeline"], "simulado": False},
                "orcamento_micro": financeiro.usd_micro("0.30"), "avisos": []}

    def test_embalagem_quadro_forcado_e_franquia_da_rodada(self):
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("10")))
        foto, emb = self.foto(), self.foto()
        chamadas = []

        async def prod(*a, **k):
            chamadas.append(k)
            return await self._prod_ok(*a, **k)
        ps = self._liberar() + [patch.object(comercial, "montar_producao", prod)]
        for p in ps:
            p.start()
        try:
            r = self.c.post("/api/lab/piloto/executar", json={"confirmacao": piloto.estimativa()["teto_brl"],
                                                              "foto": foto, "embalagem": emb, "modo": "pov_unboxing"})
        finally:
            for p in ps:
                p.stop()
        self.assertEqual(r.status_code, 200, r.text)
        anuncios = r.json()["anuncios"]
        self.assertEqual([(a["modelo"], a["pipeline"]) for a in anuncios],
                         [(m, "A") for m in piloto.MODELOS] + [(piloto.MODELO_DO_QUADRO, "B")])
        self.assertEqual([k["forcar_quadro"] for k in chamadas], ["", "", planos.QUADRO_POV_PADRAO])
        self.assertTrue(all(k["opcoes"]["embalagem"] == emb for k in chamadas))
        for a in anuncios:
            v = criador.carregar(a["video"])
            self.assertEqual(v["embalagem_img"], emb)
            self.assertEqual(v["piloto"]["pipeline"], a["pipeline"])
            self.assertIn(a["video"], criador._running)          # já "em produção": recuperar() não derruba
        cid = financeiro.config("piloto_cliente")
        self.assertEqual(financeiro.resumo_cliente(cid)["videos_total"], 3)
        criador._running.pop("piloto", None)

    def test_etapa_b_moda_confirmacao_propria_aprovacao_e_um_anuncio_mudo(self):
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("10")))
        chamadas = []

        async def prod(*a, **k):
            chamadas.append({**k, "voz": a[1]})
            return await self._prod_ok(*a, **k)
        ps = self._liberar() + [patch.object(comercial, "montar_producao", prod)]
        for p in ps:
            p.start()
        try:
            corpo = {"foto": self.foto(), "modo": "moda", "estilo_moda": "lookbook", "pessoa_moda": "homem"}
            # o teto do piloto principal não confirma a Etapa B
            r = self.c.post("/api/lab/piloto/executar", json={**corpo, "confirmacao": piloto.estimativa()["teto_brl"]})
            self.assertEqual(r.status_code, 402, r.text)
            ok = {**corpo, "confirmacao": piloto.estimativa_moda()["teto_brl"]}
            r = self.c.post("/api/lab/piloto/executar", json=ok)      # sem 720p aprovado: ainda não
            self.assertEqual(r.status_code, 409, r.text)
            financeiro.definir("modelos_aprovados", json.dumps({piloto.MODA_MODELO: {"modos": ["pov_review"]}}))
            r = self.c.post("/api/lab/piloto/executar", json=ok)
        finally:
            for p in ps:
                p.stop()
        self.assertEqual(r.status_code, 200, r.text)
        anuncios = r.json()["anuncios"]
        self.assertEqual([(a["modelo"], a["pipeline"]) for a in anuncios], [(piloto.MODA_MODELO, "B")])
        k = chamadas[0]
        self.assertEqual(k["forcar_quadro"], moda.QUADRO_MODELO)
        self.assertEqual(k["voz"], "")                                  # Moda: nenhuma voz
        self.assertEqual((k["opcoes"]["formato"], k["opcoes"]["narracao"], k["opcoes"]["estilo_moda"],
                          k["opcoes"]["pessoa_moda"]), ("moda", False, "lookbook", "homem"))
        v = criador.carregar(anuncios[0]["video"])
        self.assertEqual((v["piloto"]["etapa"], v["piloto"]["cenas"], v["narracao_ativa"]), ("B", 1, False))
        criador._running.pop("piloto", None)

    def test_orcamentos_separam_deposito_de_consumo(self):
        o = {x["nome"]: x for x in piloto.orcamentos()}
        self.assertEqual(len(o), 3)
        minimo, equilibrado, ampliado = o["Mínimo"], o["Equilibrado (núcleo + Moda)"], o["Ampliado"]
        self.assertLess(D(minimo["teto_usd"]), D(equilibrado["teto_usd"]))
        self.assertLess(D(equilibrado["teto_usd"]), D(ampliado["teto_usd"]))
        self.assertGreater(equilibrado["anuncios_moda"], 0)
        self.assertEqual(minimo["anuncios_moda"], 0)
        self.assertTrue(ampliado["tem_1080p"] and not equilibrado["tem_1080p"])
        for x in o.values():
            self.assertLess(D(x["esperado_usd"]), D(x["teto_usd"]))
            self.assertEqual(x["deposito_usd"], "10")                   # o depósito não é consumo
            self.assertEqual(x["deposito_cobre"], D(x["teto_usd"]) <= 10)

    def test_unboxing_sem_embalagem_recusado_antes_de_tudo(self):
        ps = self._liberar()
        for p in ps:
            p.start()
        try:
            r = self.c.post("/api/lab/piloto/executar", json={"confirmacao": piloto.estimativa()["teto_brl"],
                                                              "foto": self.foto(), "modo": "pov_unboxing"})
        finally:
            for p in ps:
                p.stop()
        self.assertEqual(r.status_code, 400)
        self.assertEqual(financeiro.painel()["pedidos"], [])

    def test_reserva_que_falha_no_meio_nao_deixa_orfa(self):
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("10")))
        real = financeiro.reservar_pedido
        n = [0]

        def reservar(*a, **k):
            n[0] += 1
            if n[0] == 2:
                raise financeiro.Recusa(503, "x", "teto mensal atingido")
            return real(*a, **k)
        ps = self._liberar() + [patch.object(comercial, "montar_producao", self._prod_ok),
                                patch.object(financeiro, "reservar_pedido", reservar)]
        for p in ps:
            p.start()
        try:
            r = self.c.post("/api/lab/piloto/executar", json={"confirmacao": piloto.estimativa()["teto_brl"],
                                                              "foto": self.foto(), "modo": "pov_review"})
        finally:
            for p in ps:
                p.stop()
        self.assertEqual(r.status_code, 503, r.text)
        pedidos = financeiro.painel()["pedidos"]
        self.assertEqual([p["estado"] for p in pedidos], ["falhou"])       # o primeiro foi desfeito na hora
        self.assertNotIn("piloto", criador._running)
        comercial.produzir_piloto.assert_not_called() if hasattr(comercial.produzir_piloto, "assert_not_called") else None

    def test_dois_inicios_simultaneos_so_um_passa(self):
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("10")))
        import laboratorio
        travado = asyncio.Event()

        async def lento(*a, **k):
            await travado.wait()
            return await self._prod_ok(*a, **k)

        async def duas():
            import httpx
            ps = self._liberar() + [patch.object(comercial, "montar_producao", lento)]
            for p in ps:
                p.start()
            try:
                t = httpx.ASGITransport(app=__import__("app").app, client=("127.0.0.1", 1))
                async with httpx.AsyncClient(transport=t, base_url="http://127.0.0.1") as c:
                    corpo = {"confirmacao": piloto.estimativa()["teto_brl"], "foto": self.foto(), "modo": "cinematico"}
                    a = asyncio.create_task(c.post("/api/lab/piloto/executar", json=corpo))
                    await asyncio.sleep(0.2)
                    b = await c.post("/api/lab/piloto/executar", json=corpo)
                    travado.set()
                    return (await a).status_code, b.status_code
            finally:
                for p in ps:
                    p.stop()
                criador._running.pop("piloto", None)
        with patch.object(financeiro, "caminho", financeiro.caminho):
            primeiro, segundo = asyncio.run(duas())
        self.assertEqual((primeiro, segundo), (200, 409))
        self.assertFalse(laboratorio._piloto_iniciando)

    def test_fase_2_exige_algum_720p_aprovado(self):
        ps = self._liberar()
        for p in ps:
            p.start()
        try:
            r = self.c.post("/api/lab/piloto/executar", json={"confirmacao": piloto.estimativa()["teto_brl"],
                                                              "foto": self.foto(), "modo": "pov_review", "fase": "2"})
        finally:
            for p in ps:
                p.stop()
        self.assertEqual(r.status_code, 409)


class AprovacaoPorModo(Base):
    def test_lista_antiga_vale_em_todos_e_a_nova_por_modo(self):
        mid = piloto.MODELOS[0]
        financeiro.definir("modelos_aprovados", json.dumps([mid]))
        self.assertIn(mid, comercial.aprovados("pov_review"))
        self.assertIn(mid, comercial.aprovados("auto"))
        financeiro.definir("modelos_aprovados", json.dumps({mid: {"modos": ["cinematico"]}}))
        self.assertIn(mid, comercial.aprovados("cinematico"))
        self.assertNotIn(mid, comercial.aprovados("pov_review"))
        self.assertNotIn(mid, comercial.aprovados("auto"))       # o Automático pode virar POV
        self.assertIn(mid, comercial.aprovados())

    def test_aprovar_exige_anuncio_real_entregue_no_modo(self):
        mid = piloto.MODELOS[1]
        r = self.c.post(f"/api/lab/modelos/{mid}/aprovar", json={"aprovado": True, "modos": ["pov_review"]})
        self.assertEqual(r.status_code, 409)
        cid = financeiro.criar_cliente("Piloto do laboratório", simulado=False)["id"]
        financeiro.definir("piloto_cliente", cid)
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("10")))
        financeiro.conceder_videos(cid, piloto.plano_de_teste(), 1, "r", "teste")
        v = criador.novo(self.foto())
        v.update(producao={"forcado": mid, "simulado": False}, formato={"chave": "pov_review"})
        criador.salvar(v)
        ped = financeiro.reservar_pedido(cid, v["id"], "k", financeiro.usd_micro("0.3"), False)
        financeiro.concluir_pedido(ped["id"])
        r = self.c.post(f"/api/lab/modelos/{mid}/aprovar", json={"aprovado": True, "modos": ["pov_review"]})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.c.post(f"/api/lab/modelos/{mid}/aprovar", json={"aprovado": True, "modos": ["cinematico"]})
        self.assertEqual(r.status_code, 409)                     # entregou em POV Review, não em Cinematográfico
        self.assertEqual(comercial.aprovacoes()[mid]["modos"], ["pov_review"])


class ResolucaoNativa(unittest.TestCase):
    def test_runware_pede_a_resolucao_do_registro(self):
        o = {"id": "prunaai:p-video@0", "parametros": registro.VIDEO["runware/prunaai:p-video@1080p"]["parametros"]}
        self.assertEqual(geradores.pedido_runware(o, "p", "data:", 5)["resolution"], "1080p")
        self.assertEqual(geradores.pedido_runware({"id": "minimax:h3@lite"}, "p", "data:", 5)["resolution"], "480p")
        rasc = {"id": "x", "parametros": registro.VIDEO["runware/prunaai:p-video@1080p-rascunho"]["parametros"]}
        self.assertEqual(geradores.pedido_runware(rasc, "p", "data:", 5)["settings"], {"draft": True})

    def test_fal_recusa_quando_o_esquema_nao_aceita_a_resolucao(self):
        o = {"id": "tbc/mischief-1/image-to-video", "provider_id": "fal", "usd": 0.01,
             "parametros": {"resolution": "720p"}, "esquema": {"campos": {"prompt": {}}}}
        with patch.object(geradores.ias, "chave_de", return_value="k"), \
                patch.object(geradores.ias, "pedido_video", return_value=({}, 5.0)), \
                patch.object(geradores.ias, "segundos_cobrados", return_value=5.0), \
                patch.object(geradores, "fal", AsyncMock()) as fal:
            with self.assertRaises(ProviderError):
                asyncio.run(geradores.video({}, o, Path(__file__), "p", "", 5, lambda: False))
            fal.assert_not_called()


class FilaDeProducao(Base):
    def test_fila_com_posicao_e_uma_vaga(self):
        ordem = []

        async def corpo(vid, pedido, cookies, preparo, espera):
            ordem.append(("inicio", vid))
            await asyncio.sleep(0.05)
            ordem.append(("fim", vid, comercial.posicao_na_fila("b") if vid == "a" else None))

        async def rodar():
            comercial._VAGAS_PRODUCAO = asyncio.Semaphore(1)
            await asyncio.gather(comercial.produzir("a", "p", {}), comercial.produzir("b", "p", {}))
        with patch.object(comercial, "_produzir", corpo), patch.object(criador, "carregar", side_effect=ProviderError("x", 404)):
            asyncio.run(rodar())
        self.assertEqual(ordem, [("inicio", "a"), ("fim", "a", 1), ("inicio", "b"), ("fim", "b", None)])
        self.assertEqual((comercial._fila, comercial._ativas), ({}, {}))
        comercial._VAGAS_PRODUCAO = asyncio.Semaphore(comercial.MAX_PRODUCOES)

    def test_contrapressao_antes_de_reservar(self):
        cid = financeiro.criar_cliente("c", simulado=True)["id"]
        self.assertIsNone(comercial.recusa_por_carga(cid))
        with patch.dict(comercial._fila, {f"v{i}": 0.0 for i in range(comercial.MAX_FILA)}):
            self.assertEqual(comercial.recusa_por_carga(cid)[0], 503)
        with patch.object(financeiro, "pedidos_em_andamento", return_value=comercial.MAX_POR_CLIENTE):
            self.assertEqual(comercial.recusa_por_carga(cid)[0], 429)

    def test_fila_cheia_nao_reserva_nada(self):
        self.preparar()
        corpo = {"formato": "cinematico", "chave": "clique-fila-1", "foto": self.foto(), "narracao": False,
                 "confirmado": True}
        with patch.dict(comercial._fila, {f"v{i}": 0.0 for i in range(comercial.MAX_FILA)}):
            r = self.cliente("POST", "/api/c/anuncios", json=corpo)
        self.assertEqual(r.status_code, 503)
        self.assertEqual(financeiro.painel()["pedidos"], [])
        self.conferir_sem_vazamento()


class FalaSemDesperdicio(unittest.TestCase):
    def test_narracao_simulada_nao_chama_reconhecimento(self):
        v = {"narracao": {"url": "/files/x.wav", "modelo": "simulacao:elevenlabs/tts/eleven-v4-turbo"},
             "roteiro": {"cenas": []}}
        with patch.object(visao, "tempos_das_palavras", side_effect=AssertionError("não devia rodar")):
            self.assertIsNone(asyncio.run(criador.tempos_da_narracao(v)))

    def test_sem_download_quando_proibido_e_sem_modelo(self):
        with patch.dict(os.environ, {"VISAO_BAIXAR": "0"}), patch.object(visao, "whisper_presente", return_value=False), \
                patch.object(visao, "importa_sem_travar", return_value=True), \
                patch.object(visao.subprocess, "run", side_effect=AssertionError("não devia baixar")):
            self.assertIsNone(visao.tempos_das_palavras(Path("a.wav"), "olá mundo"))



class ScriptsDoLaboratorio(unittest.TestCase):
    """Missão 7: uma edição do lab.js deixou um parêntese a mais e o laboratório inteiro parou de carregar, sem
    nenhum teste perceber. Agora a sintaxe de cada script do laboratório é conferida (precisa do Node)."""

    def test_sintaxe(self):
        import shutil
        import subprocess
        raiz = Path(__file__).resolve().parent.parent
        node = shutil.which("node") or next((str(x) for x in (raiz / ".venv/node/node.exe", raiz / ".venv/node/node")
                                             if x.exists()), None)
        if not node:
            self.skipTest("Node não encontrado")
        for js in sorted((raiz / "web/laboratorio").glob("*.js")):
            r = subprocess.run([node, "--check", str(js)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, f"{js.name}: {r.stderr[-400:]}")


if __name__ == "__main__":
    unittest.main()
