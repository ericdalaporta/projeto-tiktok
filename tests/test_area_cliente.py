"""Área do cliente e laboratório pela API do app de verdade, com produção SIMULADA (local) e toda chamada a provedor
bloqueada: plano → pagamento simulado → 30 vídeos → foto → voz com prévia → resumo → uma confirmação → anúncio
pronto → 29 restantes → o dono vê o gasto simulado no razão. Também: nada técnico nas respostas do cliente,
pedido duplicado, falha que devolve o vídeo, produção real indisponível sem gastar e o laboratório fechado para
quem não está no computador. Banco, prévias e configuração em pastas temporárias."""
import asyncio
import os
import re
import struct
import sys
import tempfile
import time
import unittest
import zlib
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("TSS_WEB", "1")             # convenção dos testes; cada teste daqui força o app local
os.environ.setdefault("VISAO_BAIXAR", "0")
os.environ.setdefault("COTACAO_USD_BRL", "5.40")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app as aplicativo  # noqa: E402
import comercial  # noqa: E402
import criador  # noqa: E402
import financeiro  # noqa: E402
import geradores  # noqa: E402
import hospedagem  # noqa: E402
import ias  # noqa: E402
import library  # noqa: E402
import limites  # noqa: E402
import simulacao  # noqa: E402
import vozes  # noqa: E402
from providers import ProviderError  # noqa: E402

TEM_FFMPEG = criador.ffmpeg_ok()
LOCAL = ("127.0.0.1", 50000)
# o que nunca pode aparecer numa resposta da área do cliente (provedor, modelo, custo, saldo, nota técnica, erro cru)
PROIBIDOS = ("fal-ai", "fal.ai", "elevenlabs", "eleven", "longcat", "mischief", "hailuo", "gemini", "openrouter",
             "magic hour", "magichour", "runware", "wavespeed", "us$", "usd", "_micro", "custo", "margem", "provedor",
             "provider", "modelo", "saldo", "crédito", "credito", "erro_interno", "orcamento", "orçamento", "simulacao",
             "qc", "nota", "api_key", "token")


def png(lado: int = 96) -> bytes:
    """Uma imagem PNG válida (degradê), sem depender do ffmpeg."""
    linhas = b"".join(b"\x00" + b"".join(bytes((x * 2 % 256, y * 2 % 256, 120)) for x in range(lado))
                      for y in range(lado))

    def bloco(tipo, dados):
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0)) +
            bloco(b"IDAT", zlib.compress(linhas)) + bloco(b"IEND", b""))


async def _bloqueado(*a, **k):
    raise AssertionError("chamada a provedor pago bloqueada no teste")


async def _sem_verificacao(cookies=None, forcar=False):
    return {}                                    # nenhum modelo de verdade disponível: só a produção simulada


_envio = (httpx.AsyncClient.send, httpx.Client.send)


def _so_local(url) -> None:
    if url.host not in ("127.0.0.1", "localhost", "testserver"):
        raise AssertionError(f"chamada externa bloqueada no teste: {url.host}")


async def _async_send(self, request, *a, **k):
    _so_local(request.url)
    return await _envio[0](self, request, *a, **k)


def _send(self, request, *a, **k):
    _so_local(request.url)
    return _envio[1](self, request, *a, **k)


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        base = Path(self.pasta.name)
        (base / "vozes").mkdir()
        self.patches = [
            patch.object(financeiro, "caminho", lambda: base / "f.db"),
            patch.object(vozes, "_pasta", lambda: base / "vozes"),
            patch.object(hospedagem, "ATIVO", False),
            patch.object(ias, "verificar", _sem_verificacao),
            patch.object(httpx.AsyncClient, "send", _async_send),
            patch.object(httpx.Client, "send", _send),
        ] + [patch.object(geradores, nome, _bloqueado) for nome in ("texto", "texto_gemini", "voz", "video", "quadro")]
        for p in self.patches:
            p.start()
        limites.zerar()                         # cada teste começa sem contagem de limite de requisições
        self.c = TestClient(aplicativo.app, client=LOCAL, base_url="http://127.0.0.1")
        self.c.__enter__()
        self.respostas_do_cliente: list = []

    def tearDown(self):
        for vid, tarefa in list(criador._running.items()):
            tarefa.cancel()
        self.c.__exit__(None, None, None)
        for p in reversed(self.patches):
            p.stop()
        self.pasta.cleanup()

    # cliente: guarda cada resposta para conferir que nada técnico vazou
    def cliente(self, metodo: str, caminho: str, **kw):
        r = self.c.request(metodo, caminho, **kw)
        self.respostas_do_cliente.append((caminho, r.text))
        return r

    def lab(self, metodo: str, caminho: str, **kw):
        r = self.c.request(metodo, caminho, **kw)
        self.assertLess(r.status_code, 400, r.text)
        return r.json()

    def preparar(self, plano: str = "essencial", simulada: bool = True, voz: str = "julia") -> dict:
        self.lab("POST", "/api/lab/config", json={"producao_simulada": simulada})
        self.lab("POST", f"/api/lab/vozes/{voz}/previa-teste")
        self.lab("POST", f"/api/lab/vozes/{voz}", json={"visivel": True})
        conta = self.cliente("GET", "/api/c/conta").json()
        self.assertIsNone(conta["conta"]["plano"])
        r = self.cliente("POST", "/api/c/assinatura", json={"plano": plano, "chave": "pagamento-1"})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["conta"]

    def foto(self) -> str:
        return library.save_file(png(), "image/png")

    def esperar(self, vid: str, limite: float = 240) -> dict:
        fim = time.time() + limite
        while time.time() < fim:
            a = self.cliente("GET", f"/api/c/anuncios/{vid}").json()
            if a["estado"] != "produzindo":
                return a
            time.sleep(0.5)
        self.fail("o anúncio não terminou a tempo")

    def conferir_sem_vazamento(self):
        for caminho, texto in self.respostas_do_cliente:
            baixo = texto.lower()
            for p in PROIBIDOS:
                self.assertNotIn(p, baixo, f"{caminho} mostra '{p}' ao cliente: {texto[:400]}")


