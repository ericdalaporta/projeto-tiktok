"""Missão 10: biblioteca com abas (rascunhos renomear/duplicar), planejamento de publicações, metadados do post,
chamada da narração sem carrinho, Produtos em alta e importação por link (segura, sem rede real nos testes).

Nada aqui gera vídeo, usa a franquia, reserva gasto ou chama provedor (os geradores ficam bloqueados pela Base)."""
import json
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from tests.test_area_cliente import LOCAL, Base, png

import app as aplicativo
import criador
import financeiro
import planejamento
import publicacao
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


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def daqui(**delta) -> datetime:
    return datetime.now(timezone.utc).replace(second=0, microsecond=0) + timedelta(**delta)


class Planejamento(Comum):
    """Publicações planejadas: calendário de trabalho, sem conta do TikTok, sem envio e sem franquia."""

    def video_pronto(self, nome="Garrafa", pessoa="", c=None) -> str:
        cid = (c or self.c).cookies.get("tss_cliente")
        vid = uuid.uuid4().hex
        texto = f"{nome} que mantém gelado o dia inteiro.\n\nVídeo criado com IA."
        tags = ["#garrafa", "#casa", "#tiktokshop"]
        criador.salvar({"id": vid, "cliente": cid, "criado": int(time.time()), "print": "/files/x.png", "job": {},
                        "roteiro": {"legenda_post": texto, "hashtags": tags, "legenda_sugerida": texto,
                                    "hashtags_sugeridas": tags, "cenas": []},
                        "render": {"url": f"/files/{vid}.mp4", "capa": "/files/c.jpg", "dur": 10},
                        "entregas": [{"url": f"/files/{vid}.mp4", "em": 1}], "fornecido": {"nome": nome},
                        "opcoes": {"formato": "pov_review", "pessoa": pessoa}})
        return vid

    def planejar(self, vid, quando=None, c=None, **extra) -> "object":
        corpo = {"video": vid, "quando": iso(quando or daqui(days=2)), "fuso": "America/Sao_Paulo",
                 "chave": extra.pop("chave", uuid.uuid4().hex), **extra}
        return (c or self.c).post("/api/c/planos-publicacao", json=corpo)

    def tabelas_de_envio(self) -> tuple:
        with publicacao._tx() as con:
            pubs = con.execute("SELECT COUNT(*) FROM publicacoes").fetchone()[0]
            try:
                envios = con.execute("SELECT COUNT(*) FROM envios_rascunho").fetchone()[0]
            except Exception:                                       # noqa: BLE001 — tabela ainda não criada
                envios = 0
        return pubs, envios

    def test_planejar_sem_conta_do_tiktok_com_o_texto_do_video_e_sem_franquia(self):
        vid = self.video_pronto()
        antes = self.estado_financeiro()
        self.assertEqual(self.c.get("/api/c/tiktok").json()["contas"], [])          # nenhuma conta conectada
        r = self.planejar(vid)
        self.assertEqual(r.status_code, 200, r.text)
        p = r.json()
        self.assertEqual((p["estado"], p["estado_nome"]), ("planejado", "Planejado"))
        self.assertTrue(p["legenda"].startswith("Garrafa que mantém gelado"))
        self.assertEqual(p["hashtags"], ["#garrafa", "#casa", "#tiktokshop"])
        self.assertFalse(p["texto_editado"])
        self.assertEqual((p["video_info"]["nome"], p["video_info"]["pronto"]), ("Garrafa", True))
        self.assertEqual(self.estado_financeiro(), antes)
        self.assertEqual(self.tabelas_de_envio(), (0, 0))                          # nada foi enviado nem enfileirado

    def test_mesma_chave_mesmo_plano_e_mesmo_video_no_mesmo_horario_nao_duplica(self):
        vid = self.video_pronto()
        quando = daqui(days=3, hours=4)
        a = self.planejar(vid, quando, chave="clique-000001").json()
        b = self.planejar(vid, quando, chave="clique-000001").json()                # clique duplo
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(self.planejar(vid, quando + timedelta(seconds=20)).status_code, 409)   # mesmo minuto
        outro_dia = self.planejar(vid, quando + timedelta(days=1))                 # de propósito: outra data vale
        self.assertEqual(outro_dia.status_code, 200, outro_dia.text)
        segundo = self.planejar(self.video_pronto("Copo"), quando)                  # vários no mesmo dia
        self.assertEqual(segundo.status_code, 200)
        self.assertEqual(len(self.c.get("/api/c/planos-publicacao").json()["planos"]), 3)

    def test_fuso_horario_e_limites_de_data(self):
        vid = self.video_pronto()
        local = (daqui(days=5)).astimezone(timezone(timedelta(hours=-3))).replace(hour=19, minute=30)
        r = self.c.post("/api/c/planos-publicacao", json={"video": vid, "quando": local.isoformat(), "fuso": "America/Sao_Paulo",
                                                          "chave": uuid.uuid4().hex})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["quando"], iso(local))                            # 19:30 em -03:00 = 22:30Z
        self.assertTrue(r.json()["quando"].endswith("22:30:00Z"))
        self.assertEqual(r.json()["fuso"], "America/Sao_Paulo")
        sem_fuso = self.c.post("/api/c/planos-publicacao", json={"video": vid, "quando": "2030-01-01T10:00", "chave": uuid.uuid4().hex})
        self.assertEqual(sem_fuso.status_code, 400)
        self.assertEqual(self.planejar(vid, daqui(days=-1)).status_code, 400)       # passado
        self.assertEqual(self.planejar(vid, daqui(days=400)).status_code, 400)      # longe demais
        estranho = self.planejar(vid, daqui(days=9), fuso="'; DROP TABLE x;--").json()
        self.assertEqual(estranho["fuso"], "UTC")

    def test_chegar_a_hora_nao_e_publicar_e_confirmado_nunca_vem_do_cliente(self):
        vid = self.video_pronto()
        p = self.planejar(vid, daqui(minutes=30)).json()
        depois = planejamento.listar(self.c.cookies.get("tss_cliente"), agora=time.time() + 3600)
        self.assertEqual((depois[0]["estado"], depois[0]["estado_nome"]), ("pronto", "Pronto para compartilhar"))
        with planejamento._tx() as con:                                              # guardado continua "planejado"
            self.assertEqual(con.execute("SELECT estado FROM planos_publicacao WHERE id = ?", (p["id"],)).fetchone()[0], "planejado")
        for estado in ("confirmado", "pronto", "publicada", ""):
            r = self.c.post(f"/api/c/planos-publicacao/{p['id']}/estado", json={"estado": estado})
            self.assertEqual(r.status_code, 409, estado)
        for origem, destinos in planejamento.TRANSICOES.items():
            self.assertNotIn("confirmado", destinos, origem)
            self.assertNotIn("pronto", destinos, origem)
        self.assertEqual(self.tabelas_de_envio(), (0, 0))

    def test_o_cliente_informa_o_que_fez_no_tiktok(self):
        p = self.planejar(self.video_pronto()).json()
        r = self.c.post(f"/api/c/planos-publicacao/{p['id']}/estado", json={"estado": "aguardando_tiktok"})
        self.assertEqual((r.status_code, r.json()["estado_nome"]), (200, "Aguardando finalização no TikTok"))
        self.assertFalse(r.json()["editavel"])
        self.assertEqual(self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"legenda": "x"}).status_code, 409)
        r = self.c.post(f"/api/c/planos-publicacao/{p['id']}/estado", json={"estado": "informado"})
        self.assertEqual(r.json()["estado_nome"], "Publicação informada por você")
        r = self.c.post(f"/api/c/planos-publicacao/{p['id']}/estado", json={"estado": "planejado"})    # desfazer
        self.assertEqual(r.json()["estado"], "planejado")
        r = self.c.post(f"/api/c/planos-publicacao/{p['id']}/estado", json={"estado": "falhou"})
        self.assertEqual((r.json()["estado"], r.json()["editavel"]), ("falhou", True))
        r = self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"quando": iso(daqui(days=6))})    # remarcar
        self.assertEqual(r.json()["estado"], "planejado")

    def test_editar_reagendar_restaurar_e_trocar_o_video(self):
        vid, outro = self.video_pronto(), self.video_pronto("Copo")
        antes = self.estado_financeiro()
        p = self.planejar(vid).json()
        r = self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"legenda": "Só hoje com frete grátis.", "hashtags": "garrafa #verão casa"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["legenda"], r.json()["hashtags"], r.json()["texto_editado"]),
                         ("Só hoje com frete grátis.", ["#garrafa", "#verão", "#casa"], True))
        novo = daqui(days=8, hours=2)
        self.assertEqual(self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"quando": iso(novo)}).json()["quando"], iso(novo))
        r = self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"restaurar_texto": True}).json()
        self.assertEqual((r["hashtags"], r["texto_editado"]), (["#garrafa", "#casa", "#tiktokshop"], False))
        r = self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"video": outro}).json()
        self.assertEqual((r["video"], r["video_info"]["nome"]), (outro, "Copo"))
        muitas = self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"hashtags": "#a1 #b2 #c3 #d4 #e5 #f6 #g7"})
        self.assertEqual(muitas.status_code, 400)
        longo = self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"legenda": "á" * 2300})
        self.assertEqual(longo.status_code, 400)
        # o texto do plano é dele: o vídeo continua com a sugestão
        self.assertTrue(self.c.get(f"/api/c/anuncios/{vid}").json()["legenda"].startswith("Garrafa que mantém"))
        self.assertEqual(self.estado_financeiro(), antes)

    def test_so_video_pronto_e_do_proprio_cliente(self):
        vid = self.video_pronto()
        v = criador.carregar(vid)
        v["job"] = {"erro": "não terminou"}
        criador.salvar(v)
        self.assertEqual(self.planejar(vid).status_code, 409)
        self.assertEqual(self.planejar("f" * 32).status_code, 404)
        o = self.outro()
        dele = self.video_pronto(c=o)
        self.assertEqual(self.planejar(dele).status_code, 404)                      # vídeo de outro cliente
        meu = self.planejar(self.video_pronto()).json()
        self.assertEqual(o.get("/api/c/planos-publicacao").json()["planos"], [])
        self.assertEqual(o.patch(f"/api/c/planos-publicacao/{meu['id']}", json={"legenda": "x"}).status_code, 404)
        self.assertEqual(o.post(f"/api/c/planos-publicacao/{meu['id']}/cancelar").status_code, 404)
        self.assertEqual(o.post(f"/api/c/planos-publicacao/{meu['id']}/estado", json={"estado": "informado"}).status_code, 404)
        self.assertEqual(self.c.get("/api/c/planos-publicacao").json()["planos"][0]["estado"], "planejado")

    def test_cancelar_libera_o_horario(self):
        vid = self.video_pronto()
        quando = daqui(days=4)
        p = self.planejar(vid, quando).json()
        r = self.c.post(f"/api/c/planos-publicacao/{p['id']}/cancelar")
        self.assertEqual((r.status_code, r.json()["estado"]), (200, "cancelado"))
        self.assertEqual(self.c.post(f"/api/c/planos-publicacao/{p['id']}/cancelar").status_code, 409)
        self.assertEqual(self.c.patch(f"/api/c/planos-publicacao/{p['id']}", json={"legenda": "x"}).status_code, 409)
        self.assertEqual(self.planejar(vid, quando).status_code, 200)

    def test_excluir_o_video_cancela_os_planos_e_nada_fica_orfao(self):
        vid = self.video_pronto()
        self.planejar(vid)
        self.planejar(vid, daqui(days=9))
        self.assertEqual(planejamento.ativos_do_video(self.c.cookies.get("tss_cliente"), vid), 2)
        r = self.c.delete(f"/api/c/anuncios/{vid}")
        self.assertEqual((r.status_code, r.json()["planos_cancelados"]), (200, 2))
        planos = self.c.get("/api/c/planos-publicacao").json()["planos"]
        self.assertEqual({(p["estado"], p["motivo"], p["video_info"]["existe"]) for p in planos},
                         {("cancelado", "O vídeo foi excluído.", False)})
        # sumiu por outro caminho (arquivo apagado): a leitura conserta
        vid2 = self.video_pronto("Copo")
        self.planejar(vid2)
        criador._arquivo(vid2).unlink()
        planos = {p["video"]: p for p in self.c.get("/api/c/planos-publicacao").json()["planos"]}
        self.assertEqual(planos[vid2]["estado"], "cancelado")

    def test_pessoa_real_pode_planejar_e_o_envio_automatico_continua_bloqueado(self):
        vid = self.video_pronto(pessoa="/files/pessoa.png")
        p = self.planejar(vid).json()
        self.assertTrue(p["video_info"]["pessoa_real"])
        r = self.c.get(f"/api/c/anuncios/{vid}/rascunho-tiktok").json()
        self.assertTrue(r["pessoa_real"])

    def test_pedido_sem_chave_e_estado_desconhecido(self):
        vid = self.video_pronto()
        r = self.c.post("/api/c/planos-publicacao", json={"video": vid, "quando": iso(daqui(days=1))})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.c.post("/api/c/planos-publicacao/nao-existe/estado", json={"estado": "informado"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
