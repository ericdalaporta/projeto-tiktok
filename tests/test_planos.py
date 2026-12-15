"""Registro de modelos e planos: cobrança mínima por clipe, frescor do preço, licença, as oito etapas, o mínimo de
10 s de vídeo gerado, a escolha determinística do modelo (sem troca para mais caro) e o simulador em Decimal."""
import os
import sys
import tempfile
import time
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import financeiro  # noqa: E402
import planos  # noqa: E402
import registro  # noqa: E402
import simulador  # noqa: E402

LONGCAT480 = "fal-ai/longcat-video/distilled/image-to-video/480p"
LONGCAT720 = "fal-ai/longcat-video/distilled/image-to-video/720p"
MISCHIEF = "tbc/mischief-1/image-to-video"
MISCHIEF480 = "tbc/mischief-1/image-to-video@480p"
WAN = "fal-ai/wan/v2.2-a14b/image-to-video/turbo"
HAILUO = "fal-ai/minimax/hailuo-02-fast/image-to-video"
KLING = "fal-ai/kling-video/v2.5-turbo/standard/image-to-video"


class Cobranca(unittest.TestCase):
    def test_duracao_fixa_cobra_o_clipe_aceito_mais_proximo_para_cima(self):
        self.assertEqual(registro.custo_clipe(MISCHIEF, 4.0)["cobrado_s"], 5.0)       # 3 ou 5 s: paga 5
        self.assertEqual(registro.custo_clipe(MISCHIEF, 4.0)["usd"], Decimal("0.05"))
        self.assertEqual(registro.custo_clipe(MISCHIEF480, 4.0)["usd"], Decimal("0.025"))
        self.assertEqual(registro.custo_clipe(HAILUO, 5.0)["cobrado_s"], 6.0)          # 6 ou 10 s: paga 6
        self.assertEqual(registro.custo_clipe(HAILUO, 5.0)["usd"], Decimal("0.102"))

    def test_cena_maior_que_o_maximo_paga_um_clipe_so(self):
        c = registro.custo_clipe(MISCHIEF, 9.0)
        self.assertEqual((c["entregue_s"], c["usd"]), (5.0, Decimal("0.05")))
        self.assertAlmostEqual(registro.cobertura(MISCHIEF, 9.0), 5.75)               # o resto da cena é foto

    def test_quadros_cobram_so_o_que_a_cena_usa_com_minimo(self):
        c = registro.custo_clipe(LONGCAT480, 5.0)
        self.assertEqual(c["cobrado_s"], 5.0)
        self.assertEqual(c["usd"], Decimal("0.025"))
        minimo = registro.custo_clipe(LONGCAT480, 0.5)                                  # mínimo de 17 quadros
        self.assertAlmostEqual(minimo["cobrado_s"], 17 / 15)

    def test_por_video_e_base_mais_extra(self):
        self.assertEqual(registro.custo_clipe(WAN, 2.0)["usd"], Decimal("0.10"))        # vídeo inteiro, mesmo curto
        self.assertEqual(registro.custo_clipe(KLING, 7.0)["usd"], Decimal("0.42"))      # 10 s: 0,21 + 5 × 0,042

    def test_custo_por_segundo_e_faixa_economica(self):
        self.assertEqual(registro.custo_por_segundo(LONGCAT480), Decimal("0.0050"))
        self.assertTrue(registro.resumo_video(LONGCAT720)["faixa_economica"])
        self.assertFalse(registro.resumo_video("kling/v4/flash/image-to-video")["faixa_economica"])

    def test_voz_por_mil_caracteres(self):
        self.assertEqual(registro.custo_voz("elevenlabs/tts/eleven-v4-turbo", 300), Decimal("0.012"))
        self.assertEqual(registro.custo_voz("fal-ai/elevenlabs/tts/eleven-v3", 80), Decimal("0.008"))