class Fluxo(Base):
    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_fluxo_completo_simulado(self):
        conta = self.preparar()
        self.assertEqual((conta["videos_total"], conta["videos_restantes"]), (30, 30))
        vozes_ = self.cliente("GET", "/api/c/vozes").json()["vozes"]
        self.assertEqual([v["id"] for v in vozes_], ["julia"])
        audio = self.cliente("GET", vozes_[0]["previa"])
        self.assertEqual((audio.status_code, audio.headers["content-type"]), (200, "audio/wav"))
        foto = self.foto()
        resumo = self.cliente("POST", "/api/c/anuncios/resumo", json={"foto": foto, "voz": "julia", "formato": "auto"}).json()
        self.assertTrue(resumo["pode_criar"], resumo)
        self.assertEqual((resumo["duracao_s"], resumo["min_generativo_s"], resumo["videos_restantes"]), (10, 10, 30))
        corpo = {"formato": "auto", "chave": "clique-0001", "foto": foto, "voz": "julia", "nome": "Garrafa Azul", "preco": "R$ 49,90",
                 "caracteristicas": "500 ml\nTampa de rosca", "recorte": [100, 100, 900, 900]}
        r = self.cliente("POST", "/api/c/anuncios", json=corpo)          # sem a confirmação: nada acontece
        self.assertEqual(r.status_code, 402)
        self.assertEqual(financeiro.painel()["pedidos"], [])
        a = self.cliente("POST", "/api/c/anuncios", json={**corpo, "confirmado": True}).json()
        b = self.cliente("POST", "/api/c/anuncios", json={**corpo, "confirmado": True}).json()   # clique duplo
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(financeiro.painel()["pedidos"]), 1)
        # o Essencial (720p) não prepara quadro POV: não cabe na meta de custo (o piloto mede se compensa)
        self.assertEqual([e["texto"] for e in a["etapas"]],
                         [t for k, t in comercial.ETAPAS if k not in ("quadros", "quadro_moda")])
        pronto = self.esperar(a["id"])
        self.assertEqual(pronto["estado"], "pronto", pronto)
        self.assertTrue(pronto["video"].startswith("/files/"))
        self.assertTrue(pronto["demonstracao"])
        self.assertIn("criado com IA", pronto["legenda"])
        self.assertIn("#achadinhos", pronto["hashtags"])
        self.assertNotIn("#tiktokshop", pronto["hashtags"])
        self.assertEqual(pronto["conta"]["videos_restantes"], 29)
        self.assertEqual(self.c.get(pronto["video"]).status_code, 200)
        # o vídeo de verdade: 1080×1920 e pelo menos 10 s de cenas geradas (simuladas, marcadas)
        v = criador.carregar(a["id"])
        self.assertGreaterEqual(v["render"]["gerado_s"], 10)
        self.assertEqual(v["render"]["gerado_s"], v["render"]["gerado_simulado_s"])
        self.assertEqual(v["caixa_cliente"], [100, 100, 900, 900])
        self.assertEqual(v["fornecido"]["nome"], "Garrafa Azul")
        # o dono vê o gasto simulado (preço de tabela), nenhum gasto real
        d = self.lab("GET", "/api/lab/painel")
        f = d["financeiro"]
        self.assertGreater(f["gasto_simulado_micro"], 0)
        self.assertEqual(f["gasto_real_micro"], 0)
        ped = f["pedidos"][0]
        self.assertEqual((ped["estado"], ped["simulado"]), ("entregue", 1))
        self.assertTrue(all(g["origem"] == "simulado" and g["simulado"] for g in ped["gastos"]))
        self.assertLessEqual(ped["gasto_micro"], ped["orcamento_micro"])
        self.assertEqual(d["anuncios"][0]["id"], a["id"])
        # editar detalhes: legenda e hashtags sem custo
        r = self.cliente("PATCH", f"/api/c/anuncios/{a['id']}", json={"legenda": "Nova legenda", "hashtags": "#a #b"})
        self.assertEqual((r.json()["legenda"], r.json()["hashtags"]), ("Nova legenda", ["#a", "#b"]))
        self.assertTrue(r.json()["texto_editado"])
        self.assertFalse(pronto["texto_editado"])
        # restaurar a sugestão: sem IA, sem custo e sem tocar na franquia (Missão 9)
        r = self.cliente("PATCH", f"/api/c/anuncios/{a['id']}", json={"restaurar_texto": True}).json()
        self.assertEqual((r["legenda"], r["hashtags"]), (pronto["legenda"], pronto["hashtags"]))
        self.assertFalse(r["texto_editado"])
        self.assertEqual(self.lab("GET", "/api/lab/painel")["financeiro"]["gasto_simulado_micro"], f["gasto_simulado_micro"])
        lista = self.cliente("GET", "/api/c/anuncios").json()
        self.assertEqual([x["estado"] for x in lista["anuncios"]], ["pronto"])
        self.conferir_sem_vazamento()

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_falha_na_geracao_devolve_o_video_e_mostra_mensagem_simples(self):
        self.preparar()

        async def quebra(o, imagem, segundos):
            raise ProviderError("fal-ai/longcat: 500 Internal Server Error (request abc)", 502)
        with patch.object(simulacao, "video", quebra):
            a = self.cliente("POST", "/api/c/anuncios", json={"formato": "auto", "chave": "clique-falha", "foto": self.foto(),
                                                               "voz": "julia", "confirmado": True}).json()
            fim = self.esperar(a["id"])
        self.assertEqual(fim["estado"], "falhou")
        self.assertEqual(fim["erro"], comercial.FALHOU)
        self.assertEqual(fim["conta"]["videos_restantes"], 30)
        ped = financeiro.painel()["pedidos"][0]
        self.assertEqual(ped["estado"], "falhou")
        self.assertIn("500", ped["motivo"])                                 # o detalhe fica para o dono
        self.conferir_sem_vazamento()


