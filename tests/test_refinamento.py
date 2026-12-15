"""Refinamento comercial (2026-12-15): modo sempre escolhido pelo cliente, biblioteca (renomear, duplicar sem gastar,
avaliar, versões), produtos salvos, preferências, plano pendente que não se assina, 15 estilos de legenda que mudam a
exportação de verdade, alertas incertos de qualidade, quadro POV que sai do pedido quando não cabe no teto (com aviso)
e o simulador da proposta. Tudo local, com provedores bloqueados e dados temporários."""
import asyncio
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from decimal import Decimal
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import comercial  # noqa: E402
import criador  # noqa: E402
import financeiro  # noqa: E402
import piloto  # noqa: E402
import planos  # noqa: E402
import registro  # noqa: E402
import simulador  # noqa: E402
import vozes  # noqa: E402
from test_area_cliente import TEM_FFMPEG, Base  # noqa: E402

GRUPO = [{"ini": 0.0, "fim": 2.0, "palavras": ["Olha", "esse", "detalhe", "incrível"],
          "tempos": [(0.0, 0.4), (0.4, 0.8), (0.8, 1.3), (1.3, 2.0)]}]


class ModoExplicito(Base):
    def test_sem_modo_escolhido_nada_e_criado(self):
        self.preparar()
        foto = self.foto()
        for corpo in ({}, {"formato": ""}, {"formato": "   "}):
            r = self.cliente("POST", "/api/c/anuncios", json={"chave": "clique-sem-modo", "foto": foto, "voz": "julia",
                                                              "confirmado": True, **corpo})
            self.assertEqual(r.status_code, 400)
            self.assertIn("Escolha um modo", r.json()["error"]["message"])
        self.assertEqual(self.cliente("GET", "/api/c/conta").json()["conta"]["videos_em_producao"], 0)
        # "Automático" é uma escolha de verdade
        r = self.cliente("POST", "/api/c/anuncios/resumo", json={"foto": foto, "voz": "julia", "formato": "auto"})
        self.assertEqual(r.status_code, 200, r.text)


class PlanoPendente(Base):
    def test_premium_pendente_nao_pode_ser_assinado(self):
        self.lab("POST", "/api/lab/config", json={"producao_simulada": True})
        self.cliente("GET", "/api/c/conta")
        r = self.cliente("POST", "/api/c/assinatura", json={"plano": "premium", "chave": "pagamento-premium"})
        self.assertEqual(r.status_code, 409)
        self.assertIsNone(self.cliente("GET", "/api/c/conta").json()["conta"]["plano"])
        planos_cliente = {p["id"]: p for p in self.cliente("GET", "/api/c/conta").json()["planos"]}
        self.assertFalse(planos_cliente["premium"]["disponivel"])
        self.assertTrue(planos_cliente["essencial"]["disponivel"])


@unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
class Biblioteca(Base):
    def criar_pronto(self) -> dict:
        self.preparar()
        r = self.cliente("POST", "/api/c/anuncios", json={"chave": "clique-bib-1", "foto": self.foto(), "voz": "julia",
                                                          "formato": "pov_review", "nome": "Garrafa Azul",
                                                          "estilo_legenda": "karaoke", "confirmado": True})
        self.assertEqual(r.status_code, 200, r.text)
        fim = self.esperar(r.json()["id"])
        self.assertEqual(fim["estado"], "pronto", (fim, criador.carregar(fim["id"]).get("job")))
        return fim

    def test_renomear_duplicar_avaliar_e_versoes(self):
        a = self.criar_pronto()
        restantes = a["conta"]["videos_restantes"]
        self.assertEqual(len(a["versoes"]), 1)                          # a entrega é a primeira versão
        r = self.cliente("PATCH", f"/api/c/anuncios/{a['id']}", json={"nome": "  Garrafa   da vitrine "})
        self.assertEqual(r.json()["nome"], "Garrafa da vitrine")
        self.assertEqual(self.cliente("PATCH", f"/api/c/anuncios/{a['id']}", json={"nome": " "}).status_code, 400)
        # duplicar: só um rascunho com as mesmas escolhas; nenhum pedido, nenhum vídeo da franquia
        d = self.cliente("POST", f"/api/c/anuncios/{a['id']}/duplicar").json()["rascunho"]
        self.assertEqual((d["formato"], d["voz"], d["estilo_legenda"], d["foto"]),
                         ("pov_review", "julia", "karaoke", a["foto"]))
        conta = self.cliente("GET", "/api/c/conta").json()["conta"]
        self.assertEqual((conta["videos_restantes"], conta["videos_em_producao"]), (restantes, 0))
        self.assertEqual(len(self.cliente("GET", "/api/c/anuncios").json()["anuncios"]), 1)
        # avaliação: nota de 1 a 5 e só problemas conhecidos
        self.assertEqual(self.cliente("POST", f"/api/c/anuncios/{a['id']}/avaliacao", json={"estrelas": 9}).status_code, 400)
        av = self.cliente("POST", f"/api/c/anuncios/{a['id']}/avaliacao",
                          json={"estrelas": 4, "problemas": ["maos", "inventado", "maos"]}).json()["avaliacao"]
        self.assertEqual((av["estrelas"], av["problemas"]), (4, ["maos"]))
        # produtos salvos: a foto enviada volta para reaproveitar, sem novo envio
        prods = self.cliente("GET", "/api/c/produtos").json()["produtos"]
        self.assertEqual([(p["foto"], p["videos"]) for p in prods], [(a["foto"], 1)])
        self.conferir_sem_vazamento()

    def test_lista_traz_duracao_e_modo_e_nunca_video_de_quem_falhou(self):
        a = self.criar_pronto()
        item = self.cliente("GET", "/api/c/anuncios").json()["anuncios"][0]
        self.assertEqual((item["modo"], item["duracao_s"] is not None, item["video"] is not None),
                         ("pov_review", True, True))
        self.assertEqual(item["id"], a["id"])


