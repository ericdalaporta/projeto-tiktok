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
import comercial
import criador
import direcao
import financeiro
import moda
import planejamento
import publicacao
import rascunhos
import simulacao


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
        tags = ["#garrafa", "#casa", "#achadinhos"]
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
        antes, envio = self.estado_financeiro(), self.tabelas_de_envio()
        self.assertEqual(self.c.get("/api/c/tiktok").json()["contas"], [])          # nenhuma conta conectada
        r = self.planejar(vid)
        self.assertEqual(r.status_code, 200, r.text)
        p = r.json()
        self.assertEqual((p["estado"], p["estado_nome"]), ("planejado", "Planejado"))
        self.assertTrue(p["legenda"].startswith("Garrafa que mantém gelado"))
        self.assertEqual(p["hashtags"], ["#garrafa", "#casa", "#achadinhos"])
        self.assertFalse(p["texto_editado"])
        self.assertEqual((p["video_info"]["nome"], p["video_info"]["pronto"]), ("Garrafa", True))
        self.assertEqual(self.estado_financeiro(), antes)
        self.assertEqual(self.tabelas_de_envio(), envio)                           # nada foi enviado nem enfileirado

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
        envio = self.tabelas_de_envio()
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
        self.assertEqual(self.tabelas_de_envio(), envio)                           # a hora passou e nada saiu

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
        self.assertEqual((r["hashtags"], r["texto_editado"]), (["#garrafa", "#casa", "#achadinhos"], False))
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