class DefeitoFatal(Base):
    """Clipe preto, parado, sem imagem, incompleto ou ilegível nunca é entregue: a cena é refeita UMA vez (gasto
    autorizado como qualquer outro) e, se o defeito continuar, o pedido falha e o vídeo volta para a franquia."""

    def _rodar(self, modo: str) -> tuple[dict, list, list]:
        """modo: "uma_vez" (a 1ª cena conferida vem com defeito só da 1ª vez), "sempre_a_mesma" (essa cena vem com
        defeito toda vez) ou "todas" (toda cena vem com defeito)."""
        self.preparar()
        original_video, original_def = simulacao.video, criador.defeitos_do_clipe
        enviados, conferidos, alvo = [], [], []

        async def video(o, imagem, segundos):
            enviados.append(segundos)
            return await original_video(o, imagem, segundos)

        async def defeitos(path, dur, pedido_s):
            conferidos.append(pedido_s)
            if not alvo:
                alvo.append(pedido_s)                       # a cena é reconhecida pela duração pedida
            ruim = (modo == "todas" or (modo == "sempre_a_mesma" and pedido_s == alvo[0])
                    or (modo == "uma_vez" and len(conferidos) == 1))   # decidido antes do await (cenas em paralelo)
            real = await original_def(path, dur, pedido_s)
            self.assertEqual(real, [], "o clipe simulado não pode parecer defeituoso")   # sem falso positivo
            return ["clipe preto"] if ruim else []
        with patch.object(simulacao, "video", video), patch.object(criador, "defeitos_do_clipe", defeitos):
            a = self.cliente("POST", "/api/c/anuncios", json={"formato": "auto", "chave": f"clique-def-{modo}", "foto": self.foto(),
                                                               "voz": "julia", "confirmado": True}).json()
            return self.esperar(a["id"]), enviados, conferidos

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_cena_com_defeito_e_refeita_uma_vez_e_o_video_sai(self):
        fim, enviados, _ = self._rodar("uma_vez")
        self.assertEqual(fim["estado"], "pronto", fim)
        cenas_ia = len(enviados) - 1                               # uma cena foi gerada duas vezes
        v = criador.carregar(fim["id"])
        self.assertFalse(any((c.get("clipe") or {}).get("defeitos") for c in v["roteiro"]["cenas"]))
        self.assertEqual(sum(1 for c in v["roteiro"]["cenas"] if criador.precisa_clipe(c)), cenas_ia)
        ped = financeiro.painel()["pedidos"][0]
        self.assertEqual(sum(1 for g in ped["gastos"] if g["etapa"] == "cena"), cenas_ia + 1)  # o refeito foi contado
        self.assertLessEqual(ped["gasto_micro"], ped["orcamento_micro"])

    def _falhou_sem_entregar(self, fim: dict) -> dict:
        self.assertEqual(fim["estado"], "falhou")
        self.assertEqual(fim["erro"], comercial.FALHOU)
        self.assertEqual(fim["conta"]["videos_restantes"], 30)
        ped = financeiro.painel()["pedidos"][0]
        self.assertEqual(ped["estado"], "falhou")
        self.assertIn("defeito fatal", ped["motivo"])
        self.assertLessEqual(ped["gasto_micro"], ped["orcamento_micro"])
        self.conferir_sem_vazamento()
        return ped

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_defeito_que_continua_nao_e_entregue_e_o_gasto_tem_limite(self):
        fim, enviados, _ = self._rodar("sempre_a_mesma")
        cenas_ia = sum(1 for c in criador.carregar(fim["id"])["roteiro"]["cenas"] if criador.precisa_clipe(c))
        # refeita uma vez, não mais. Com a fila de produção (Missão 7), uma cena que ainda esperava a vez quando o
        # defeito virou fatal não chega a ser enviada — e não deve: o teto é exato, o piso depende do tempo.
        self.assertLessEqual(len(enviados), cenas_ia + comercial.REFAZER_DEFEITO)
        self.assertGreaterEqual(len(enviados), 1 + comercial.REFAZER_DEFEITO)          # a cena ruim foi refeita
        self._falhou_sem_entregar(fim)

    @unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
    def test_defeito_em_mais_cenas_do_que_da_para_refazer_para_sem_gastar_mais(self):
        fim, enviados, _ = self._rodar("todas")
        cenas_ia = sum(1 for c in criador.carregar(fim["id"])["roteiro"]["cenas"] if criador.precisa_clipe(c))
        self.assertEqual(len(enviados), cenas_ia)                                     # nenhuma refação inútil
        self._falhou_sem_entregar(fim)


