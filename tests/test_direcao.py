"""Direção criativa, prompts por modelo, duração do roteiro e revisão de qualidade. Nenhuma chamada externa."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402
import ias  # noqa: E402


def _video(estilo="pov_casa", **cena):
    c = {"id": "a", "quadro": "produto", "movimento": "The hand tilts the two RAM modules toward the light",
         "camera": "push_in", "enquadramento": "close-up", **cena}
    return {"id": "v1", "modo": "gratuito", "duracao": 15,
            "produto": {"nome": "memória RAM", "aparencia": "two silver RAM modules with gold contacts",
                        "marca_visivel": "'Asgard' engraved near the bottom of each heatsink"},
            "roteiro": {"estilo": estilo, "continuidade": "Dark carpet, soft daylight, the same right hand",
                        "cenas": [c]}}, c


class PromptsPorModelo(unittest.TestCase):
    def test_minimax_usa_comando_de_camera_e_trava_a_marca(self):
        v, c = _video()
        p = criador.prompt_video(v, c, 0, {"id": "minimax-h3"})
        self.assertIn("[Push in]", p)
        self.assertIn("Asgard", p)
        self.assertIn("UGC", p)
        self.assertIn("Dark carpet", p)
        self.assertLessEqual(len(p), 1800)

    def test_ltx_paragrafo_sem_colchetes_e_cinematico_sem_ugc(self):
        v, c = _video()
        p = criador.prompt_video(v, c, 0, {"id": "ltx-2.5"})
        self.assertNotIn("[", p)
        self.assertTrue(p.startswith("The hand tilts"))
        v, c = _video("cinematico")
        self.assertNotIn("UGC", criador.prompt_video(v, c, 0, {"id": "fal-ai/kling-video/v3/standard/image-to-video"}))

    def test_cena_antiga_sem_direcao_continua_atual(self):
        v, c = _video()
        for k in ("camera", "enquadramento"):
            c.pop(k)
        v["roteiro"].pop("continuidade")
        e = {"plano": {"ia_max": 3, "clipe": 4}}
        antes = criador._assina(c["movimento"], "", None, None, "pov_casa", v["produto"]["aparencia"],
                                criador.segundos_ia(v, 0, e))
        self.assertEqual(criador.assinatura_cena(v, c, e), antes)


class Roteiro(unittest.TestCase):
    def test_cameras_nao_se_repetem_em_sequencia(self):
        cenas = [{"camera": "push_in"}, {"camera": "push_in"}, {"camera": "inventada"}]
        criador.variar_cameras(cenas)
        self.assertTrue(all(c["camera"] in criador.CAMERAS for c in cenas))
        self.assertNotEqual(cenas[0]["camera"], cenas[1]["camera"])
        self.assertNotEqual(cenas[1]["camera"], cenas[2]["camera"])

    def test_metas_de_fala_para_15_segundos(self):
        por_cena, minimo, maximo = criador.metas_de_fala(15, 3)
        self.assertEqual(por_cena, 15)                # ~40 palavras ≈ 15 s de fala; pede um pouco a mais
        self.assertTrue(34 <= minimo < 41 < maximo <= 50)

    def _roteiro(self, palavras):
        fala = " ".join(["palavra"] * palavras)
        return {"estrategia": "demonstração", "angulo": "mostra o detalhe", "continuidade": "same desk",
                "cenas": [{"narracao": fala, "ia": True, "camera": "push_in", "movimento": "x"} for _ in range(3)]}

    def _escrever(self, mid, respostas):
        v = {"id": "v2", "modo": "gratuito", "duracao": 15, "estilo": "auto", "produto": {"nome": "garrafa"}}
        chamadas = []

        async def falso(v_, cookies, opcao, prompt, etapa, *a, **k):
            chamadas.append(prompt)
            return respostas[len(chamadas) - 1]
        with patch.object(criador, "perguntar", side_effect=falso), \
                patch.object(criador, "config", return_value={"modo": "gratuito"}):
            asyncio.run(criador.escrever_roteiro(v, {}, {"texto": {"id": mid}}))
        return v, chamadas

    def test_fala_curta_pede_outra_versao_so_no_gratuito(self):
        v, chamadas = self._escrever("google/gemma-4-31b-it:free", [self._roteiro(6), self._roteiro(11)])
        self.assertEqual(len(chamadas), 2)
        self.assertIn("só 18 palavras", chamadas[1])
        self.assertEqual(criador._palavras(v["roteiro"]["cenas"]), 33)
        self.assertEqual(v["roteiro"]["continuidade"], "same desk")
        _, chamadas = self._escrever("google/gemini-3.1-flash-lite", [self._roteiro(6)])
        self.assertEqual(len(chamadas), 1)            # modelo pago: nenhuma chamada além da reservada


class Revisao(unittest.TestCase):
    def test_nota(self):
        r = criador._nota_da_revisao({"nota": 8, "problemas": [{"tipo": "maos", "gravidade": "leve", "descricao": "x"}]})
        self.assertTrue(r["ok"])
        r = criador._nota_da_revisao({"nota": 9, "problemas": [{"tipo": "logo", "gravidade": "grave", "descricao": "y"}]})
        self.assertFalse(r["ok"])
        self.assertEqual(r["problemas"][0]["tipo"], "outro")
        self.assertFalse(criador._nota_da_revisao({"nota": "6"})["ok"])
        with self.assertRaises(criador.ProviderError):
            criador._nota_da_revisao({"nota": "?"})

    def _revisar(self, cena, resposta=None, erro=None):
        v, _ = _video()
        v["produto_img"] = "/files/ref.png"
        v["roteiro"]["cenas"] = [cena]

        async def quadros(*_a, **_k):
            return Path("revisao.png")

        async def modelo(*_a, **_k):
            return {"id": "m:free"}

        async def falso(*_a, **_k):
            if erro:
                raise erro
            return resposta
        with patch.object(criador, "quadros_para_revisao", side_effect=quadros), \
                patch.object(criador, "_modelo_revisao", side_effect=modelo), \
                patch.object(criador, "perguntar", side_effect=falso) as perguntar, \
                patch.object(criador.library, "file_path", side_effect=lambda u: Path(u)), \
                patch.object(criador, "salvar"):
            asyncio.run(criador.revisar_cena(v, cena, {}))
        return cena, perguntar

    def test_parecer_guardado_por_clipe(self):
        cena, _ = self._revisar({"clipe": {"url": "/files/c.mp4", "sig": "s1"}, "movimento": "turn"},
                                {"nota": 5, "problemas": [{"tipo": "marca", "gravidade": "grave",
                                                           "descricao": "logotipo reescrito"}], "resumo": "refaça"})
        self.assertEqual((cena["qc"]["sig"], cena["qc"]["estado"], cena["qc"]["ok"]), ("s1", "feita", False))

    def test_arquivo_da_pessoa_nao_e_revisado_e_falha_nao_derruba(self):
        cena, perguntar = self._revisar({"clipe": {"url": "/files/c.mp4", "sig": "s1", "arquivo": True}})
        self.assertNotIn("qc", cena)
        perguntar.assert_not_called()
        cena, _ = self._revisar({"clipe": {"url": "/files/c.mp4", "sig": "s2"}},
                                erro=criador.ProviderError("limite", 429))
        self.assertEqual(cena["qc"]["estado"], "indisponivel")


class CreditosExternos(unittest.TestCase):
    def test_magic_hour_pede_confirmacao(self):
        v = {"modo": "gratuito", "duracao": 15, "roteiro": {"estilo": "maos", "cenas": [
            {"id": str(i), "quadro": "produto", "movimento": "show", "tipo": "ia"} for i in range(3)]}}
        modelo = {"id": "minimax-h3", "provider_id": "magichour", "usd": 0.0, "duracoes": [float(s) for s in range(1, 61)],
                  "rotulo": "MiniMax H3 (Magic Hour)", "provedor": "Magic Hour"}
        e = {"plano": {"ia_max": 3, "clipe": 4.0}, "video": modelo}
        criador.preparar_clipes(v, e, [])
        t = criador.total(criador.plano(v, e, "video", []))
        self.assertEqual((t["creditos"], t["externo"], t["precisa_confirmar"]), (0, 3 * 4 * 24, True))
        with self.assertRaises(criador.hospedagem.Recusado):
            criador._reservar(v | {"id": "v3"}, "v3", e, criador.plano(v, e, "video", []), {})


    def test_saldo_magic_hour_insuficiente_recusa_antes_de_enviar(self):
        itens = [{"externo": 96}, {"externo": 96}, {"externo": 0}]
        e = {"video": {"provider_id": "magichour"}}

        async def saldo(_key):
            return 150
        with patch.object(criador.geradores, "saldo_magichour", side_effect=saldo), \
                patch.object(ias, "chave_de", return_value="k"):
            with self.assertRaises(criador.ProviderError) as erro:
                asyncio.run(criador._conferir_saldo_externo({}, e, itens))
            self.assertEqual(erro.exception.status, 402)
            asyncio.run(criador._conferir_saldo_externo({}, e, itens[:1]))     # 96 <= 150: segue


if __name__ == "__main__":
    unittest.main()
