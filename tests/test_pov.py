"""POV como modo de produção (docs/POV.md): regras de mãos por formato, ambiente, limitações, pedidos aos modelos,
roteiro sem narração, cronograma, custos e o fluxo simulado completo com componentes desligados. Sem rede e sem
custo."""
import os
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import comercial  # noqa: E402
import criador  # noqa: E402
import direcao  # noqa: E402
import financeiro  # noqa: E402
import ias  # noqa: E402
import planos  # noqa: E402
import registro  # noqa: E402
from test_area_cliente import TEM_FFMPEG, Base  # noqa: E402

BAIXO = {"nivel": "baixo", "pontos": 0, "motivos": [], "explicacao": []}
ALTO = {"nivel": "alto", "pontos": 6, "motivos": ["conectores", "texto"], "explicacao": ["conectores", "texto"]}
PEGA = "The hand picks up the product and brings it closer to the camera."


def cena(mov=PEGA, camera="push_in"):
    return {"tipo": "ia", "movimento": mov, "camera": camera}


class MaosPorFormato(unittest.TestCase):
    def test_estilo_antigo_continua_trocando_maos_por_camera(self):
        c = [cena()]
        direcao.ajustar_cenas(c, BAIXO, "", "isolado")
        self.assertEqual(c[0]["movimento"], direcao.SO_CAMERA["outro"])

    def test_pov_mantem_as_maos_e_faz_elas_entrarem_pela_borda(self):
        c = [cena()]
        mud = direcao.ajustar_cenas(c, BAIXO, "", "isolado", "pov_review")
        self.assertTrue(c[0]["movimento"].startswith(direcao.POV_ENTRADA))
        self.assertIn("picks up", c[0]["movimento"])
        self.assertNotIn("only the camera moves", c[0]["movimento"])
        self.assertIn("primeira pessoa", mud[0]["descricao"])

    def test_pov_com_maos_ja_na_foto_nao_muda_nada(self):
        c = [cena()]
        self.assertEqual(direcao.ajustar_cenas(c, BAIXO, "", "na_mao", "pov_review"), [])
        self.assertEqual(c[0]["movimento"], PEGA)

    def test_risco_alto_em_pov_segura_sem_girar_mas_com_maos(self):
        c = [cena("The hand rotates the product to reveal the back side.")]
        direcao.ajustar_cenas(c, ALTO, "", "isolado", "pov_review")
        self.assertEqual(c[0]["movimento"], direcao.POV_ACAO["outro"])            # mãos, não câmera
        c = [cena("The hand rotates the product to reveal the back side.")]
        direcao.ajustar_cenas(c, ALTO, "", "isolado")                             # estilo antigo: só câmera
        self.assertEqual(c[0]["movimento"], direcao.SO_CAMERA["outro"])

    def test_unboxing_libera_abrir_a_caixa_mas_nao_despejar(self):
        abrir = "The hands open the box and take it out."
        c = [cena(abrir)]
        direcao.ajustar_cenas(c, BAIXO, "", "na_mao", "pov_unboxing")
        self.assertEqual(c[0]["movimento"], abrir)
        c = [cena(abrir)]
        direcao.ajustar_cenas(c, BAIXO, "", "na_mao", "pov_review")           # fora do unboxing: conteúdo inventado
        self.assertNotEqual(c[0]["movimento"], abrir)
        c = [cena("The hand pours the serum on the palm.")]
        direcao.ajustar_cenas(c, BAIXO, "", "na_mao", "pov_unboxing")
        self.assertEqual(c[0]["movimento"], direcao.SEGURA)

    def test_vitrine_nunca_pede_maos(self):
        c = [cena()]
        direcao.ajustar_cenas(c, BAIXO, "", "sobre_superficie", "cinematico")
        self.assertEqual(c[0]["movimento"], direcao.SO_CAMERA["outro"])
        c = [cena()]
        direcao.ajustar_cenas(c, BAIXO, "", "na_mao", "cinematico")
        self.assertEqual(c[0]["movimento"], direcao.VITRINE["com_mao"])