class Recusas(Base):
    def test_producao_real_indisponivel_recusa_sem_reservar(self):
        self.preparar(simulada=False)
        foto = self.foto()
        resumo = self.cliente("POST", "/api/c/anuncios/resumo", json={"foto": foto, "voz": "julia", "formato": "auto"}).json()
        self.assertFalse(resumo["pode_criar"])
        r = self.cliente("POST", "/api/c/anuncios", json={"formato": "auto", "chave": "clique-real", "foto": foto, "voz": "julia",
                                                          "confirmado": True})
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"]["message"], comercial.INDISPONIVEL)
        self.assertEqual(financeiro.painel()["pedidos"], [])
        self.assertEqual(financeiro.painel()["gasto_real_micro"], 0)
        self.conferir_sem_vazamento()

    def test_sem_plano_nao_cria(self):
        self.lab("POST", "/api/lab/config", json={"producao_simulada": True})
        self.lab("POST", "/api/lab/vozes/julia/previa-teste")
        self.lab("POST", "/api/lab/vozes/julia", json={"visivel": True})
        self.cliente("GET", "/api/c/conta")
        r = self.cliente("POST", "/api/c/anuncios", json={"formato": "auto", "chave": "clique-sem-plano", "foto": self.foto(),
                                                          "voz": "julia", "confirmado": True})
        self.assertEqual(r.status_code, 402)
        self.conferir_sem_vazamento()

    def test_voz_oculta_ou_inexistente_nao_serve(self):
        self.preparar()
        for voz in ("lara", "nao-existe", "clara"):
            r = self.cliente("POST", "/api/c/anuncios", json={"formato": "auto", "chave": f"clique-{voz}", "foto": self.foto(), "voz": voz,
                                                              "confirmado": True})
            self.assertEqual(r.status_code, 400, voz)
            self.assertEqual(self.cliente("GET", f"/api/c/vozes/{voz}/previa").status_code, 404)

    def test_tocar_a_previa_nunca_chama_provedor(self):
        self.preparar()
        with patch.object(geradores, "voz", side_effect=AssertionError("não pode gerar ao tocar")):
            for _ in range(3):
                self.assertEqual(self.cliente("GET", "/api/c/vozes/julia/previa").status_code, 200)

    def test_previa_paga_exige_confirmacao_e_teto(self):
        """Sem modelo disponível (verificação vazia) nada é gerado; e a prévia de teste nunca troca uma real."""
        r = self.c.post("/api/lab/vozes/gui/previa", json={})
        self.assertGreaterEqual(r.status_code, 400)
        vozes.guardar_previa("gui", b"ID3....", "mp3", "real", "0.003")
        self.assertEqual(self.c.post("/api/lab/vozes/gui/previa-teste").status_code, 409)
        self.assertTrue(self.c.post("/api/lab/vozes/gui/previa", json={}).json()["ja_existia"])

    def test_video_de_outro_cliente_nao_abre(self):
        self.preparar()
        outro = financeiro.criar_cliente("Outro")["id"]
        criador.salvar({**criador.novo(self.foto()), "id": "a" * 32, "cliente": outro})
        self.assertEqual(self.cliente("GET", "/api/c/anuncios/" + "a" * 32).status_code, 404)


