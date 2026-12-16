"""Entendimento do produto, categorias, risco visual e conferência do roteiro (direcao.py) e a ligação com o fluxo de
criação. Determinístico; nenhuma chamada externa (o modelo de texto é simulado)."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402
import direcao  # noqa: E402

RAM = {"nome": "memória RAM", "categoria": "memória RAM", "caracteristicas": ["A68A"],
       "aparencia": "dois módulos retangulares prateados com contatos dourados nas laterais e logotipo preto no centro"}
SERUM = {"nome": "sérum facial", "categoria": "skincare", "aparencia": "frasco de vidro âmbar com conta-gotas e rótulo branco",
         "marca_visivel": "rótulo 'Lumi' na frente"}
TENIS = {"nome": "tênis casual", "categoria": "tênis", "aparencia": "tênis branco de couro com solado bege"}
ORGANIZADOR = {"nome": "organizador de gaveta", "categoria": "organizador", "aparencia": "bandeja plástica branca",
               "caracteristicas": ["6 compartimentos"]}
ALMOFADA = {"nome": "almofada", "categoria": "decoração", "aparencia": "almofada bege lisa"}


def _v(produto, info="", **extra):
    return {"id": "t", "modo": "gratuito", "duracao": 15, "produto": dict(produto), "info": info, **extra}


def _cenas(*falas, telas=None):
    telas = telas or [""] * len(falas)
    return {"cenas": [{"narracao": f, "texto_tela": t} for f, t in zip(falas, telas)]}


def _tipos(itens, gravidade=None):
    return [x["tipo"] for x in itens if gravidade is None or x["gravidade"] == gravidade]


class Categorias(unittest.TestCase):
    def test_reconhece_categorias_diferentes(self):
        casos = {"hardware": RAM, "cosmeticos": SERUM, "calcados": TENIS, "organizacao": ORGANIZADOR,
                 "decoracao": ALMOFADA, "utensilios": {"nome": "garrafa térmica", "categoria": "garrafa"},
                 "ferramentas": {"nome": "parafusadeira", "categoria": "ferramenta"},
                 "roupas": {"nome": "vestido midi", "categoria": "vestido"},
                 "geral": {"nome": "objeto azul", "categoria": ""}}
        for esperado, p in casos.items():
            self.assertEqual(direcao.classificar(p), esperado, p["nome"])
        self.assertEqual(len(direcao.CATEGORIAS), 13)

    def test_orientacao_e_conhecimento_nao_molde(self):
        texto = direcao.orientacao(RAM)
        self.assertIn("hardware", texto)
        self.assertIn("capacidade", texto)            # o que a IA costuma inventar nesta categoria


class RiscoVisual(unittest.TestCase):
    def test_ram_e_alto_por_conectores_logo_e_pecas_repetidas(self):
        r = direcao.risco_visual(RAM)
        self.assertEqual(r["nivel"], "alto")
        for k in ("conectores", "texto", "repetidos"):
            self.assertIn(k, r["motivos"])

    def test_almofada_lisa_e_baixo_e_riscos_da_analise_contam(self):
        self.assertNotEqual(direcao.risco_visual(ALMOFADA)["nivel"], "alto")
        self.assertIn("transparente", direcao.risco_visual(dict(ALMOFADA, riscos_ia=["transparente"]))["motivos"])

    def test_instrucoes_de_preservacao_conforme_o_risco(self):
        t = direcao.instrucoes_de_risco(direcao.risco_visual(RAM))
        self.assertIn("Connector pins", t)
        self.assertIn("never redraw", t)
        self.assertIn("same number of identical items", t)


class ConferenciaDoRoteiro(unittest.TestCase):
    def test_roteiro_aprovado_da_ram_nao_tem_alegacao_grave(self):
        v = _v(RAM, info="Kit 2x memória RAM DDR4 Asgard, dissipador prateado")
        r = _cenas("PC lento? Veja esse kit de memória RAM DDR4 Asgard",
                   "Dois módulos com dissipador prateado e contatos dourados", "Confira cada detalhe desse kit de perto",
                   telas=["DDR4 Asgard", "2x DDR4", "Prateado"])
        itens = direcao.conferir_roteiro(v, r, criador.metas_de_fala(15, 3))
        self.assertEqual(_tipos(itens, "grave"), [])
        self.assertIn("duracao", _tipos(itens))        # 25 palavras para 15 s: fica curto
        self.assertIn("problema que sugere", " ".join(x["descricao"] for x in itens))

    def test_ram_especificacoes_e_desempenho_inventados(self):
        v = _v(RAM)
        r = _cenas("Seu PC voando. São 16GB a 3200 MHz e DDR4.", "Compatível com qualquer placa-mãe. Deixa tudo mais rápido.",
                   "Repare no acabamento.")
        graves = " | ".join(x["descricao"] for x in direcao.conferir_roteiro(v, r) if x["gravidade"] == "grave")
        for trecho in ("16gb", "3200 mhz", "ddr4", "compatibilidade", "desempenho"):
            self.assertIn(trecho, graves)
        self.assertNotIn("a68a", graves)

    def test_cosmetico_sem_resultado_clinico_textura_ou_depoimento(self):
        r = _cenas("Minha pele mudou em 7 dias.", "Textura leve que absorve rápido. Dermatologicamente testado.",
                   "Antes e depois.")
        tipos = " ".join(x["descricao"] for x in direcao.conferir_roteiro(_v(SERUM), r) if x["gravidade"] == "grave")
        for desc in ("depoimento", "textura", "clínica", "resultado prometido"):
            self.assertIn(desc, tipos)

    def test_calcado_conforto_so_com_dados(self):
        r = _cenas("Olha esse solado bege.", "Super confortável e dura anos.", "Repare no acabamento.")
        self.assertIn("alegacao", _tipos(direcao.conferir_roteiro(_v(TENIS), r), "grave"))
        apoiado = _v(dict(TENIS, beneficios=["confortável", "dura anos"]))
        self.assertNotIn("alegacao", _tipos(direcao.conferir_roteiro(apoiado, r), "grave"))

    def test_organizador_numero_de_compartimentos(self):
        ok = _cenas("Gaveta bagunçada?", "São 6 compartimentos para separar tudo.", "Repare no acabamento.")
        self.assertEqual(_tipos(direcao.conferir_roteiro(_v(ORGANIZADOR), ok), "grave"), [])
        extenso = _cenas("Gaveta bagunçada?", "Seis compartimentos para separar tudo.", "Repare no acabamento.")
        self.assertEqual(_tipos(direcao.conferir_roteiro(_v(ORGANIZADOR), extenso), "grave"), [])
        errado = _cenas("Gaveta bagunçada?", "São 8 compartimentos e 30 cm de largura.", "Repare no acabamento.")
        self.assertEqual(_tipos(direcao.conferir_roteiro(_v(ORGANIZADOR), errado), "grave"), ["numero_sem_apoio"] * 2)

    def test_desconto_so_com_preco_riscado_e_escassez_nunca(self):
        r = _cenas("Esse desconto é real?", "Últimas unidades, corre que acaba logo.", "Repare no acabamento.")
        sem = direcao.conferir_roteiro(_v(TENIS), r)
        self.assertIn("oferta ou desconto", " ".join(x["descricao"] for x in sem))
        com = direcao.conferir_roteiro(_v(dict(TENIS, preco="R$ 99", preco_original="R$ 149")), r)
        self.assertNotIn("oferta ou desconto", " ".join(x["descricao"] for x in com))
        self.assertIn("escassez", " ".join(x["descricao"] for x in com))

    def test_gancho_generico_longo_repeticao_e_chamada_errada(self):
        r = _cenas("Olha esse produto que todo mundo está comprando agora mesmo.", "Olha esse produto de novo.",
                   "Link na bio.", telas=["Oferta", "Oferta", ""])
        tipos = _tipos(direcao.conferir_roteiro(_v(TENIS), r))
        for t in ("gancho_longo", "gancho_generico", "repeticao", "texto_repetido", "chamada"):
            self.assertIn(t, tipos)

    def test_gancho_que_nao_cita_o_produto(self):
        r = _cenas("Você precisa ver isso.", "Solado bege e couro branco.", "Repare no acabamento.")
        self.assertIn("gancho_generico", _tipos(direcao.conferir_roteiro(_v(TENIS), r)))
        r = _cenas("Couro branco que combina com tudo.", "Solado bege.", "Repare no acabamento.")
        self.assertNotIn("gancho_generico", _tipos(direcao.conferir_roteiro(_v(TENIS), r)))


class CorrecoesSeguras(unittest.TestCase):
    def test_remove_chamada_sem_por_carrinho_e_so_frase_com_apoio_de_outra(self):
        v = _v(RAM)
        r = _cenas("Seu PC tem 16GB?", "Dois módulos prateados. São 16GB de pura velocidade.",
                   "Olha o acabamento. Chama no direct.", telas=["16GB", "", "link na bio"])
        feitas = direcao.corrigir_roteiro(r, direcao.conferir_roteiro(v, r))
        self.assertEqual(r["cenas"][0]["narracao"], "Seu PC tem 16GB?")          # o gancho nunca é mudado sozinho
        self.assertEqual(r["cenas"][0]["texto_tela"], "")
        self.assertEqual(r["cenas"][1]["narracao"], "Dois módulos prateados.")
        self.assertEqual(r["cenas"][2]["narracao"], "Olha o acabamento.")        # a chamada sai; nada entra no lugar
        self.assertEqual(r["cenas"][2]["texto_tela"], "")
        self.assertNotRegex(str(r).lower(), r"carrinh|cart|direct|link")
        self.assertTrue(feitas)

    def test_cena_de_uma_frase_fica_e_continua_apontada(self):
        v = _v(RAM)
        r = _cenas("Kit prateado.", "São 16GB.", "Repare nos contatos.")
        direcao.corrigir_roteiro(r, direcao.conferir_roteiro(v, r))
        self.assertEqual(r["cenas"][1]["narracao"], "São 16GB.")
        self.assertIn("numero_sem_apoio", _tipos(direcao.conferir_roteiro(v, r), "grave"))


class AcaoECamera(unittest.TestCase):
    def test_produto_de_risco_alto_sem_giro_nem_instalacao(self):
        cenas = [{"tipo": "ia", "camera": "orbit", "movimento": "The hand rotates the modules 360 degrees to reveal the back"},
                 {"tipo": "ia", "camera": "push_in", "movimento": "The hand inserts them into the motherboard slot"},
                 {"tipo": "foto", "camera": "orbit", "movimento": "spins"}]
        mud = direcao.ajustar_cenas(cenas, direcao.risco_visual(RAM), RAM["aparencia"])
        self.assertEqual(cenas[0]["movimento"], direcao.SEGURA)
        self.assertIn("360", cenas[0]["movimento_original"])
        self.assertEqual(cenas[1]["movimento"], direcao.SEGURA)
        self.assertIn(cenas[0]["camera"], direcao.CAMERAS_PERMITIDAS["alto"])
        self.assertNotEqual(cenas[0]["camera"], cenas[1]["camera"])
        self.assertEqual(cenas[2]["movimento"], "spins")                # cena de foto: nada a mudar
        self.assertEqual({m["cena"] for m in mud}, {1, 2})

    def test_cosmetico_nao_despeja_produto(self):
        cenas = [{"tipo": "ia", "camera": "push_in", "movimento": "The hand pours drops of the serum onto the palm"}]
        direcao.ajustar_cenas(cenas, direcao.risco_visual(SERUM), SERUM["aparencia"])
        self.assertEqual(cenas[0]["movimento"], direcao.SEGURA)

    def test_risco_baixo_mantem_a_direcao(self):
        cenas = [{"tipo": "ia", "camera": "orbit", "movimento": "The hand turns the cushion to show its side"}]
        r = {"nivel": "baixo", "motivos": [], "explicacao": []}
        self.assertEqual(direcao.ajustar_cenas(cenas, r), [])
        self.assertEqual(cenas[0]["camera"], "orbit")


class FluxoDeCriacao(unittest.TestCase):
    def _roteiro(self, falas):
        return {"estrategia": "detalhe", "angulo": "a", "continuidade": "same desk",
                "ganchos_considerados": ["Contato dourado? (detalhe)", "Seu setup (situação)"],
                "cenas": [{"narracao": f, "ia": True, "camera": "orbit", "movimento": "The hand rotates it 360 degrees"}
                          for f in falas]}

    def _escrever(self, mid, respostas):
        v = _v(RAM)
        chamadas = []

        async def falso(v_, cookies, opcao, prompt, etapa, *a, **k):
            chamadas.append(prompt)
            return respostas[len(chamadas) - 1]
        with patch.object(criador, "perguntar", side_effect=falso), \
                patch.object(criador, "config", return_value={"modo": "gratuito"}):
            asyncio.run(criador.escrever_roteiro(v, {}, {"texto": {"id": mid}}))
        return v, chamadas

    LONGO = ("Contato dourado brilhando assim? Repare no acabamento de cada módulo prateado.",
             "Dois módulos lado a lado na mão. O dissipador prateado cobre toda a placa verde.",
             "O logotipo preto fica bem no centro. Repare no brilho de cada contato da placa.")

    def test_gratuito_pede_correcao_quando_ha_alegacao_sem_apoio(self):
        ruim = list(self.LONGO)
        ruim[1] = "Dois módulos de 16GB. Seu PC fica muito mais rápido com eles na placa verde."
        v, chamadas = self._escrever("m:free", [self._roteiro(ruim), self._roteiro(self.LONGO)])
        self.assertEqual(len(chamadas), 2)
        self.assertIn("não aparece nos dados", chamadas[1])
        self.assertIn("Categoria reconhecida: hardware", chamadas[0])
        self.assertIn("ganchos_considerados", chamadas[0])
        self.assertNotIn('"orbit"', chamadas[0])                   # câmeras fora do risco alto nem são oferecidas
        self.assertEqual(v["roteiro"]["cenas"][1]["narracao"], self.LONGO[1])
        self.assertEqual(len(v["roteiro"]["ganchos_considerados"]), 2)
        cena1 = v["roteiro"]["cenas"][0]
        self.assertEqual(cena1["movimento"], direcao.SEGURA)        # giro de 360° trocado em produto de risco alto
        self.assertIn(cena1["camera"], direcao.CAMERAS_PERMITIDAS["alto"])
        self.assertTrue(any(a["tipo"] == "acao_ajustada" for a in v["roteiro"]["ajustes"]))

    def test_pago_nao_chama_de_novo_mas_corrige_o_que_da(self):
        ruim = list(self.LONGO)
        ruim[1] = "Dois módulos prateados lado a lado. São 16GB de memória na placa verde."
        v, chamadas = self._escrever("google/gemini-3.1-flash-lite", [self._roteiro(ruim)])
        self.assertEqual(len(chamadas), 1)
        self.assertEqual(v["roteiro"]["cenas"][1]["narracao"], "Dois módulos prateados lado a lado.")
        out = criador.publico(v)
        self.assertEqual([x for x in out["validacao"] if x["gravidade"] == "grave"], [])
        self.assertEqual(out["entendimento"]["categoria"], "hardware")
        self.assertEqual(out["entendimento"]["risco"]["nivel"], "alto")

    def test_publico_reconfere_depois_da_edicao(self):
        v, _ = self._escrever("google/gemini-3.1-flash-lite", [self._roteiro(self.LONGO)])
        v["roteiro"]["cenas"][2]["narracao"] = "Últimas unidades, só hoje."
        self.assertIn("alegacao", _tipos(criador.publico(v)["validacao"], "grave"))


class PromptDeVideo(unittest.TestCase):
    def _v(self):
        c = {"id": "a", "quadro": "produto", "movimento": "The hand tilts the modules", "camera": "push_in", "cena": ""}
        v = _v(RAM, roteiro={"estilo": "maos", "cenas": [c]}, produto_img="/p.png", quadro_base="/q.png")
        return v, c

    def test_preservacao_pelo_risco_sem_mudar_a_assinatura(self):
        v, c = self._v()
        e = {"plano": {"ia_max": 3, "clipe": 4}}
        antes = criador.assinatura_cena(v, c, e)
        p = criador.prompt_video(v, c, 0, {"id": "minimax-h3"})
        self.assertIn("Connector pins", p)
        self.assertLessEqual(len(p), 1800)
        self.assertEqual(criador.assinatura_cena(v, c, e), antes)   # clipes já feitos continuam atuais

    def test_correcao_pedida_entra_no_prompt_e_na_assinatura(self):
        v, c = self._v()
        e = {"plano": {"ia_max": 3, "clipe": 4}}
        antes = criador.assinatura_cena(v, c, e)
        c["correcao"] = ["forma", "marca", "maos", "salto", "cor"]
        for fam in ("minimax-h3", "ltx-2.5", "veo3", "kling"):
            p = criador.prompt_video(v, c, 0, {"id": fam})
            self.assertIn("One slow continuous camera move", p)
            self.assertLessEqual(len(p), 1800)
            self.assertTrue(p.rstrip().endswith((".", "grading.")), fam)   # nada cortado no meio
        self.assertNotEqual(criador.assinatura_cena(v, c, e), antes)


if __name__ == "__main__":
    unittest.main()