class ChamadaSemCarrinho(unittest.TestCase):
    """Fase D: a narração não depende do carrinho laranja. Sem inferência: só o pedido montado, a conferência e a
    correção locais, o roteiro simulado e os textos fixos."""

    IDIOMAS = ("pt-BR", "en", "es")
    MODOS = ("auto", "pov_unboxing", "pov_review", "ugc_review", "cinematico", "demonstracao")
    # as chamadas prontas que existiam antes (Missão 9) e variações comuns, nos três idiomas
    CHAMADAS = ("Confira no carrinho deste vídeo.", "Corre no carrinho laranja!", "Toca no carrinho aqui embaixo.",
                "Garanta o seu no carrinho.", "Tá aqui no carrinho.", "O link está na bio.", "Chama no direct.",
                "Me chama no WhatsApp.", "Confira esse kit no carrinho da TikTok Shop.", "No carrinho.",
                "Link nos comentários.",
                "Check it out in this video's cart.", "Tap the orange cart below!", "Add it to your cart today.",
                "Link in bio.", "DM me for details.", "In the cart.",
                "Míralo en el carrito de este video.", "Agrégalo al carrito ya.", "Link en la bio.",
                "Mándame un MD.", "En el carrito.", "Está en el carrito naranja.")
    # o produto pode ser um carrinho, uma cesta ou ter "toque" no texto: nada disso é chamada
    PRODUTOS = ("Carrinho de bebê dobrável, leve na mão.", "Cesta de palha com alça dupla.",
                "Carrinho de compras dobrável com rodinhas.", "Um toque macio no tecido.",
                "Woven basket with two handles.", "This shopping cart folds flat.", "Canasta de mimbre natural.",
                "O bebê vai no carrinho com a capa.", "Fold the cart and lift it.")

    def projeto(self, modo="pov_review", idioma="pt-BR", narracao=True) -> dict:
        v = criador.novo("/files/x.png")
        estilo = direcao.ESTILO_DO_FORMATO.get(modo, modo)
        v.update(estilo=estilo, duracao=15, idioma=idioma, narracao_ativa=narracao,
                 produto={"nome": "Garrafa térmica", "aparencia": "garrafa azul fosca", "apresentacao": "isolado"},
                 roteiro={"estilo": estilo, "continuidade": "", "cenas": [
                     {"id": f"c{i}", "narracao": "Frase curta.", "tipo": "ia", "quadro": "produto", "cena": "",
                      "movimento": "", "camera": "push_in"} for i in range(3)]})
        return v

    def test_pedido_do_roteiro_sem_chamada_pronta_em_todo_idioma_e_modo(self):
        for idioma in self.IDIOMAS:
            for modo in self.MODOS:
                for narracao in (True, False):
                    with self.subTest(idioma=idioma, modo=modo, narracao=narracao):
                        t = criador.prompt_roteiro(self.projeto(modo, idioma, narracao))
                        self.assertIn("FECHAMENTO", t)
                        self.assertIn("Nunca mande a pessoa para carrinho, cesta, loja, link, bio", t)
                        self.assertIn("ou nenhum", t)
                        self.assertNotRegex(t, r"(?i)tocar no carrinho|chamada (leve )?para o carrinho|pelo carrinho do "
                                               r"vídeo|tiktok shop|vendem no")
                        for c in self.CHAMADAS:
                            self.assertNotIn(c, t)
        bloco = criador._bloco_formato(self.projeto("ugc_review"), 4)
        self.assertNotIn("carrinho", bloco)

    def test_textos_fixos_sem_carrinho_nem_tiktokshop(self):
        for k, x in direcao.IDIOMAS.items():
            self.assertEqual(len(x), 5, k)
            self.assertFalse(direcao.chamada_proibida(" ".join(map(str, x[:4]))), k)
            self.assertNotIn("#tiktokshop", [h.casefold() for h in x[4]])
        self.assertFalse(hasattr(direcao, "CHAMADA"))
        for tags in moda.HASHTAGS.values():
            self.assertNotIn("#tiktokshop", tags)

    def test_conferencia_acusa_a_chamada_mesmo_se_os_dados_trazem_a_frase(self):
        v = {"produto": {"nome": "Garrafa térmica", "caracteristicas": ["Confira no carrinho deste vídeo"]},
             "info": "Link na bio e no carrinho laranja"}
        for frase in self.CHAMADAS:
            with self.subTest(frase=frase):
                r = {"cenas": [{"narracao": "Olha a tampa azul?", "texto_tela": ""},
                               {"narracao": f"Repare no acabamento. {frase}", "texto_tela": ""}]}
                itens = [x for x in direcao.conferir_roteiro(v, r) if x["tipo"] == "chamada"]
                self.assertEqual([(x["gravidade"], x["cena"]) for x in itens], [("grave", 2)])
        r = {"cenas": [{"narracao": "Olha a tampa azul?", "texto_tela": "No carrinho"}]}
        self.assertIn("chamada", [x["tipo"] for x in direcao.conferir_roteiro(v, r)])

    def test_produto_que_e_carrinho_ou_cesta_nao_e_chamada(self):
        for frase in self.PRODUTOS:
            with self.subTest(frase=frase):
                self.assertEqual(direcao.chamada_proibida(frase), "")
                r = {"cenas": [{"narracao": frase, "texto_tela": "Cesta de palha"}]}
                self.assertNotIn("chamada", [x["tipo"] for x in direcao.conferir_roteiro({"produto": {}}, r)])

    def test_correcao_remove_a_chamada_e_nao_poe_carrinho_em_idioma_nenhum(self):
        for idioma in self.IDIOMAS:
            for frase in self.CHAMADAS:
                with self.subTest(idioma=idioma, frase=frase):
                    r = {"titulo": "Garrafa térmica", "cenas": [
                        {"narracao": "Tampa azul fosca? Repare no encaixe.", "texto_tela": "Tampa"},
                        {"narracao": f"Olha a alça. {frase}", "texto_tela": frase}]}
                    feitas = direcao.corrigir_roteiro(r, [], idioma, "Garrafa térmica")
                    self.assertEqual(r["cenas"][1], {"narracao": "Olha a alça.", "texto_tela": ""})
                    self.assertEqual(r["cenas"][0]["narracao"], "Tampa azul fosca? Repare no encaixe.")
                    self.assertTrue(feitas)
                    self.assertFalse(any(direcao.chamada_proibida(c["narracao"]) for c in r["cenas"]))
        # a cena que só tinha a chamada fica com o nome do produto (a cena precisa de fala), nunca com outra chamada
        r = {"cenas": [{"narracao": "Olha a alça.", "texto_tela": ""}, {"narracao": "Link na bio!", "texto_tela": ""}]}
        direcao.corrigir_roteiro(r, [], "pt-BR", "Garrafa térmica")
        self.assertEqual(r["cenas"][1]["narracao"], "Garrafa térmica.")

    def test_roteiro_simulado_sem_chamada_em_todo_idioma(self):
        for idioma in self.IDIOMAS:
            with self.subTest(idioma=idioma):
                dados = json.loads(simulacao.roteiro("Garrafa térmica", 5, idioma))
                for c in dados["cenas"]:
                    self.assertEqual(direcao.chamada_proibida(c["narracao"]), "", c["narracao"])
                self.assertNotIn("#tiktokshop", dados["hashtags"])

    def test_video_antigo_com_carrinho_e_avisado_sem_refazer(self):
        antigo = {"roteiro": {"cenas": [{"narracao": "Olha a tampa.", "texto_tela": ""},
                                        {"narracao": "Confira no carrinho deste vídeo.", "texto_tela": "No carrinho"}]}}
        self.assertTrue(comercial.fala_cita_carrinho(antigo))
        carrinho_de_bebe = {"roteiro": {"cenas": [{"narracao": "Carrinho de bebê dobrável.", "texto_tela": "Leve"}]}}
        self.assertFalse(comercial.fala_cita_carrinho(carrinho_de_bebe))

    def test_descricao_do_post_tira_chamada_e_mantem_o_produto(self):
        v = {"produto": {"nome": "Carrinho de bebê"}, "idioma": "pt-BR",
             "roteiro": {"legenda_post": "Carrinho de bebê dobrável e leve. Garanta o seu no carrinho laranja! "
                                         "Link nos comentários.", "hashtags": ["#bebe", "#passeio"], "cenas": []}}
        comercial._legenda_do_post(v)
        self.assertEqual(v["roteiro"]["legenda_post"], "Carrinho de bebê dobrável e leve.\n\nVídeo criado com IA.")
        self.assertEqual(v["roteiro"]["hashtags"], ["#bebe", "#passeio", "#achadinhos"])


if __name__ == "__main__":
    unittest.main()