class Piloto(Base):
    """O piloto real do fal: os três modelos baratos, 10 s gerados por anúncio, cabe em ~US$ 2, travado por padrão e
    com a mesma foto, roteiro, instruções e voz para todos os modelos."""

    def test_configuracao_e_estimativa(self):
        import piloto
        import planos
        import registro
        self.assertEqual(piloto.MODELOS, ["fal-ai/longcat-video/distilled/image-to-video/720p",
                                          "tbc/mischief-1/image-to-video"])
        self.assertTrue(all(registro.nativo(m) for m in piloto.MODELOS))          # nada de 480p nem rascunho
        p = piloto.plano_de_teste()
        self.assertEqual((p["duracao_s"], p["min_generativo_s"], p["voz_modelo"], p["resolucao_alvo"]),
                         (10, 10, "elevenlabs/tts/eleven-v4-turbo", "720p"))
        self.assertEqual(p["quadro_pov_modelo"], planos.QUADRO_POV_PADRAO)        # o piloto mede o quadro POV
        por_cena = p["duracao_s"] / planos.cenas(p)
        for mid in piloto.MODELOS:
            self.assertTrue(planos.custo_previsto(p, mid)["total_usd"].is_finite(), mid)
            self.assertGreaterEqual(registro.cobertura(mid, por_cena) * planos.cenas(p), 10 - 0.05, mid)
        e = piloto.estimativa()
        tipos = [i["tipo"] for i in e["itens"]]
        # Missão 7: cada modelo × modo, mais o anúncio B (com o quadro POV) de cada modo POV, mais a fase 1080p
        self.assertEqual(tipos.count("anúncio"), len(piloto.MODELOS) * len(piloto.MODOS))
        self.assertEqual(tipos.count("anúncio com quadro POV"), len(piloto.POV_COM_QUADRO))
        self.assertEqual(tipos.count("anúncio 1080p"), len(piloto.CANDIDATOS_1080P))
        self.assertEqual(tipos.count("prévia de voz"), len(piloto.VOZES))
        self.assertEqual(e["anuncios"], len(piloto.MODELOS) * len(piloto.MODOS) + len(piloto.POV_COM_QUADRO)
                         + len(piloto.CANDIDATOS_1080P))
        self.assertEqual({i["fase"] for i in e["itens"]}, {1, 2})
        # o teto agora inclui o vídeo dos anúncios B e uma refação por anúncio: honesto, mesmo passando do alvo antigo
        self.assertEqual(e["cabe_no_alvo"], float(e["teto_usd"]) <= float(piloto.ALVO_USD))
        self.assertTrue(e["cabe_na_faixa"])
        self.assertLessEqual(float(e["teto_brl"]), float(e["faixa_autorizavel_brl"][1]))
        self.assertLess(float(e["esperado_usd"]), float(e["teto_usd"]))
        soma = sum(float(i["usd"]) for i in e["itens"])
        self.assertAlmostEqual(soma, float(e["total_usd"]), places=3)
        self.assertEqual(e["deposito_minimo_usd"], "10")
        self.assertIn("painel", e["deposito_fonte"])                      # a conta do fundador, não o guia geral

    def test_travado_por_padrao_nao_reserva_nada(self):
        import piloto
        teto = piloto.estimativa()["teto_brl"]
        with patch.dict(os.environ, {"PILOTO_AUTORIZADO": "1"}):          # só a autorização não basta
            r = self.c.post("/api/lab/piloto/executar", json={"confirmacao": teto, "foto": self.foto()})
        self.assertEqual(r.status_code, 403, r.text)
        self.assertIn("Piloto travado", r.json()["error"]["message"])
        self.assertNotIn("piloto", criador._running)
        self.assertEqual(self.lab("GET", "/api/lab/painel")["financeiro"]["pedidos"], [])

    def _projetos(self, n: int) -> list[dict]:
        itens = []
        for k in range(n):
            v = criador.novo(self.foto())
            criador.salvar(v)
            itens.append({"video": v["id"], "pedido": f"ped-{k}"})
        return itens

    def test_primeiro_prepara_e_os_outros_usam_o_mesmo(self):
        itens, chamadas = self._projetos(3), []

        async def produzir(vid, pedido, cookies, preparo=None):
            v = criador.carregar(vid)
            chamadas.append((vid, preparo is not None, v.get("roteiro"), v.get("narracao")))
            for item in itens[len(chamadas) - 1:]:          # os que esperam a vez continuam "em produção":
                self.assertIn(item["video"], criador._running)   # recuperar() não pode dá-los por interrompidos
            criador._running.pop(vid, None)                 # o produzir() real tira o próprio vídeo ao terminar
            if preparo:
                v.update(produto={**v["produto"], "nome": "Garrafa"}, analise={"modelo": "m"},
                         roteiro={"cenas": [{"narracao": "Fala um."}, {"narracao": "Fala dois."}]},
                         narracao={"url": "/files/" + "a" * 32 + ".mp3", "dur": 14.0, "sig": "s"})
                criador.salvar(v)
                preparo(v)
                v["roteiro"]["cenas"][0]["clipe"] = {"url": "so-do-primeiro"}  # cenas não passam para os outros
                criador.salvar(v)
        with patch.object(comercial, "produzir", produzir):
            criador._running["piloto"] = None
            asyncio.run(comercial.produzir_piloto(itens, {}))
        self.assertEqual([c[1] for c in chamadas], [True, False, False])
        self.assertIsNone(chamadas[0][2])
        for vid, _, roteiro, narracao in chamadas[1:]:
            self.assertEqual(roteiro, {"cenas": [{"narracao": "Fala um."}, {"narracao": "Fala dois."}]})
            self.assertEqual(narracao["url"], "/files/" + "a" * 32 + ".mp3")
            v = criador.carregar(vid)
            self.assertEqual((v["produto"]["nome"], v["preparo_de"]), ("Garrafa", itens[0]["video"]))
        self.assertNotIn("piloto", criador._running)
        self.assertFalse(any(i["video"] in criador._running for i in itens))

    def test_medicoes_do_piloto_vem_so_do_razao_real(self):
        import laboratorio
        import piloto
        financeiro.definir("teto_mensal_micro", str(financeiro.usd_micro("5")))
        cid = financeiro.criar_cliente("Piloto do laboratório", simulado=False)["id"]
        financeiro.definir("piloto_cliente", cid)
        financeiro.pagar_simulado(cid, {**piloto.plano_de_teste(), "preco_centavos": 0, "videos_mes": 6}, "p-1")
        mid = piloto.MODELOS[1]
        ok, ruim = (criador.novo(self.foto()) for _ in range(2))
        for v in (ok, ruim):
            v["producao"] = {"forcado": mid}
        ok["roteiro"] = {"cenas": [{"clipe": {"url": "/files/a.mp4", "arquivo": False}},
                                   {"clipe": {"url": "/files/b.mp4", "arquivo": False}}, {"tipo": "foto"}]}
        for v in (ok, ruim):
            criador.salvar(v)
        p1 = financeiro.reservar_pedido(cid, ok["id"], "k1", financeiro.usd_micro("0.4"), False)["id"]
        p2 = financeiro.reservar_pedido(cid, ruim["id"], "k2", financeiro.usd_micro("0.4"), False)["id"]
        for pid, etapa, usd, sim in ((p1, "narracao", "0.012", False), (p1, "cena", "0.025", False),
                                     (p1, "cena", "0.025", False), (p1, "cena", "0.025", False),   # 1 refeita
                                     (p1, "cena", "9", True),                                        # simulado: fora
                                     (p2, "cena", "0.025", False)):                                  # pedido que falhou
            financeiro.registrar_gasto(pid, cid, etapa, "fal", mid, financeiro.usd_micro(usd), "tabela", sim)
        financeiro.concluir_pedido(p1)
        financeiro.falhar_pedido(p2, "teste")
        [m] = laboratorio.medicoes_piloto()
        self.assertEqual((m["modelo"], m["entregues"], m["falhas"], m["cenas_cobradas"], m["cenas_ia"]),
                         (mid, 1, 1, 4, 2))
        e = m["entrada_simulador"]
        self.assertEqual(e["taxa_refacao"], "1.00")                      # 4 cobradas para 2 cenas usadas
        self.assertEqual(Decimal(e["video_medido_usd"]), Decimal("0.05"))  # 0,025 por cena × 2 cenas
        self.assertEqual(Decimal(e["voz_medida_usd"]), Decimal("0.006"))   # narração única ÷ 2 anúncios
        r = self.lab("POST", "/api/lab/simular", json=e)
        self.assertEqual(r["anuncio"]["fonte_video"], "medido no piloto")

    def test_preparacao_que_falha_encerra_os_outros_sem_gerar(self):
        itens, chamadas, falhas = self._projetos(3), [], []

        async def produzir(vid, pedido, cookies, preparo=None):
            chamadas.append(vid)                              # a leitura falhou: o preparo nunca é chamado
        with patch.object(comercial, "produzir", produzir), \
                patch.object(financeiro, "falhar_pedido", lambda pid, motivo: falhas.append((pid, motivo))):
            asyncio.run(comercial.produzir_piloto(itens, {}))
        self.assertEqual(chamadas, [itens[0]["video"]])
        self.assertEqual([f[0] for f in falhas], ["ped-1", "ped-2"])
        for item in itens[1:]:
            self.assertEqual(criador.carregar(item["video"])["job"]["erro"], comercial.FALHOU)


