"""Erros claros em português, recuperação de produção interrompida, montagem que não se repete à toa, limite de
montagens simultâneas, limpeza de temporários, cache da profundidade e custo de créditos externos. Sem chamadas
externas: provedores e montagem são simulados."""
import asyncio
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("TSS_WEB", "1")              # o mesmo ambiente dos outros módulos (a suíte roda no modo web)
os.environ.setdefault("COTACAO_USD_BRL", "5.40")
os.environ.setdefault("VISAO_BAIXAR", "0")          # nunca baixa modelos durante os testes
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402
import erros  # noqa: E402
import hospedagem  # noqa: E402
import ias  # noqa: E402
import visao  # noqa: E402


class Erros(unittest.TestCase):
    def test_situacoes_dos_provedores(self):
        casos = {
            "Magic Hour: insufficient credits for this request": "saldo",
            "Payment required": "saldo",
            "429 Too Many Requests: rate limit exceeded": "limite",
            "RESOURCE_EXHAUSTED: quota exceeded for model": "limite",
            "The provider did not accept this key": "chave",
            "Could not reach the provider (connection reset)": "conexao",
            "The request timed out": "conexao",
            "Service unavailable, try later": "indisponivel",
            "The image was blocked by the safety filter": "imagem",
            "No video was returned": "geracao",
        }
        for msg, esperado in casos.items():
            self.assertEqual(erros.situacao(msg), esperado, msg)

    def test_ffmpeg_vira_arquivo_ou_processamento(self):
        self.assertEqual(erros.situacao("ffmpeg: [in#0] Error opening input\nInvalid data found when processing input"),
                         "arquivo")
        self.assertEqual(erros.situacao("ffmpeg: Conversion failed!"), "processamento")

    def test_status_sem_texto_conhecido(self):
        self.assertEqual(erros.situacao("upstream said no", 402), "saldo")
        self.assertEqual(erros.situacao("upstream said no", 429), "limite")
        self.assertEqual(erros.situacao("", 0), "")

    def test_mensagem_do_app_passa_igual(self):
        for msg in ("Faltam as cenas 2.", "Ouça e aprove a narração antes de montar o vídeo.",
                    "Espere a etapa atual terminar.", "Gere essas cenas antes", "Envie outra foto",
                    "A montagem demorou demais."):
            self.assertEqual(erros.amigavel(msg, 409), msg)

    def test_mensagem_traduzida_nao_tem_termo_tecnico(self):
        for chave, texto in erros.MENSAGENS.items():
            self.assertNotRegex(texto.lower(), r"api|http|stderr|exception|ffmpeg", chave)
            self.assertEqual(erros.situacao(texto), "", chave)     # já é do app: não é traduzida de novo

    def test_so_o_criador_traduz(self):
        import app
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from providers import ProviderError
        mini = FastAPI()
        mini.add_exception_handler(ProviderError, app.provider_error)

        @mini.get(criador.API + "/falha")
        async def falha_criador():
            raise ProviderError("429 Too Many Requests", 429)

        @mini.get("/api/outro/falha")
        async def falha_outro():
            raise ProviderError("429 Too Many Requests", 429)
        c = TestClient(mini)
        r = c.get(criador.API + "/falha")
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()["error"]["message"], erros.MENSAGENS["limite"])
        r = c.get("/api/outro/falha")
        self.assertIn("Too Many Requests", str(r.json()))


class Recuperacao(unittest.TestCase):
    def test_producao_interrompida_vira_aviso_claro(self):
        vid = "ab" * 16
        v = {"id": vid, "job": {"rodando": True, "etapa": "cenas"}, "sessao": hospedagem.sessao.get()}
        criador._arquivo(vid).write_text(__import__("json").dumps(v), "utf-8")
        try:
            lido = criador.carregar(vid)
            self.assertFalse(lido["job"]["rodando"])
            self.assertEqual(lido["job"]["erro"], criador.INTERROMPIDA)
            self.assertIn("sem nova cobrança", criador.INTERROMPIDA)
        finally:
            criador._arquivo(vid).unlink()


class MontagemSemRepetir(unittest.TestCase):
    def _v(self):
        c = {"id": "a", "narracao": "x", "tipo": "ia", "clipe": {"url": "/files/a.mp4"}}
        return {"id": "vi", "roteiro": {"cenas": [c]}, "narracao": {"url": "/n.mp3"}, "produto": {"nome": "p"},
                "render": {"url": "/files/r.mp4"}}

    def test_video_atual_nao_e_montado_de_novo(self):
        v = self._v()
        with patch.object(criador, "carregar", return_value=v), \
                patch.object(criador, "publico", side_effect=lambda x: {"aprovada": True, "atual": True, **x}), \
                patch.object(criador.library, "file_path", return_value=Path("r.mp4")), \
                patch.object(criador, "salvar") as salvar, patch.object(criador, "montar") as montar:
            r = asyncio.run(criador.montar_local("vi"))
        self.assertTrue(r["sem_mudanca"])
        montar.assert_not_called()
        salvar.assert_not_called()
        self.assertNotIn("vi", criador._dono)
        self.assertNotIn("vi", criador._running)

    def test_video_desatualizado_e_montado(self):
        v = self._v()

        async def montar(x):
            x["render"] = {"url": "/files/r2.mp4"}
        with patch.object(criador, "carregar", return_value=v), \
                patch.object(criador, "publico", side_effect=lambda x: {"aprovada": True, "atual": False, **x}), \
                patch.object(criador.library, "file_path", return_value=Path("r.mp4")), \
                patch.object(criador, "salvar"), patch.object(criador, "montar", side_effect=montar):
            async def rodar():
                r = await criador.montar_local("vi")
                await criador._running["vi"]
                return r
            r = asyncio.run(rodar())
        self.assertNotIn("sem_mudanca", r)
        self.assertEqual(v["render"]["url"], "/files/r2.mp4")


