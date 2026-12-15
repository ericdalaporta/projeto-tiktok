"""Validação offline dos pedidos de vídeo de cada família (Mischief, LongCat, Wan, Hailuo) contra o esquema público
conferido do fal (docs/pesquisa/fal_candidatos.json). Nada é enviado: o pedido é montado pelo mesmo caminho do app
(ias.esquema_de → ias.pedido_video → parâmetros fixos do registro) e conferido campo a campo. Sem rede, sem custo."""
import json
import os
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ias  # noqa: E402
import piloto  # noqa: E402
import planos  # noqa: E402
import registro  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
_PESQUISA = RAIZ / "docs" / "pesquisa" / "fal_candidatos.json"
# A imagem Docker não leva docs/ (.dockerignore): sem o esquema guardado, a conferência é pulada, não quebrada.
CANDIDATOS = json.loads(_PESQUISA.read_text("utf-8"))["modelos"] if _PESQUISA.exists() else {}
FAMILIAS = {"tbc/mischief-1/image-to-video@480p", "tbc/mischief-1/image-to-video",
            "fal-ai/longcat-video/distilled/image-to-video/480p", "fal-ai/longcat-video/distilled/image-to-video/720p",
            "wan/v2.6/image-to-video/flash", "fal-ai/minimax/hailuo-02-fast/image-to-video"}
CENAS_S = (2.4, 3.0, 4.2, 5.0, 5.6)


def esquema(mid: str) -> dict:
    """O esquema guardado, passado pelo mesmo conversor que o app usa para o OpenAPI do fal."""
    bruto = CANDIDATOS[registro.endpoint(mid)]
    api = {"paths": {"/" + registro.endpoint(mid): {"post": {"requestBody": {"content": {"application/json": {
        "schema": {"properties": bruto["campos"], "required": bruto["obrigatorios"]}}}}}}}}
    return ias.esquema_de(api)


def pedido(mid: str, segundos: float) -> tuple[dict, float]:
    esq = esquema(mid)
    entrada, cobrado = ias.pedido_video(esq, "prompt", "data:image/png;base64,AAAA", segundos, "")
    entrada.update({k: x for k, x in (registro.VIDEO[mid].get("parametros") or {}).items() if k in esq["campos"]})
    return entrada, cobrado


def em_producao() -> set:
    """Os modelos do fal que um plano ou o piloto podem pedir (o app só monta pedido de vídeo para o fal; os candidatos
    da Runware ficam fora da produção, ver test_runware_so_em_plano_pendente)."""
    usados = set(piloto.MODELOS)
    for p in planos.todos().values():
        usados |= set(p["video_modelos"])
    return {m for m in usados if registro.provedor(m) == "fal"}


class ForaDaProducao(unittest.TestCase):
    def test_runware_so_em_plano_pendente(self):
        """Modelo de outro provedor (sem pedido de vídeo montado no app) só pode estar num plano pendente de validação,
        que o cliente não consegue assinar."""
        for p in planos.todos().values():
            fora = [m for m in p["video_modelos"] if registro.provedor(m) != "fal"]
            if fora:
                self.assertEqual(p["validacao"], "pendente", p["id"])
        self.assertTrue(all(registro.provedor(m) == "fal" for m in piloto.MODELOS))


