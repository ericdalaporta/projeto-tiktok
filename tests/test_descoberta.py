"""Análise de perfil e radar de produtos (Missão 7, fases 4 e 5): estatística determinística, recomendações com o
porquê, dados fictícios sempre rotulados e nada para cliente real enquanto não houver fonte oficial/licenciada."""
import unittest

from tests.test_area_cliente import Base

import financeiro
import perfil
import radar


class Analise(unittest.TestCase):
    def test_deterministica_e_rotulada(self):
        a, b = perfil.demonstracao(), perfil.demonstracao()
        self.assertEqual(a, b)
        self.assertTrue(all(v["id"].startswith("demo-") for v in a))
        r = perfil.analisar(a)
        self.assertTrue(r["suficiente"])
        self.assertEqual(r, perfil.analisar(a))

    def test_poucos_videos_nao_geram_conclusao(self):
        r = perfil.analisar(perfil.demonstracao(n=4))
        self.assertFalse(r["suficiente"])

    def test_recomendacao_explica_com_numeros_e_confianca(self):
        r = perfil.analisar(perfil.demonstracao())
        for rec in r["recomendacoes"]:
            self.assertTrue(rec["porque"])
            self.assertIn(rec["confianca"], ("baixa", "média", "—"))
        horario = next(x for x in r["recomendacoes"] if "à" in x["titulo"] or "horários" in x["titulo"])
        self.assertIn("correlação", horario["porque"])

    def test_grupo_pequeno_nao_recomenda(self):
        vs = [{"id": str(i), "titulo": "", "publicado": 1_765_000_000 + i * 86400, "duracao_s": 10,
               "views": 100 + i, "likes": 5, "comments": 1, "shares": 1} for i in range(6)]
        r = perfil.analisar(vs)                         # todos no mesmo horário: não dá para comparar
        self.assertTrue(any(x["titulo"].startswith("Ainda não dá para comparar horários") for x in r["recomendacoes"]))

    def test_sem_recomendacao_de_duracao_e_com_totais_do_mes(self):
        r = perfil.analisar(perfil.demonstracao())
        self.assertFalse(any("durações" in x["titulo"] or "vídeos de" in x["titulo"] for x in r["recomendacoes"]))
        self.assertNotIn("por_duracao", r)
        m = r["ultimos_30_dias"]
        vs = perfil.demonstracao()
        fim = max(v["publicado"] for v in vs)
        self.assertEqual(m["views"], sum(v["views"] for v in vs if v["publicado"] > fim - perfil.JANELA))
        self.assertTrue(all(m[k] >= 0 for k in ("likes", "comments", "shares")))
        self.assertIsInstance(m["variacao_views_pct"], int)

    def test_mediana_resiste_a_um_viral(self):
        vs = [{"id": str(i), "titulo": "", "publicado": 1_765_000_000 + i * 86400, "duracao_s": 10,
               "views": 100, "likes": 5, "comments": 1, "shares": 1} for i in range(9)]
        vs.append({**vs[0], "id": "viral", "views": 1_000_000})
        r = perfil.analisar(vs)
        self.assertEqual(r["mediana_views"], 100)
        self.assertEqual(r["destaques"][0]["id"], "viral")


class Radar(unittest.TestCase):
    """Missão 10: a demonstração não tem métrica inventada (comissão, nota, vendas, tendência), só exemplo rotulado."""

    def test_busca_filtra_e_ordena(self):
        f = radar.Demonstracao()
        self.assertTrue(all(x["categoria"] == "moda" for x in f.buscar(categoria="moda")))
        self.assertEqual([x["id"] for x in f.buscar(q="GARRAFA termica")], ["garrafa-termica"])  # sem acento/caixa
        barato = f.buscar(ordem="preco")
        self.assertEqual(barato, sorted(barato, key=lambda x: (x["preco_num"], radar._norm(x["nome"]))))
        self.assertTrue(all(x["demonstracao"] and x["preco_exemplo"] for x in f.buscar()))
        self.assertTrue(all(x["modo_sugerido"] == ("moda" if x["categoria"] == "moda" else "pov_review") for x in f.buscar()))
        for x in f.buscar():
            self.assertFalse({"comissao_pct", "avaliacao", "indice_vendas", "tendencia"} & set(x))

    def test_detalhe_sugere_modo_e_nao_inventa_marca(self):
        d = radar.Demonstracao().detalhe("vestido-midi")
        self.assertEqual(d["modo_sugerido"], "moda")
        self.assertIn("foto real", " ".join(d["ideias"]))
        self.assertIsNone(radar.Demonstracao().detalhe("nao-existe"))

    def test_fontes_reais_dizem_por_que_estao_bloqueadas(self):
        reais = [x for x in radar.FONTES if x["id"] != "demonstracao"]
        self.assertTrue(reais and all(not x["disponivel"] and x["motivo"] for x in reais))


class Rotas(Base):
    def test_demonstracao_ve_dados_rotulados(self):
        self.preparar()
        r = self.cliente("GET", "/api/c/perfil/analise").json()
        self.assertTrue(r["disponivel"] and r["demonstracao"])
        self.assertIn("fictícios", r["aviso"])
        self.assertEqual(r["seguidores"], perfil.SEGUIDORES_DEMO)
        p = self.cliente("GET", "/api/c/radar?categoria=casa").json()
        self.assertTrue(p["demonstracao"] and p["produtos"])
        self.assertEqual(self.cliente("GET", "/api/c/radar/garrafa-termica").json()["produto"]["id"], "garrafa-termica")
        self.assertEqual(self.cliente("GET", "/api/c/radar/xyz").status_code, 404)

    def test_cliente_real_nao_recebe_numero_inventado(self):
        self.preparar()
        cid = self.c.cookies.get("tss_cliente") or next(iter(self.c.cookies.values()))
        with financeiro.transacao() as con:
            con.execute("UPDATE clientes SET simulado = 0 WHERE id = ?", (cid,))
        r = self.cliente("GET", "/api/c/perfil/analise").json()
        self.assertFalse(r["disponivel"])
        self.assertNotIn("analise", r)
        self.assertNotIn("seguidores", r)
        p = self.cliente("GET", "/api/c/radar").json()
        self.assertFalse(p["disponivel"])
        self.assertNotIn("produtos", p)


if __name__ == "__main__":
    unittest.main()