class FormatoAmbienteLimites(unittest.TestCase):
    def test_automatico_vira_um_formato_de_verdade(self):
        p = {"nome": "Mouse sem fio", "apresentacao": "isolado"}
        self.assertEqual(direcao.formato_efetivo("auto", p, BAIXO)["chave"], "pov_review")
        self.assertEqual(direcao.formato_efetivo("auto", p, BAIXO, embalagem=True)["chave"], "pov_unboxing")
        self.assertEqual(direcao.formato_efetivo("auto", {**p, "apresentacao": "vestido"}, BAIXO)["chave"], "cinematico")
        liquido = {"nivel": "alto", "motivos": ["liquido", "transparente", "texto"]}
        self.assertEqual(direcao.formato_efetivo("auto", p, liquido)["chave"], "cinematico")
        self.assertEqual(direcao.formato_efetivo("pov_unboxing", p, liquido)["chave"], "pov_unboxing")   # pedido é pedido

    def test_ambiente_que_nao_combina_e_trocado_com_aviso(self):
        a = direcao.ambiente({"nome": "Perfume floral", "categoria": "perfume"}, "cozinha")
        self.assertNotEqual(a["chave"], "cozinha")
        self.assertIn("não combina", a["aviso"])
        self.assertEqual(direcao.ambiente({"nome": "Organizador de gaveta"}, "cozinha")["chave"], "cozinha")
        self.assertEqual(direcao.ambiente({"nome": "Panela de pressão"}, "auto")["aviso"], "")

    def test_limitacoes_claras(self):
        sem = direcao.limitacoes("pov_unboxing", {"apresentacao": "isolado"}, BAIXO, embalagem=False, quadro_pov=False)
        self.assertTrue(any("caixa simples" in x for x in sem))
        self.assertTrue(any("mãos" in x for x in sem))
        com = direcao.limitacoes("pov_unboxing", {"apresentacao": "isolado"}, BAIXO, embalagem=True, quadro_pov=True)
        self.assertEqual(com, [])

    def test_posse_e_depoimento_inventados_sao_barrados(self):
        v = {"produto": {"nome": "Fone"}, "info": ""}
        for fala in ("Acabou de chegar meu fone!", "Recebi hoje e amei", "Meu pedido chegou"):
            probs = direcao.conferir_roteiro(v, {"cenas": [{"narracao": fala}]})
            self.assertTrue(any(p["tipo"] == "alegacao" for p in probs), fala)


def projeto(formato="pov_review", **extra):
    v = criador.novo("/files/x.png")
    v.update(estilo=direcao.ESTILO_DO_FORMATO.get(formato, formato), duracao=15,
             produto={"nome": "Garrafa térmica", "aparencia": "garrafa azul fosca", "apresentacao": "isolado"},
             roteiro={"estilo": direcao.ESTILO_DO_FORMATO.get(formato, formato), "continuidade": "", "cenas": [
                 {"id": f"c{i}", "narracao": "Frase curta.", "tipo": "ia", "quadro": "produto", "cena": "",
                  "movimento": PEGA, "camera": "push_in"} for i in range(3)]}, **extra)
    return v


class Pedidos(unittest.TestCase):
    o = {"id": "fal-ai/longcat-video/distilled/image-to-video/480p"}

    def test_prompt_de_video_pov(self):
        t = criador.prompt_video(projeto(), projeto()["roteiro"]["cenas"][0], 0, self.o)
        self.assertIn("first-person", t)
        self.assertIn("forearms", t)
        self.assertIn("bottom edge", t)                         # sem mão na foto: as mãos entram pela borda
        self.assertNotIn("No hands appear", t)
        v = projeto()
        v["roteiro"]["cenas"][0]["imagem"] = {"url": "/files/q.png", "sig": "x", "pov": True}
        t = criador.prompt_video(v, v["roteiro"]["cenas"][0], 0, self.o)
        self.assertNotIn("enters from the bottom edge", t)        # o quadro POV já traz as mãos

    def test_prompt_de_video_vitrine_e_antigo(self):
        v = projeto("cinematico")
        t = criador.prompt_video(v, v["roteiro"]["cenas"][0], 0, self.o)
        self.assertIn("No hands and no people", t)
        v = projeto("maos")                                     # estilo antigo do estúdio: a regra de antes
        t = criador.prompt_video(v, v["roteiro"]["cenas"][0], 0, self.o)
        self.assertIn("No hands appear unless", t)

    def test_quadro_pov_pede_caixa_lisa_sem_embalagem(self):
        v = projeto("pov_unboxing")
        t = criador.prompt_quadro_pov(v, v["roteiro"]["cenas"][0], True, 1)
        self.assertIn("plain brown cardboard box", t)
        self.assertIn("no logo", t)
        v["embalagem_img"] = "/files/e.png"
        t = criador.prompt_quadro_pov(v, v["roteiro"]["cenas"][0], True, 2)
        self.assertIn("Image 2 is the product's real package", t)
        t = criador.prompt_quadro_pov(projeto(), projeto()["roteiro"]["cenas"][1], False, 2)
        self.assertIn("same hands", t)

    def test_roteiro_pov_e_sem_narracao(self):
        v = projeto("pov_unboxing", narracao_ativa=False, ambiente="cozinha")
        with patch.object(criador, "entendimento", lambda v: {"risco": BAIXO}):
            t = criador.prompt_roteiro(v)
        self.assertIn("FORMATO: POV UNBOXING", t)
        self.assertIn("caixa de papelão simples e lisa", t)
        self.assertIn("SEM NARRAÇÃO", t)
        self.assertNotIn("a narração define o tamanho", t)
        with patch.object(criador, "entendimento", lambda v: {"risco": BAIXO}):
            t = criador.prompt_roteiro(projeto("cinematico"))
        self.assertIn("FORMATO: CINEMATOGRÁFICO", t)
        self.assertIn("a narração define o tamanho", t)

    def test_varias_referencias_no_pedido_de_imagem(self):
        esq = {"campos": {"prompt": {}, "image_urls": {}}, "obrigatorios": []}
        self.assertEqual(ias.pedido_quadro(esq, "p", ["a", "b", "c"])["image_urls"], ["a", "b", "c"])
        esq = {"campos": {"prompt": {}, "image_url": {}}, "obrigatorios": []}
        self.assertEqual(ias.pedido_quadro(esq, "p", ["a", "b"])["image_url"], "a")