class Autorizacao(Base):
    """Toda chamada paga de um pedido reserva o previsto ANTES de chamar o provedor — inclusive a imagem da cena,
    que antes passava sem conferir o orçamento."""

    def _pedido(self, orcamento_usd: str) -> dict:
        cid = financeiro.criar_cliente("Teste")["id"]
        financeiro.pagar_simulado(cid, {**__import__("planos").PADRAO["essencial"],
                                        "orcamento_video_micro": financeiro.usd_micro("1")}, "p-1")
        v = criador.novo(self.foto())
        v["roteiro"] = {"estilo": "", "cenas": []}
        v["produto_img"] = self.foto()
        v["pedido"] = financeiro.reservar_pedido(cid, v["id"], "k", financeiro.usd_micro(orcamento_usd), True)["id"]
        v["cliente"] = cid
        return v

    def _quadro(self, v: dict, falso) -> None:
        cena = {"id": "c1", "quadro": "cena", "cena": "a garrafa na mesa"}
        escolha = {"quadro": {"id": "img", "usd": 0.05, "provider_id": "fal"}}
        with patch.object(geradores, "quadro", falso):
            asyncio.run(criador.quadro_da_cena(v, cena, {}, escolha))

    def test_imagem_da_cena_sem_orcamento_nao_chama_o_provedor(self):
        v, chamadas = self._pedido("0.01"), []

        async def falso(*a, **k):
            chamadas.append(1)
        with self.assertRaises(financeiro.Recusa):
            self._quadro(v, falso)
        self.assertEqual(chamadas, [])
        self.assertEqual(financeiro.painel()["pendencias"], [])

    def test_imagem_recusada_pelo_provedor_libera_a_reserva(self):
        v = self._pedido("0.20")

        async def falso(*a, **k):
            raise ProviderError("recusado", 422)
        with self.assertRaises(ProviderError):
            self._quadro(v, falso)
        self.assertEqual(financeiro.painel()["pendencias"], [])
        financeiro.autorizar_gasto(v["pedido"], financeiro.usd_micro("0.20"))   # a folga voltou inteira