class Estado(unittest.TestCase):
    VER = {registro.endpoint(m): {"estado": "active", "licenca": "commercial"} for m in registro.VIDEO}

    def estado(self, mid=LONGCAT480, ver=None, aprovados=None, testados=None, saldo=None, chave_ok=True, agora=None):
        with patch.dict(os.environ, {"FAL_KEY": "x"}):
            return registro.estado(mid, self.VER if ver is None else ver, {mid} if aprovados is None else aprovados,
                                   {mid} if testados is None else testados,
                                   {"valor": "5.00"} if saldo is None else saldo, chave_ok, agora)

    def test_pronto_so_com_as_oito_etapas(self):
        self.assertTrue(self.estado()["pronto_para_producao"])
        for falta in ({"aprovados": set()}, {"testados": set()}, {"saldo": {}}, {"chave_ok": None},
                      {"ver": {}}):
            with self.subTest(falta=falta):
                self.assertFalse(self.estado(**falta)["pronto_para_producao"])

    def test_sem_chave_no_servidor_nao_esta_configurado(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FAL_KEY", None)
            e = registro.estado(LONGCAT480, self.VER, {LONGCAT480}, {LONGCAT480}, {"valor": "5"}, True)
        self.assertFalse(e["configurado"]["ok"])
        self.assertFalse(e["pronto_para_producao"])

    def test_licenca_nao_comercial_bloqueia(self):
        ver = {**self.VER, registro.endpoint(LONGCAT480): {"estado": "active", "licenca": "personal"}}
        e = self.estado(ver=ver)
        self.assertFalse(e["uso_comercial"]["ok"])
        self.assertFalse(e["pronto_para_producao"])

    def test_preco_velho_deixa_de_valer(self):
        quando = time.mktime(time.strptime(registro.CONFERIDO, "%Y-%m-%d"))
        self.assertTrue(self.estado(agora=quando + 29 * 86400)["preco_conferido"]["ok"])
        e = self.estado(agora=quando + 31 * 86400)
        self.assertFalse(e["preco_conferido"]["ok"])
        self.assertFalse(e["pronto_para_producao"])

    def test_saldo_desconhecido_nunca_e_inventado(self):
        e = self.estado(saldo={})
        self.assertIn("desconhecido", e["com_saldo"]["motivo"])

    def test_retrato_do_catalogo_vai_junto_com_o_app(self):
        """O app lê providers/fal_verificado.json (o Docker e o instalador não levam docs/)."""
        import comercial
        ver = comercial.pesquisa()
        self.assertEqual(ver[registro.endpoint(LONGCAT480)]["licenca"], "commercial")
        self.assertEqual(ver[registro.endpoint(LONGCAT480)]["estado"], "active")


class Planos(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.p = patch.object(financeiro, "caminho", lambda: Path(self.pasta.name) / "f.db")
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.pasta.cleanup()

    def test_planos_experimentais(self):
        t = planos.todos()
        self.assertEqual([(p["preco_centavos"], p["videos_mes"], p["duracao_s"], p["min_generativo_s"],
                           p["resolucao_alvo"]) for p in t.values()],
                         [(5990, 30, 10, 10, "720p"), (9990, 40, 15, 15, "720p"), (19990, 60, 20, 20, "1080p")])
        # o Premium não cabe na meta com nenhum 1080p nativo: fica pendente, não é rebaixado em silêncio
        self.assertEqual([p["validacao"] for p in t.values()], ["experimental", "experimental", "pendente"])
        self.assertFalse(planos.para_cliente(t["premium"])["disponivel"])
        self.assertIsNone(planos.escolher_modelo(t["premium"], set(t["premium"]["video_modelos"]))[0])

    def test_nenhum_plano_abaixo_de_10_s_gerados(self):
        with self.assertRaises(ValueError):
            planos.salvar("essencial", {"min_generativo_s": 9})
        with self.assertRaises(ValueError):
            planos.salvar("essencial", {"video_modelos": ["modelo/que-nao-existe"]})
        self.assertEqual(planos.plano("essencial")["min_generativo_s"], 10)

    def test_edicao_do_plano_fica_salva(self):
        planos.salvar("pro", {"preco_centavos": 8990})
        self.assertEqual(planos.plano("pro")["preco_centavos"], 8990)

    def test_para_cliente_sem_nada_interno(self):
        texto = str([planos.para_cliente(p) for p in planos.todos().values()]).lower()
        for proibido in ("fal", "longcat", "mischief", "orcamento", "usd", "modelo", "eleven", "voz_modelo", "runware",
                         "pruna", "custo_alvo"):
            self.assertNotRegex(texto, rf"\b{proibido}\b")

    def test_escolha_deterministica_e_so_com_aprovado(self):
        p = planos.plano("pro")
        self.assertEqual(planos.escolher_modelo(p, set())[0], None)
        self.assertEqual(planos.escolher_modelo(p, {MISCHIEF})[0], MISCHIEF)
        self.assertEqual(planos.escolher_modelo(p, {LONGCAT720, MISCHIEF})[0], LONGCAT720)
        self.assertEqual(planos.escolher_modelo(p, {LONGCAT720, MISCHIEF}, prontos={MISCHIEF})[0], MISCHIEF)
        self.assertIsNone(planos.escolher_modelo(p, {LONGCAT480, MISCHIEF480})[0])        # 480p fora dos planos

    def test_nunca_cai_para_um_modelo_fora_da_lista_ou_acima_do_teto(self):
        p = planos.plano("essencial") | {"video_modelos": ["kling/v4/flash/image-to-video", LONGCAT480]}
        mid, motivo = planos.escolher_modelo(p, {"kling/v4/flash/image-to-video"})
        self.assertIsNone(mid)
        self.assertIn("acima do teto", motivo)
        self.assertIsNone(planos.escolher_modelo(planos.plano("essencial"), {KLING})[0])   # aprovado, mas fora da lista

    def test_resolucao_do_plano_e_regra_e_nao_enfeite(self):
        """Plano de 720p não aceita modelo de 480p na lista (nem como reserva) e a escolha nunca rebaixa."""
        with self.assertRaises(ValueError):
            planos.salvar("pro", {"video_modelos": [LONGCAT720, LONGCAT480]})
        with self.assertRaises(ValueError):
            planos.salvar("essencial", {"resolucao_alvo": "4k"})
        with self.assertRaises(ValueError):                                            # 480p saiu dos planos
            planos.salvar("essencial", {"video_modelos": [LONGCAT720, LONGCAT480]})
        with self.assertRaises(ValueError):                    # rascunho não conta como 1080p nativo
            planos.salvar("premium", {"video_modelos": ["runware/prunaai:p-video@1080p-rascunho"]})
        p = planos.plano("pro") | {"video_modelos": [LONGCAT480, LONGCAT720]}         # montado à mão, sem validar
        self.assertEqual(planos.escolher_modelo(p, {LONGCAT480, LONGCAT720})[0], LONGCAT720)
        mid, motivo = planos.escolher_modelo(p, {LONGCAT480})
        self.assertIsNone(mid)
        self.assertIn("abaixo da resolução do plano", motivo)
        for pl in planos.todos().values():
            self.assertTrue(all(planos.resolucao_ok(m, pl["resolucao_alvo"]) for m in pl["video_modelos"]), pl["id"])

    def test_cliente_nao_le_full_hd_nativo_onde_a_ia_e_ampliada(self):
        t = {pid: planos.para_cliente(p) for pid, p in planos.todos().items()}
        for pid in ("essencial", "pro"):
            self.assertNotIn("full hd", str(t[pid]).lower(), pid)
            self.assertIn("Arquivo final 1080×1920 (cenas criadas em 720p e ampliadas)", t[pid]["inclui"])
        self.assertIn("Arquivo final 1080×1920, cenas criadas em Full HD nativo", t["premium"]["inclui"])

    def test_custo_previsto_infinito_se_o_modelo_nao_cobre_o_minimo(self):
        p = planos.plano("premium") | {"video_modelos": [WAN]}
        self.assertFalse(planos.custo_previsto(p, LONGCAT720)["total_usd"].is_infinite())
        curto = planos.plano("essencial") | {"duracao_s": 45, "min_generativo_s": 45}   # 7 cenas de 6,4 s
        self.assertTrue(planos.custo_previsto(curto, MISCHIEF)["total_usd"].is_infinite())   # clipes de no máx. 5 s

    def test_custos_dos_planos_cabem_no_teto(self):
        for p in planos.todos().values():
            c = planos.custo_previsto(p, p["video_modelos"][0])
            if p["validacao"] == "pendente":            # o Premium não cabe: por isso está pendente
                self.assertGreater(c["total_micro"], p["orcamento_video_micro"], p["id"])
            else:                                        # 720p sem o quadro POV preparado (fora da meta de custo)
                self.assertLessEqual(c["total_micro"], p["orcamento_video_micro"], p["id"])
                self.assertEqual(p["quadro_pov_modelo"], "", p["id"])


class Simulador(unittest.TestCase):
    def test_custo_medido_no_piloto_substitui_a_tabela_e_diz_a_fonte(self):
        base = simulador.simular({})
        self.assertEqual((base["anuncio"]["fonte_video"], base["anuncio"]["fonte_voz"]),
                         ("tabela de preços", "tabela de preços"))
        medido = simulador.simular({"video_medido_usd": "0.08", "voz_medida_usd": "0.012", "taxa_refacao": "0.5"})
        self.assertEqual(medido["anuncio"]["fonte_video"], "medido no piloto")
        self.assertEqual(medido["anuncio"]["video_usd"], "0.0800")
        # sucesso = vídeo × (1 + refação) + voz + texto
        self.assertEqual(Decimal(medido["anuncio"]["sucesso_usd"]),
                         (Decimal("0.08") * Decimal("1.5") + Decimal("0.012") + Decimal("0.003")).quantize(Decimal("0.0001")))
        with self.assertRaises(ValueError):
            simulador.simular({"video_medido_usd": "-1"})

    def test_essencial_com_longcat_480p(self):
        r = simulador.simular(simulador.plano_para_entrada(planos.PADRAO["essencial"] | {"orcamento_video_micro": 1}, LONGCAT480))
        self.assertGreaterEqual(r["anuncio"]["gerado_s"], 10)
        self.assertLess(Decimal(r["anuncio"]["sucesso_usd"]), Decimal("0.20"))
        self.assertEqual([c["clientes"] for c in r["cenarios"]], [100, 1000, 10000])
        self.assertEqual(len(r["sensibilidade"]), 3)
        self.assertGreater(Decimal(r["margem_uso_medio_brl"]), Decimal(r["margem_uso_maximo_brl"]))

    def test_aumento_do_provedor_reduz_a_margem(self):
        base = simulador.simular({})
        caro = simulador.simular({"aumento_preco_provedor": "1"})
        self.assertLess(Decimal(caro["margem_uso_maximo_brl"]), Decimal(base["margem_uso_maximo_brl"]))

    def test_premissas_invalidas_e_minimo_gerado(self):
        with self.assertRaises(ValueError):
            simulador.simular({"generativo_s": 8})
        with self.assertRaises(ValueError):
            simulador.simular({"cotacao": "-1"})
        with self.assertRaises(ValueError):
            simulador.simular({"modelo_video": "nao/existe"})


if __name__ == "__main__":
    unittest.main()