@unittest.skipUnless(CANDIDATOS, "docs/pesquisa/fal_candidatos.json ausente (imagem Docker)")
class PedidosValidos(unittest.TestCase):
    def test_todo_modelo_de_plano_ou_do_piloto_monta_pedido(self):
        """Um modelo na lista de um plano que não consegue montar o pedido é uma opção morta (era o Wan 2.2 Turbo)."""
        for mid in sorted(em_producao() | FAMILIAS):
            with self.subTest(mid):
                for s in CENAS_S:
                    pedido(mid, s)

    def test_campos_e_valores_aceitos_pelo_esquema(self):
        for mid in sorted(em_producao() | FAMILIAS):
            esq = esquema(mid)
            c = esq["campos"]
            for s in CENAS_S:
                with self.subTest(mid=mid, segundos=s):
                    entrada, _ = pedido(mid, s)
                    self.assertLessEqual(set(entrada), set(c), "campo que o modelo não conhece")
                    self.assertLessEqual(set(esq["obrigatorios"]), set(entrada))
                    for k, x in entrada.items():
                        spec = c[k]
                        if spec.get("enum"):
                            self.assertIn(x, spec["enum"], k)
                        if spec.get("min") is not None and isinstance(x, (int, float)) and not isinstance(x, bool):
                            self.assertGreaterEqual(x, spec["min"], k)
                            self.assertLessEqual(x, spec["max"], k)

    def test_resolucao_pedida_e_a_do_registro_e_a_cobrada(self):
        """Mischief 480p pede 480p (US$ 0,005/s): sem o parâmetro do registro iria a 720p, pelo dobro."""
        for mid in sorted(em_producao() | FAMILIAS):
            entrada, _ = pedido(mid, 4.2)
            if "resolution" in entrada:
                self.assertEqual(str(entrada["resolution"]).lower(), registro.VIDEO[mid]["resolucao"], mid)
        self.assertEqual(pedido("tbc/mischief-1/image-to-video@480p", 4.2)[0]["resolution"], "480p")

    def test_sem_audio_do_modelo_e_sem_reescrita_do_pedido(self):
        """A narração é nossa (áudio do modelo custa mais) e o pedido é a direção final: o provedor não o reescreve."""
        for mid in sorted(em_producao() | FAMILIAS):
            entrada, _ = pedido(mid, 4.2)
            for k in ias.CAMPOS_AUDIO + ias.CAMPOS_REESCRITA:
                if k in esquema(mid)["campos"]:
                    self.assertIs(entrada[k], False, f"{mid}: {k}")
        self.assertIs(pedido("wan/v2.6/image-to-video/flash", 5)[0]["enable_prompt_expansion"], False)

    def test_segundos_cobrados_batem_com_a_tabela_de_custo(self):
        """O pedido e a estimativa de custo (que reserva o orçamento) contam os mesmos segundos."""
        for mid in sorted(em_producao() | FAMILIAS):
            for s in CENAS_S:
                with self.subTest(mid=mid, segundos=s):
                    _, cobrado = pedido(mid, s)
                    tabela = registro.custo_clipe(mid, s)
                    self.assertAlmostEqual(float(cobrado), float(tabela["entregue_s"]), places=3)
                    self.assertGreaterEqual(Decimal(str(cobrado)) * registro.custo_por_segundo(mid),
                                            tabela["usd"] - Decimal("0.0001"))

    def test_longcat_pede_quadros_na_taxa_do_preco(self):
        entrada, cobrado = pedido("fal-ai/longcat-video/distilled/image-to-video/480p", 4.2)
        self.assertEqual((entrada["fps"], entrada["num_frames"]), (15, 63))
        self.assertNotIn("duration", entrada)
        entrada, _ = pedido("fal-ai/longcat-video/distilled/image-to-video/720p", 4.2)
        self.assertEqual((entrada["fps"], entrada["num_frames"]), (30, 126))

    def test_duracoes_fixas_arredondam_para_cima(self):
        self.assertEqual(pedido("tbc/mischief-1/image-to-video@480p", 4.2)[0]["duration"], 5)
        self.assertEqual(pedido("tbc/mischief-1/image-to-video@480p", 2.4)[0]["duration"], 3)
        self.assertEqual(pedido("fal-ai/minimax/hailuo-02-fast/image-to-video", 5.6)[0]["duration"], "6")

    def test_wan_turbo_fica_fora_dos_planos(self):
        wan = "fal-ai/wan/v2.2-a14b/image-to-video/turbo"
        self.assertNotIn(wan, em_producao())
        with self.assertRaises(ias.Incompativel):
            pedido(wan, 4.2)


class PedidoEmIngles(unittest.TestCase):
    def test_identidade_do_produto_vai_em_ingles_quando_a_analise_traz(self):
        import criador
        p = {"nome": "Garrafa", "aparencia": "garrafa azul fosca", "aparencia_en": "matte blue bottle",
             "marca_visivel": "logo 'AQUA' na tampa", "marca_visivel_en": "'AQUA' logo on the lid"}
        t = criador._identidade({"produto": p})
        self.assertIn("matte blue bottle", t)
        self.assertIn("'AQUA' logo on the lid", t)
        self.assertNotIn("garrafa azul", t)
        antigo = criador._identidade({"produto": {"nome": "Garrafa", "aparencia": "garrafa azul fosca"}})
        self.assertIn("garrafa azul fosca", antigo)                     # projetos antigos continuam funcionando


if __name__ == "__main__":
    unittest.main()