class Fatos(unittest.TestCase):
    """O que a IA viu, o que o vendedor informou e o que foi só deduzido ficam separados."""
    DADOS = {"e_produto": True, "nome": "Garrafa", "preco": "R$ 10,00", "categoria": "garrafa térmica",
             "caracteristicas": ["500 ml"], "beneficios": ["Mantém gelado por 12 horas"],
             "caixa_produto": [100, 100, 900, 900]}

    def _analisar(self, tipo: str, **extra) -> dict:
        v = {"id": "fatos", "print": "/files/x.png", "produto": {}, **extra}

        async def responde(*a, **k):
            return {**self.DADOS, "tipo_imagem": tipo}

        async def nada(*a, **k):
            return None
        with patch.object(criador, "perguntar", responde), patch.object(criador, "endireitar", nada), \
                patch.object(criador, "recortar", nada), patch.object(library, "file_path", lambda u: Path("x.png")):
            asyncio.run(criador.analisar(v, {}, {"texto": {"id": "t", "provider_id": "gemini"}}))
        return v

    def test_beneficio_numa_foto_comum_e_deducao_e_nao_fato(self):
        v = self._analisar("foto")
        self.assertEqual(v["produto"]["beneficios"], [])
        self.assertEqual(v["produto"]["beneficios_inferidos"], ["Mantém gelado por 12 horas"])
        e = criador.entendimento(v)
        self.assertEqual(e["verificado"]["beneficios"], [])
        self.assertEqual(e["inferido"]["beneficios"], ["Mantém gelado por 12 horas"])
        self.assertIsNone(v["caixa"])                       # foto real: o quadro inteiro

    def test_beneficio_lido_no_print_da_loja_continua_fato(self):
        v = self._analisar("print")
        self.assertEqual(v["produto"]["beneficios"], ["Mantém gelado por 12 horas"])
        self.assertFalse(v["produto"].get("beneficios_inferidos"))
        self.assertIsNotNone(v["caixa"])                    # recorte da IA no print

    def test_o_que_o_vendedor_informou_prevalece_e_o_recorte_dele_tambem(self):
        v = self._analisar("print", fornecido={"nome": "Garrafa Azul 500", "preco": "R$ 59,90"},
                           caixa_cliente=[0, 0, 500, 1000])
        self.assertEqual((v["produto"]["nome"], v["produto"]["preco"]), ("Garrafa Azul 500", "R$ 59,90"))
        self.assertEqual(criador.entendimento(v)["fornecido_pelo_vendedor"]["nome"], "Garrafa Azul 500")
        self.assertAlmostEqual(v["caixa"]["w"], 1.0, places=2)
        self.assertAlmostEqual(v["caixa"]["h"], 0.5, places=2)