class Preferencias(Base):
    def test_preferencias_validam_e_ficam_por_cliente(self):
        self.preparar()
        self.assertEqual(self.cliente("GET", "/api/c/preferencias").json()["preferencias"], {})
        ok = self.cliente("PUT", "/api/c/preferencias", json={"voz": "julia", "estilo_legenda": "editorial",
                                                              "idioma": "es", "narracao": False}).json()
        self.assertEqual(ok["preferencias"], {"voz": "julia", "estilo_legenda": "editorial", "idioma": "es",
                                              "narracao": False})
        for ruim in ({"voz": "nao-existe"}, {"estilo_legenda": "neon"}, {"idioma": "fr"}):
            self.assertEqual(self.cliente("PUT", "/api/c/preferencias", json=ruim).status_code, 400, ruim)
        self.c.cookies.clear()                                         # sem a sessão do cliente: nada
        self.assertEqual(self.c.request("GET", "/api/c/preferencias").status_code, 401)


class Legendas(unittest.TestCase):
    def test_quinze_estilos_com_exportacao_diferente(self):
        self.assertEqual(len(criador.LEGENDAS), 15)
        self.assertEqual(set(criador.LEGENDAS), set(criador.ESTILOS_LEGENDA))
        saidas = {e: criador.legendas_ass(GRUPO, [], "Poppins ExtraBold", e, {"detalhe"}) for e in criador.LEGENDAS}
        eventos = {e: "\n".join(l for l in s.splitlines() if l.startswith(("Style:", "Dialogue:")))
                   for e, s in saidas.items()}
        self.assertEqual(len(set(eventos.values())), 15, "dois estilos exportam o mesmo arquivo")

    def test_o_estilo_aprovado_nao_mudou(self):
        s = criador.legendas_ass(GRUPO, [], "Poppins ExtraBold", "padrao")
        self.assertIn("Style: Fala,Poppins ExtraBold,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,"
                      "1,8,3,2,70,70,560,1", s)
        self.assertIn("{\\c&H00F0FF&}DETALHE{\\c&HFFFFFF&}", s)
        self.assertEqual(s.count("Dialogue: 0,"), 4)                   # uma linha por palavra falada

    def test_ritmos_proprios(self):
        def falas(e):
            return [l for l in criador.legendas_ass(GRUPO, [], "Poppins ExtraBold", e).splitlines()
                    if l.startswith("Dialogue: 0,")]
        uma = falas("palavra")
        self.assertEqual(len(uma), 4)
        self.assertTrue(all(len(l.split(",,")[-1].split("}")[-1].split()) == 1 for l in uma))   # uma palavra por vez
        kar = falas("karaoke")
        self.assertEqual(len(kar), 1)
        self.assertEqual(len(re.findall(r"\\kf\d+", kar[0])), 4)          # a cor enche no tempo de cada palavra
        rev = falas("revelar")
        self.assertIn("\\alpha&HFF&", rev[0])                            # o resto ainda escondido, no lugar certo
        self.assertNotIn("\\alpha", rev[-1])
        self.assertEqual(len(re.findall(r"\\3a&H00&", "".join(falas("marca")))), 4)   # caixa atrás da palavra falada
        self.assertEqual(len(falas("editorial")), 1)                     # bloco inteiro

    @unittest.skipUnless(TEM_FFMPEG and criador.FONTES.is_dir(), "precisa do ffmpeg e das fontes")
    def test_cada_estilo_renderiza_no_ffmpeg(self):
        work = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(criador.FONTES, work / "fontes")
            for e in criador.LEGENDAS:
                (work / f"{e}.ass").write_text(criador.legendas_ass(GRUPO, [{"ini": 0, "fim": 2, "texto": "Oi"}],
                                                                   "Poppins ExtraBold", e), "utf-8")
                r = subprocess.run([criador._exe("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i",
                                    "color=c=gray:s=360x640:d=1", "-vf", f"subtitles={e}.ass:fontsdir=fontes",
                                    "-frames:v", "1", f"{e}.png"], cwd=work, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, (e, r.stderr[-300:]))
                self.assertGreater((work / f"{e}.png").stat().st_size, 0, e)
        finally:
            shutil.rmtree(work, ignore_errors=True)


class AlertasIncertos(unittest.TestCase):
    def quadros(self, medias, borda=True):
        w, h = criador.QW_AL, criador.QH_AL
        out = b""
        for m in medias:
            linha = bytes(((m + 40) if (borda and x % 2) else m) % 256 for x in range(w))
            out += linha * h
        return out

    def test_cintilacao_e_desfoque_sao_alertas_e_nao_defeitos(self):
        pisca = criador.alertas_de_quadros(self.quadros([80, 140, 80, 140, 80, 140, 80]))
        self.assertIn("possível cintilação (o brilho pisca)", pisca["alertas"])
        liso = criador.alertas_de_quadros(self.quadros([100] * 6, borda=False))
        self.assertIn("possível desfoque (bordas fracas)", liso["alertas"])
        normal = criador.alertas_de_quadros(self.quadros([100, 102, 104, 103, 101, 100]))
        self.assertEqual(normal["alertas"], [])
        self.assertEqual(criador.alertas_de_quadros(b"")["alertas"], [])


class CustoEPOV(unittest.TestCase):
    def test_quadro_pov_passa_da_meta_de_custo_dos_planos_720p(self):
        """Com o quadro preparado o custo médio passa da meta: Essencial e Pro pedem as mãos direto ao modelo de vídeo
        (pipeline A, com aviso) e o piloto mede se o quadro compensa."""
        for pid in ("essencial", "pro"):
            p = planos.plano(pid)
            self.assertEqual(p["quadro_pov_modelo"], "")
            mid = p["video_modelos"][0]
            q = registro.custo_quadro("fal-ai/flux-2/flash/edit", 3) * planos.cenas(p)
            ent = {**simulador.plano_para_entrada(p, mid), "quadro_usd": str(q)}
            self.assertGreater(Decimal(simulador.simular(ent)["anuncio"]["sucesso_brl"]), Decimal(p["custo_alvo_brl"]))

    def test_rascunho_nao_e_nativo(self):
        self.assertFalse(registro.nativo("runware/prunaai:p-video@1080p-rascunho"))
        self.assertFalse(planos.resolucao_ok("runware/prunaai:p-video@1080p-rascunho", "1080p"))
        self.assertTrue(planos.resolucao_ok("runware/prunaai:p-video@1080p", "1080p"))

    def test_estado_de_modelo_da_runware_usa_a_chave_da_runware(self):
        os.environ.pop("RUNWARE_API_KEY", None)
        e = registro.estado("runware/prunaai:p-video@1080p", {}, set(), set(), {"valor": "50"}, True)
        self.assertFalse(e["configurado"]["ok"])
        self.assertIn("RUNWARE_API_KEY", e["configurado"]["motivo"])
        self.assertFalse(e["com_saldo"]["ok"])                         # o saldo do fal não vale para a Runware
        self.assertFalse(e["pronto_para_producao"])


class Proposta(unittest.TestCase):
    def test_cenarios_deterministicos_e_premium_inviavel(self):
        a, b = simulador.proposta(), simulador.proposta()
        self.assertEqual(a, b)
        por = {l["plano"]: l for l in a["planos"]}
        self.assertEqual(set(por), {"essencial", "pro", "premium"})
        for cen in ("otimista", "realista", "pessimista"):
            self.assertFalse(por["premium"]["cenarios"][cen]["viavel"], cen)
        self.assertTrue(por["essencial"]["cenarios"]["realista"]["viavel"])
        # a conta da proposta: margem de IA = 1 − vídeos × custo ÷ preço
        c = por["pro"]["cenarios"]["realista"]
        esperado = (1 - Decimal(40) * Decimal(c["custo_anuncio_brl"]) / Decimal("99.90")) * 100
        self.assertAlmostEqual(float(c["margem_ia_franquia_cheia_pct"]), float(esperado), delta=0.6)

    def test_piloto_redesenhado_cabe_na_faixa_autorizavel(self):
        e = piloto.estimativa()
        self.assertTrue(e["cabe_na_faixa"], e["teto_brl"])     # Missão 7: o teto completo passa dos US$ 3,50 antigos
        self.assertEqual(e["cabe_no_alvo"], float(e["teto_usd"]) <= float(piloto.ALVO_USD))
        self.assertEqual(e["deposito_minimo_usd"], "10")
        self.assertEqual({x["fase"] for x in e["itens"]}, {1, 2})
        self.assertTrue(all(registro.VIDEO[m]["resolucao"] == "720p" for m in piloto.MODELOS))


class Vozes(unittest.TestCase):
    def test_vinte_e_uma_vozes_elevenlabs_com_categorias(self):
        eleven = [v for v in vozes.VOZES.values() if v["provedor"] == "elevenlabs"]
        self.assertEqual(len(eleven), 21)
        self.assertEqual(len({v["voz"] for v in eleven}), 21)          # nenhuma voz do provedor repetida
        for vid in vozes.VOZES:
            self.assertTrue(set(vozes.CATEGORIAS_DA_VOZ[vid]) <= set(vozes.CATEGORIAS), vid)


class Paleta(unittest.TestCase):
    """O laranja ("brasa") saiu da marca: nem nos tokens do app, nem no laboratório."""
    RAIZ = Path(__file__).resolve().parent.parent
    LARANJAS = ("#c4410f", "#ff6a33", "#b23b0d", "#6a3df5", "#ff3d71")

    def test_sem_laranja_nos_estilos(self):
        arquivos = [self.RAIZ / "frontend/src/styles/globals.css", self.RAIZ / "web/laboratorio/base.css",
                    self.RAIZ / "web/laboratorio/lab.css", self.RAIZ / "web/laboratorio/index.html",
                    self.RAIZ / "frontend/src/components/brand/Logo.tsx"]
        for a in arquivos:
            texto = a.read_text(encoding="utf-8").lower()
            for cor in self.LARANJAS:
                self.assertNotIn(cor, texto, f"{cor} em {a.name}")
        self.assertNotIn("gradient", (self.RAIZ / "web/laboratorio/base.css").read_text(encoding="utf-8"))


class ProntidaoNoLaboratorio(unittest.TestCase):
    def test_estados_separados_e_sem_valor_de_chave(self):
        import laboratorio
        modelos = [{**registro.resumo_video(m), "estado": registro.estado(m, {}, set(), set(), None, None),
                    "planos": [p["nome"] for p in planos.todos().values() if m in p["video_modelos"]]}
                   for m in registro.VIDEO]
        with unittest.mock.patch.dict(os.environ, {"FAL_KEY": "", "RUNWARE_API_KEY": "segredo-de-teste-123"}):
            linhas = {x["id"]: x for x in laboratorio.prontidao_provedores({}, modelos)}
        self.assertEqual(set(linhas), set(registro.PROVEDORES))
        for x in linhas.values():
            self.assertEqual(list(x["estados"]), ["implementado", "configurado", "autenticado", "com_saldo",
                                                  "testado", "aprovado"])
            self.assertFalse(x["estados"]["testado"] or x["estados"]["aprovado"])   # nada gerado de verdade
        self.assertFalse(linhas["fal"]["estados"]["configurado"])
        self.assertTrue(linhas["runware"]["estados"]["configurado"])
        self.assertNotIn("segredo-de-teste-123", repr(linhas))                      # o valor nunca sai
        self.assertGreater(linhas["fal"]["em_planos"], 0)

    def test_avaliacoes_dos_clientes_agregadas_por_modo(self):
        import laboratorio
        a = laboratorio.avaliacoes_clientes()            # outros testes deste arquivo podem ter avaliado vídeos
        self.assertEqual(a["total"], sum(g["n"] for g in a["por_modo"]))
        for g in a["por_modo"] + a["por_modelo"]:
            self.assertTrue(1 <= g["media"] <= 5)
            self.assertTrue(all(isinstance(n, int) and n > 0 for n in g["problemas"].values()))


if __name__ == "__main__":
    unittest.main()