class CronogramaECusto(unittest.TestCase):
    def test_sem_narracao_as_cenas_somam_a_duracao(self):
        v = projeto(narracao_ativa=False)
        lim = criador.limites(v)
        self.assertEqual(len(lim), 3)
        self.assertAlmostEqual(lim[-1]["fim"], 15.0)
        self.assertTrue(all(abs((x["fim"] - x["ini"]) - 5.0) < 0.01 for x in lim))
        self.assertEqual(criador.limites(projeto()), [])            # com narração: só depois de gravar

    def test_custo_sem_voz_e_com_quadros(self):
        p = planos.plano("essencial")
        m = p["video_modelos"][0]
        com = planos.custo_previsto(p, m)
        sem = planos.custo_previsto(p, m, narracao=False)
        self.assertEqual(sem["voz_usd"], 0)
        self.assertEqual(com["total_usd"] - sem["total_usd"], com["voz_usd"])
        pov = planos.custo_previsto(p, m, quadro_modelo=planos.QUADRO_POV_PADRAO)
        self.assertEqual(pov["quadros_usd"], registro.custo_quadro(planos.QUADRO_POV_PADRAO, 3) * planos.cenas(p))
        self.assertEqual(planos.custo_previsto(p, m, quadro_modelo="")["quadros_usd"], 0)
        for pid, plano in planos.todos().items():               # o que cada plano vendável prepara cabe no teto dele
            if plano["validacao"] == "pendente":                # plano em validação não é vendido nem produzido
                continue
            for mid in plano["video_modelos"]:
                c = planos.custo_previsto(plano, mid, quadro_modelo=plano["quadro_pov_modelo"])
                self.assertLessEqual(c["total_micro"], plano["orcamento_video_micro"], (pid, mid))

    def test_preco_do_quadro(self):
        self.assertEqual(registro.custo_quadro("fal-ai/flux-2/flash/edit", 1), Decimal("0.010000"))
        self.assertEqual(registro.custo_quadro("fal-ai/flux-2/flash/edit", 3), Decimal("0.020000"))
        self.assertEqual(registro.custo_quadro("bytedance/seedream/v5/flash/edit", 3), Decimal("0.027"))