class LimiteDeMontagens(unittest.TestCase):
    def test_no_maximo_duas_ao_mesmo_tempo(self):
        agora, pico = [0], [0]

        async def falsa(_v):
            agora[0] += 1
            pico[0] = max(pico[0], agora[0])
            await asyncio.sleep(0.02)
            agora[0] -= 1

        async def rodar():
            criador._VAGAS_MONTAGEM = asyncio.Semaphore(2)    # um semáforo novo para este laço de eventos
            await asyncio.gather(*(criador.montar({}) for _ in range(5)))
        with patch.object(criador, "_montar", side_effect=falsa):
            asyncio.run(rodar())
        self.assertEqual(pico[0], 2)


class Temporarios(unittest.TestCase):
    def test_apaga_so_as_pastas_antigas_do_app(self):
        raiz = Path(tempfile.mkdtemp())
        velha = raiz / "criador-velha"
        nova = raiz / "criador-nova"
        alheia = raiz / "outro-programa"
        for d in (velha, nova, alheia):
            d.mkdir()
            (d / "x.txt").write_text("x")
        antigo = time.time() - 3 * 24 * 3600
        for d in (velha, alheia):
            os.utime(d, (antigo, antigo))
        self.assertEqual(criador.limpar_temporarios(raiz=raiz), 1)
        self.assertFalse(velha.exists())
        self.assertTrue(nova.exists())
        self.assertTrue(alheia.exists())

    def test_pasta_inexistente_nao_quebra(self):
        self.assertEqual(criador.limpar_temporarios(raiz=Path(tempfile.gettempdir()) / "nao-existe-xyz"), 0)


@unittest.skipUnless(visao.disponivel(), "camada de visão local não instalada")
class CacheDaProfundidade(unittest.TestCase):
    def setUp(self):
        import numpy as np       # modelos simulados: testa só o cache, sem baixar nem rodar a rede neural
        p1 = patch.object(visao, "profundidade", side_effect=lambda img: img[..., 0].astype(np.float32) / 255)
        p2 = patch.object(visao, "mascara", return_value=None)
        p1.start(), p2.start()
        self.addCleanup(p1.stop)
        self.addCleanup(p2.stop)

    def test_reusa_e_invalida_quando_o_arquivo_muda(self):
        import cv2
        import numpy as np
        pasta = Path(tempfile.mkdtemp())
        foto = pasta / "p.png"
        img = np.zeros((64, 48, 3), np.uint8)
        img[16:48, 12:36] = 200
        cv2.imwrite(str(foto), img)
        visao._MAPAS.clear()
        chamadas = []
        original = visao._mapas_da_foto

        def contar(*a, **k):
            chamadas.append(a)
            return original(*a, **k)
        with patch.object(visao, "_mapas_da_foto", side_effect=contar):
            q1 = visao.quadros_paralaxe(foto, 48, 64, 5, 0)
            q2 = visao.quadros_paralaxe(foto, 48, 64, 5, 1)
            self.assertEqual(len(chamadas), 1)                      # a segunda cena reusa
            self.assertTrue(np.array_equal(q1(2), visao.quadros_paralaxe(foto, 48, 64, 5, 0)(2)))
            self.assertIsNotNone(q2(0))
            img[0:8] = 90
            cv2.imwrite(str(foto), img)
            os.utime(foto, (time.time() + 5, time.time() + 5))
            visao.quadros_paralaxe(foto, 48, 64, 5, 0)
            self.assertEqual(len(chamadas), 2)                      # o arquivo mudou: calcula de novo
        self.assertLessEqual(len(visao._MAPAS), visao._MAPAS_MAX)


class CreditosExternos(unittest.TestCase):
    def test_estimativa_mostra_creditos_da_conta(self):
        video = {"provider_id": "magichour", "usd": 0.0, "unidade": "s", "id": "minimax-h3"}
        e = {"modo": "economico", "plano": ias.PLANO["economico"], "video": video}
        with patch.object(ias, "segundos_cobrados", side_effect=lambda o, s: float(round(s))):
            est = ias.estimar(e, 15)
        self.assertEqual(est["usd"], 0.0)                            # nada em reais...
        self.assertGreater(est["externo"], 0)                        # ...mas gasta créditos da conta
        self.assertEqual(est["externo_unidade"], "créditos Magic Hour")
        sem = ias.estimar({"modo": "economico", "plano": ias.PLANO["economico"]}, 15)
        self.assertEqual(sem["externo"], 0)


if __name__ == "__main__":
    unittest.main()