class Separacao(Base):
    def test_laboratorio_so_no_computador_do_dono(self):
        fora = TestClient(aplicativo.app, client=("203.0.113.9", 4000), base_url="http://127.0.0.1")
        for caminho in ("/laboratorio", "/laboratorio/estudio", "/api/lab/painel", "/api/v/estado", "/laboratorio/lab.js"):
            self.assertEqual(fora.get(caminho).status_code, 403, caminho)
        self.assertEqual(self.c.get("/api/lab/painel", headers={"X-Forwarded-For": "198.51.100.7"}).status_code, 403)
        self.assertEqual(self.c.get("/api/lab/painel", headers={"Forwarded": "for=198.51.100.7"}).status_code, 403)
        self.assertEqual(self.c.get("/api/lab/painel").status_code, 200)
        self.assertEqual(fora.get("/api/c/conta").status_code, 200)      # a área do cliente continua aberta

    def test_site_publico_nao_tem_area_nova_nem_laboratorio(self):
        with patch.object(hospedagem, "ATIVO", True):
            self.assertFalse(laboratorio_permitido(self.c))

    def test_ferramentas_retiradas_do_open_higgsfield_nao_respondem(self):
        """Troca de rosto, sincronização labial, trocador de voz, música, influenciador, estúdios de anúncios,
        marketing, shorts e faceless, recortes, Vibe Motion, fluxos, modelos locais e a biblioteca genérica."""
        gets = ["/studio", "/studio/apps", "/studio/create/image", "/studio/library", "/studio/tiktok-shop",
                "/studio/tools", "/studio/tools/face-swap", "/studio/agent", "/studio/influencer", "/studio/vibe-motion",
                "/studio/clipping", "/studio/workflows", "/studio/mcp-cli", "/settings", "/ads-studio",
                "/marketing-studio", "/shorts-studio", "/faceless-studio", "/oh.py", "/samples/shorts-preset-1.mp4",
                "/studio/api/catalog", "/studio/api/providers", "/studio/api/history", "/studio/api/workflows",
                "/studio/api/uploads", "/studio/api/folders", "/studio/api/voices", "/studio/api/music/options",
                "/studio/api/local/models/wan", "/studio/api/hub/chat-models", "/js/face-swap.js", "/pages/home.html",
                "/index.html", "/base.css"]
        posts = ["/studio/api/generate/image", "/studio/api/generate/video", "/studio/api/generate/lipsync",
                 "/studio/api/generate/face-swap", "/studio/api/generate/ai-influencer", "/studio/api/pet-lipsync/tts",
                 "/studio/api/voice-changer/convert", "/studio/api/music/generate", "/studio/api/ads/generate",
                 "/studio/api/marketing/generate", "/studio/api/shorts/generate", "/studio/api/faceless/channels",
                 "/studio/api/clipping/jobs", "/studio/api/vibe/generate", "/studio/api/local/engine/install",
                 "/studio/api/key", "/studio/api/hub/default", "/studio/api/uploads"]
        for caminho in gets:
            self.assertEqual(self.c.get(caminho).status_code, 404, caminho)
        for caminho in posts:
            self.assertIn(self.c.post(caminho, json={}).status_code, (404, 405), caminho)
        # as conexões das chaves (usadas pelo estúdio técnico) continuam; chamá-las buscaria listas na rede
        import hub_routes
        rotas = {(m, r.path) for r in hub_routes.router.routes for m in r.methods}
        self.assertEqual(rotas, {("GET", "/studio/api/hub"), ("POST", "/studio/api/hub/key"),
                                 ("POST", "/studio/api/hub/check"), ("DELETE", "/studio/api/hub/key/{provider_id}")})
        self.assertEqual(self.c.get("/laboratorio/estudio/configuracoes").status_code, 200)

    def test_paginas_do_cliente_e_enderecos_antigos(self):
        import app as aplicativo
        construido = aplicativo.PAINEL.is_file()
        for caminho in ("/", "/criar", "/meus-videos", "/configuracoes", "/meu-plano", "/minha-conta", "/publicacoes",
                        "/anuncio/" + "b" * 32):
            r = self.c.get(caminho)
            self.assertEqual(r.status_code, 200, caminho)
            self.assertIn("/painel/assets/" if construido else "npm run build", r.text)
        # toda rota do React (frontend/src/app/router.tsx) abre direto pelo endereço (a /radar faltou uma vez)
        rotas = re.findall(r'path: "(/[^"*]*)"', (Path(__file__).resolve().parents[1] / "frontend" / "src" / "app" /
                                                   "router.tsx").read_text(encoding="utf-8"))
        self.assertIn("/radar", rotas)
        for caminho in rotas:
            r = self.c.get(caminho.replace(":id", "b" * 32))
            self.assertEqual(r.status_code, 200, caminho)
            self.assertIn("/painel/assets/" if construido else "npm run build", r.text)
        r = self.c.get("/videos", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (307, "/laboratorio/estudio/videos"))
        self.assertEqual(self.c.get("/cliente/cliente.js").status_code, 404)     # a interface antiga saiu
        if construido:                          # o pacote do cliente não fala de provedor, modelo, custo nem laboratório
            pasta = aplicativo.PAINEL.parent / "assets"
            js = " ".join(f.read_text(encoding="utf-8", errors="ignore") for f in pasta.glob("*.js")).lower()
            for p in ("fal.ai", "fal-ai", "elevenlabs", "longcat", "mischief", "runware", "pruna", "kling", "us$",
                      "/api/lab", "/api/v/", "laboratorio"):
                self.assertNotIn(p, js, p)
            ativo = sorted(pasta.glob("*.js"))[0].name
            r = self.c.get(f"/painel/assets/{ativo}")
            self.assertIn("immutable", r.headers["cache-control"])

    def test_prontidao_do_fal_e_verdadeira_e_so_para_o_dono(self):
        """Sem chave: nada é dado como configurado, autenticado, com saldo, testado ou aprovado; publicação real não."""
        fora = TestClient(aplicativo.app, client=("203.0.113.9", 4000), base_url="http://127.0.0.1")
        self.assertEqual(fora.get("/api/lab/prontidao").status_code, 403)
        self.assertEqual(fora.post("/api/lab/prontidao/conferir-chave").status_code, 403)
        with patch.object(ias, "chave_de", lambda *a, **k: ""):
            p = self.lab("GET", "/api/lab/prontidao")
        itens = {i["chave"]: i for i in p["itens"]}
        self.assertEqual(list(itens), ["configurado", "autenticado", "com_saldo", "preparado", "testado", "aprovado"])
        for chave in ("configurado", "autenticado", "com_saldo", "preparado", "testado", "aprovado"):
            self.assertFalse(itens[chave]["ok"], chave)
            self.assertTrue(itens[chave]["evidencia"], chave)
        self.assertIn("desconhecido", itens["com_saldo"]["evidencia"])     # saldo nunca lido não vira "tem saldo"
        self.assertFalse(p["publicacao_real"])

    def test_publicacoes_do_cliente_sao_simulacao_rotulada(self):
        self.preparar()
        t = self.cliente("GET", "/api/c/tiktok").json()
        self.assertFalse(t["real"])
        self.assertEqual((t["loja"]["disponivel"], t["loja"]["simulada"]), (False, True))
        self.assertNotIn("PUBLIC_TO_EVERYONE", [p.get("padrao") for p in t["privacidades"] if isinstance(p, dict)])
        vazio = self.cliente("GET", "/api/c/publicacoes").json()
        self.assertEqual((vazio["publicacoes"], vazio["real"]), ([], False))
        conta = self.cliente("POST", "/api/c/tiktok/contas", json={"apelido": "loja_demo", "simulada": True})
        self.assertEqual(conta.status_code, 200, conta.text)
        lista = self.cliente("GET", "/api/c/publicacoes").json()
        self.assertEqual(len(lista["contas"]), 1)
        fora = TestClient(aplicativo.app, client=("203.0.113.9", 4000), base_url="http://127.0.0.1")
        self.assertEqual(fora.get("/api/c/publicacoes").status_code, 401)        # sem a sessão do cliente, nada

    def test_recusa_do_razao_vira_mensagem_simples_e_pagamento_repetido_nao_concede_de_novo(self):
        self.preparar()
        r = self.cliente("POST", "/api/c/assinatura", json={"plano": "essencial", "chave": "pagamento-1"})
        self.assertTrue(r.json()["repetido"])
        self.assertEqual(r.json()["conta"]["videos_restantes"], 30)
        r = self.cliente("POST", "/api/c/assinatura", json={"plano": "essencial", "chave": ""})
        self.assertEqual((r.status_code, r.json()["error"]["message"]),
                         (400, "Pedido sem identificação. Recarregue a página e tente de novo."))


def laboratorio_permitido(c: TestClient) -> bool:
    import laboratorio
    from starlette.requests import Request
    escopo = {"type": "http", "client": LOCAL, "headers": [], "method": "GET", "path": "/laboratorio"}
    return laboratorio.permitido(Request(escopo))


if __name__ == "__main__":
    unittest.main()