class FluxoPOV(Base):
    """O cliente escolhe o formato e liga ou desliga narração, legendas e som; a produção simulada segue cada
    escolha e não chama o que foi desligado."""

    def criar(self, chave, **extra):
        corpo = {"chave": chave, "foto": self.foto(), "nome": "Garrafa Azul", "confirmado": True, "formato": "auto",
                 **extra}
        return self.cliente("POST", "/api/c/anuncios", json=corpo)

    def usar_quadro_pov(self):
        """Os testes dos pipelines B e C precisam do quadro POV. Os planos de 720p não o preparam (não cabe na meta de
        custo; o piloto mede se compensa), então aqui o Essencial ganha o quadro e um teto que o comporta. Vale desde a
        assinatura (o período guarda o teto do plano)."""
        original = planos.plano
        cfg = {**original("essencial"), "quadro_pov_modelo": planos.QUADRO_POV_PADRAO,
               "orcamento_video_usd": "0.40", "orcamento_video_micro": financeiro.usd_micro("0.40")}
        patcher = patch.object(planos, "plano", lambda pid: cfg if pid == "essencial" else original(pid))
        patcher.start()
        self.addCleanup(patcher.stop)

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_pov_unboxing_sem_narracao_sem_legenda_e_mudo(self):
        self.usar_quadro_pov()
        self.preparar()

        async def proibido(*a, **k):
            raise AssertionError("narração ou reconhecimento de fala chamados com a narração desligada")
        embalagem = self.foto()
        resumo = self.cliente("POST", "/api/c/anuncios/resumo", json={
            "foto": self.foto(), "formato": "pov_unboxing", "narracao": False}).json()
        self.assertTrue(resumo["pode_criar"], resumo)              # sem voz escolhida: pode, sem narração
        with patch.object(criador, "narrar", proibido), patch.object(criador, "tempos_da_narracao", proibido):
            a = self.criar("clique-pov-1", formato="pov_unboxing", narracao=False, legendas=False, audio="mudo",
                           ambiente="cozinha", embalagem=embalagem).json()
            self.assertNotIn("narracao", [e["id"] for e in a["etapas"]])
            self.assertNotIn("legendas", [e["id"] for e in a["etapas"]])
            fim = self.esperar(a["id"])
        self.assertEqual(fim["estado"], "pronto", fim)
        self.assertEqual((fim["formato"], fim["narracao"], fim["legendas"], fim["sem_som"]),
                         ("POV Unboxing", False, False, True))
        v = criador.carregar(a["id"])
        self.assertIsNone(v["narracao"])
        self.assertEqual(v["render"]["srt"], "")                    # nenhuma trilha de legenda vazia
        self.assertGreaterEqual(v["render"]["gerado_s"], 10)
        self.assertEqual(v["roteiro"]["estilo"], "pov_unboxing")
        ia = [c for c in v["roteiro"]["cenas"] if criador.precisa_clipe(c)]
        self.assertTrue(all((c.get("imagem") or {}).get("pov") for c in ia))   # quadro POV em toda cena de IA
        self.assertEqual(ia[0]["imagem"]["refs"], 2)                 # produto + embalagem
        self.assertTrue(all(c["imagem"]["refs"] >= 2 for c in ia[1:]))   # + o quadro da cena 1 (mesmas mãos)
        ped = financeiro.painel()["pedidos"][0]
        etapas = [g["etapa"] for g in ped["gastos"]]
        self.assertNotIn("narracao", etapas)
        self.assertEqual(etapas.count("quadro"), len(ia))
        self.assertTrue(all(g["simulado"] for g in ped["gastos"]))
        self.assertEqual(financeiro.painel()["gasto_real_micro"], 0)
        self.conferir_sem_vazamento()

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_narrado_sem_legenda_continua_funcionando(self):
        self.preparar()
        a = self.criar("clique-pov-2", voz="julia", formato="cinematico", legendas=False).json()
        fim = self.esperar(a["id"])
        self.assertEqual(fim["estado"], "pronto", fim)
        v = criador.carregar(a["id"])
        self.assertTrue(v["narracao"]["url"])
        self.assertEqual(v["render"]["srt"], "")
        self.assertFalse(any((c.get("imagem") or {}).get("pov") for c in v["roteiro"]["cenas"]))  # vitrine: sem POV

    def test_unboxing_sem_embalagem_e_sem_quadro_pov_e_recusado_com_motivo(self):
        self.preparar()
        p = planos.plano("essencial")
        with patch.object(planos, "plano", lambda pid: {**p, "quadro_pov_modelo": ""}):
            r = self.criar("clique-pov-3", formato="pov_unboxing", narracao=False)
        self.assertEqual(r.status_code, 409)
        self.assertIn("embalagem", r.json()["error"]["message"])
        self.assertEqual(financeiro.painel()["pedidos"], [])

    def test_opcao_desconhecida_e_recusada(self):
        self.preparar()
        for extra in ({"formato": "cinema"}, {"ambiente": "praia"}, {"audio": "musica"}):
            r = self.criar("clique-pov-x" + list(extra.values())[0], narracao=False, **extra)
            self.assertEqual(r.status_code, 400, extra)

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_encadeado_parte_do_ultimo_quadro_da_cena_anterior(self):
        self.usar_quadro_pov()
        self.preparar()
        original = comercial.opcoes_do_pedido
        with patch.object(comercial, "opcoes_do_pedido", lambda b: {**original(b), "pipeline": "C"}):
            a = self.criar("clique-pov-c", formato="pov_review", narracao=False).json()
            fim = self.esperar(a["id"])
        self.assertEqual(fim["estado"], "pronto", fim)
        v = criador.carregar(a["id"])
        ia = [c for c in v["roteiro"]["cenas"] if criador.precisa_clipe(c)]
        self.assertTrue(ia[0]["imagem"].get("pov") and not ia[0]["imagem"].get("encadeado"))
        self.assertTrue(all(c["imagem"].get("encadeado") for c in ia[1:]))
        self.assertEqual(v["producao"]["pipeline"], "C")


if __name__ == "__main__":
    unittest.main()
