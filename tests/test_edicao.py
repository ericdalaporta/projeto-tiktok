"""Foto do produto (orientação, avaliação, plano de detalhe), edição local sem custo (legendas, volumes, animação,
troca de cena por foto), montagem local, veredito e correções da revisão. Nenhuma chamada externa."""
import asyncio
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402
import direcao  # noqa: E402
import visao  # noqa: E402

TEM_VISAO = visao.disponivel()
TEM_FFMPEG = bool(shutil.which("ffmpeg"))


def _jpeg_com_orientacao(orientacao: int, largura=40, altura=20) -> bytes:
    import cv2
    import numpy as np
    img = np.zeros((altura, largura, 3), np.uint8)
    img[:, : largura // 2] = (0, 0, 255)
    dados = cv2.imencode(".jpg", img)[1].tobytes()
    tiff = b"II" + struct.pack("<HI", 42, 8) + struct.pack("<H", 1) + struct.pack("<HHIHH", 0x0112, 3, 1, orientacao, 0) \
        + struct.pack("<I", 0)
    app1 = b"\xff\xe1" + struct.pack(">H", 8 + len(tiff)) + b"Exif\x00\x00" + tiff
    return dados[:2] + app1 + dados[2:]


@unittest.skipUnless(TEM_VISAO, "camada de visão local não instalada")
class Foto(unittest.TestCase):
    def test_orientacao_exif(self):
        for o in (1, 3, 6, 8):
            self.assertEqual(visao.orientacao_exif(_jpeg_com_orientacao(o)), o)
        self.assertEqual(visao.orientacao_exif(b"\x89PNG...."), 1)
        self.assertEqual(visao.orientacao_exif(b"\xff\xd8\xff\xe1\x00"), 1)          # cortado: não quebra

    def test_avaliacao_detecta_desfoque_escuro_e_foto_pequena(self):
        import cv2
        import numpy as np
        rng = np.random.default_rng(3)
        img = np.full((1200, 800, 3), 120, np.uint8)
        for _ in range(250):                                    # objeto com bordas nítidas
            x, y = rng.integers(0, 760), rng.integers(0, 1160)
            cv2.rectangle(img, (int(x), int(y)), (int(x) + 30, int(y) + 30), tuple(int(c) for c in rng.integers(0, 255, 3)), -1)
        self.assertEqual(visao.avaliar_foto(img)["avisos"], [])
        borrada = visao.avaliar_foto(cv2.GaussianBlur(img, (0, 0), 4))
        self.assertTrue(any("desfocada" in a for a in borrada["avisos"]))
        escura = visao.avaliar_foto((img * 0.15).astype(np.uint8))
        self.assertTrue(any("escura" in a for a in escura["avisos"]))
        pequena = visao.avaliar_foto(cv2.resize(img, (300, 450)))
        self.assertTrue(any("pequena" in a for a in pequena["avisos"]))

    def test_plano_de_detalhe_fica_no_produto(self):
        import numpy as np
        img = np.zeros((1600, 900, 3), np.uint8)
        img[:, :] = (40, 40, 40)
        rng = np.random.default_rng(1)
        img[1200:, :] = rng.integers(0, 255, (400, 900, 3), dtype=np.uint8)      # "tapete" com muita textura embaixo
        img[300:900, 250:650] = 200
        img[300:900:12, 250:650] = 30                                          # produto com detalhe (listras)
        m = np.zeros((1600, 900), np.float32)
        m[300:900, 250:650] = 1.0
        x0, y0, x1, y1 = visao.regiao_de_detalhe(img, fracao=0.55, m=m)
        self.assertLess(y1, 1300)                                              # não foi para o tapete
        self.assertTrue(x0 < 450 < x1 and y0 < 600 < y1)
        self.assertIsNone(visao.regiao_de_detalhe(img, m=np.zeros((1600, 900), np.float32)))


@unittest.skipUnless(TEM_VISAO and TEM_FFMPEG, "precisa de OpenCV e ffmpeg")
class FotoDePe(unittest.TestCase):
    def test_copia_de_pe_e_original_guardado(self):
        pasta = Path(tempfile.mkdtemp())
        arq = pasta / "foto.jpg"
        arq.write_bytes(_jpeg_com_orientacao(6))
        salvos = {}

        def salvar_arquivo(dados, _tipo, ext):
            nome = f"/files/novo{len(salvos)}.{ext}"
            (pasta / nome.rsplit("/", 1)[-1]).write_bytes(dados)
            salvos[nome] = pasta / nome.rsplit("/", 1)[-1]
            return nome
        v = {"print": "/files/foto.jpg"}
        with patch.object(criador.library, "file_path", side_effect=lambda u: salvos.get(u) or (arq if u.endswith("foto.jpg") else None)), \
                patch.object(criador.library, "save_file", side_effect=salvar_arquivo):
            asyncio.run(criador.endireitar(v))
            info = asyncio.run(criador.sonda(salvos[v["print"]]))
            asyncio.run(criador.endireitar(v))                             # idempotente
        self.assertEqual(v["print_original"], "/files/foto.jpg")
        self.assertEqual((info["w"], info["h"]), (20, 40))                  # 40×20 girada 90°
        self.assertEqual(len(salvos), 1)


class Edicao(unittest.TestCase):
    def _v(self, **extra):
        c = {"id": "a", "narracao": "Olha isso", "tipo": "ia", "clipe": {"url": "/files/a.mp4"}, "texto_tela": ""}
        return {"id": "v", "roteiro": {"cenas": [c], "gancho": "x"}, "narracao": {"url": "/files/n.mp3"},
                "quadro_base": "/q.png", "produto_img": "/p.png", **extra}

    def test_video_antigo_continua_atual_e_edicao_muda_a_assinatura(self):
        antigo = self._v()
        with patch.object(criador, "config", return_value={"som_ambiente": True, "paralaxe": False}):
            base = criador.assinatura_render(antigo)
            self.assertEqual(criador.assinatura_render(self._v(edicao={"legenda": "padrao", "voz": 1.0})), base)
            self.assertNotEqual(criador.assinatura_render(self._v(edicao={"legenda": "minima"})), base)
            self.assertNotEqual(criador.assinatura_render(self._v(edicao={"animacao": "auto"})), base)
            foto = self._v()
            foto["roteiro"]["cenas"][0]["so_foto"] = True
            self.assertNotEqual(criador.assinatura_render(foto), base)

    def test_valores_validados(self):
        e = criador.validar_edicao({"legenda": "inventada", "voz": 9, "ambiente": -1, "animacao": "detalhes", "x": 1})
        self.assertEqual(e, {"voz": 1.6, "ambiente": 0.0, "animacao": "detalhes"})
        self.assertEqual(criador.novo("/files/p.png")["edicao"], {"animacao": "auto"})

    def test_cena_trocada_por_foto_nao_pede_clipe_nem_custo(self):
        v = self._v()
        c = v["roteiro"]["cenas"][0]
        c["so_foto"] = True
        self.assertFalse(criador.precisa_clipe(c))
        e = {"plano": {"ia_max": 3, "clipe": 4.0}, "video": {"id": "m", "provider_id": "magichour", "usd": 0.0,
                                                            "duracoes": [4.0], "rotulo": "M", "provedor": "MH"}}
        v["duracao"], v["roteiro"]["estilo"] = 15, "maos"
        itens = criador.plano(v, e, "video", [{"etapa": "cena", "cena": "a"}])
        self.assertEqual([i["etapa"] for i in itens], ["montagem"])
        self.assertEqual(criador.total(itens)["externo"], 0)

    def test_plano_de_animacao(self):
        self.assertEqual(criador.plano_animacao(self._v())["modos"], [None])          # vídeo antigo: como antes
        self.assertEqual(criador.plano_animacao(self._v(edicao={"animacao": "zoom"}))["modos"], ["zoom"])
        with patch.object(criador.visao, "disponivel", return_value=False):
            self.assertEqual(criador.plano_animacao(self._v(edicao={"animacao": "auto"}))["modos"], ["zoom"])
        v = self._v(edicao={"animacao": "auto"},
                    foto={"separacao": {"de": "/q.png", "valor": {"boa": False}}, "detalhe": {"de": "/p.png", "valor": [0, 0, 500, 888]}})
        with patch.object(criador.visao, "disponivel", return_value=True), \
                patch.object(criador.library, "file_path", side_effect=lambda u: Path(u)):
            self.assertEqual(criador.plano_animacao(v)["modos"], ["detalhes", "zoom"])    # separação ruim: sem profundidade
            v["foto"]["separacao"]["valor"] = {"boa": True}
            self.assertEqual(criador.plano_animacao(v)["modos"], ["profundidade", "detalhes", "zoom"])
            v["produto_img"] = "/outra.png"                                             # foto nova: mede de novo
            with patch.object(criador, "_detalhe_da_foto", return_value=None) as medir:
                self.assertEqual(criador.plano_animacao(v)["modos"], ["profundidade", "zoom"])
                medir.assert_called_once()


class Legendas(unittest.TestCase):
    def _grupos(self, texto="PC lento? Veja esse kit de memória RAM DDR4 Asgard"):
        return criador.sem_sobrepor(criador.blocos(texto, 0.0, 3.5))

    def test_padrao_identico_ao_aprovado(self):
        ass = criador.legendas_ass(self._grupos(), [{"ini": 0, "fim": 2.8, "texto": "PC lento?"}], "Poppins ExtraBold")
        self.assertIn("Style: Fala,Poppins ExtraBold,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,3,"
                      "2,70,70,560,1", ass)
        self.assertIn(",Fala,,0,0,0,,{\\c&H00F0FF&}PC{\\c&HFFFFFF&} LENTO?\n", ass)
        self.assertIn(",Fala,,0,0,0,,PC {\\c&H00F0FF&}LENTO?{\\c&HFFFFFF&}\n", ass)
        self.assertNotIn("\\fs", ass)

    def test_estilos_novos_na_area_segura_e_sem_sobrepor(self):
        for estilo in ("dinamica", "minima", "contraste", "destaque"):
            ass = criador.legendas_ass(self._grupos(), [], "Poppins", estilo, {"memoria"})
            fala = next(x for x in ass.splitlines() if x.startswith("Style: Fala")).split(",")
            # "Style: Fala", fonte, tamanho, ... MarginL (19), MarginR (20), MarginV (21)
            self.assertGreaterEqual(int(fala[20]), 150, estilo)        # MarginR: botões do TikTok à direita
            self.assertGreaterEqual(int(fala[21]), 450, estilo)        # MarginV: descrição e música embaixo
            tempos = [x.split(",")[1:3] for x in ass.splitlines() if x.startswith("Dialogue: 0")]
            fins = [criador._tempo_ass(0)]
            for ini, fim in tempos:
                self.assertLessEqual(fins[-1], ini)
                self.assertLess(ini, fim)
                fins.append(fim)
            self.assertNotIn("\\r", ass)                                # o tamanho nunca volta no meio da linha

    def test_palavra_longa_diminui_so_quando_nao_cabe(self):
        e = criador.ESTILOS_LEGENDA["padrao"]
        self.assertIsNone(criador._tamanho_que_cabe(["DISSIPADOR"], e))
        menor = criador._tamanho_que_cabe(["PROFISSIONALMENTE"], e)
        self.assertTrue(40 <= menor < 92)
        ass = criador.legendas_ass(criador.blocos("profissionalmente", 0, 1), [], "Poppins")
        self.assertIn(f"{{\\fs{menor}}}", ass)

    def test_palavra_chave(self):
        self.assertEqual(criador._chave_do_bloco(["Dois", "módulos", "prateados"], {"modulos"}), 1)
        self.assertEqual(criador._chave_do_bloco(["São", "16GB"], set()), 1)
        self.assertIsNone(criador._chave_do_bloco(["e", "a"], set()))


class MontagemLocal(unittest.TestCase):
    def _v(self, clipe=True):
        c = {"id": "a", "narracao": "x", "tipo": "ia", "clipe": {"url": "/files/a.mp4"} if clipe else None}
        return {"id": "vm", "roteiro": {"cenas": [c]}, "narracao": {"url": "/n.mp3"}, "produto": {"nome": "p"}}

    def test_monta_sem_ia_sem_custo_e_sem_escolher_modelo(self):
        v = self._v()

        async def montar(x):
            x["render"] = {"url": "/files/r.mp4"}
        with patch.object(criador, "carregar", return_value=v), \
                patch.object(criador, "publico", side_effect=lambda x: {"aprovada": True, **x}), \
                patch.object(criador.library, "file_path", return_value=Path("a.mp4")), \
                patch.object(criador, "salvar"), patch.object(criador, "montar", side_effect=montar), \
                patch.object(criador, "escolher") as escolher, patch.object(criador, "_reservar") as reservar, \
                patch.object(criador.geradores, "video") as gerar:
            async def rodar():
                await criador.montar_local("vm")
                await criador._running["vm"]
            asyncio.run(rodar())
        self.assertEqual(v["render"]["url"], "/files/r.mp4")
        self.assertFalse(v["job"]["rodando"])
        escolher.assert_not_called()
        reservar.assert_not_called()
        gerar.assert_not_called()
        self.assertNotIn("vm", criador._dono)

    def test_recusa_sem_clipe_ou_sem_narracao_aprovada(self):
        with patch.object(criador, "carregar", return_value=self._v(clipe=False)), \
                patch.object(criador, "publico", side_effect=lambda x: {"aprovada": True, **x}):
            r = asyncio.run(criador.montar_local("vm"))
        self.assertEqual(r.status_code, 409)
        with patch.object(criador, "carregar", return_value=self._v()), \
                patch.object(criador, "publico", side_effect=lambda x: {"aprovada": False, **x}):
            self.assertEqual(asyncio.run(criador.montar_local("vm")).status_code, 409)


class VereditoECorrecoes(unittest.TestCase):
    def test_quatro_conclusoes(self):
        grave = {"estado": "feita", "ok": False, "nota": 4, "problemas": [{"tipo": "deformacao", "gravidade": "grave"}]}
        self.assertEqual(direcao.veredito(grave)["chave"], "provavel_defeito")
        leve_produto = {"estado": "feita", "ok": True, "problemas": [{"tipo": "marca", "gravidade": "leve"}]}
        self.assertEqual(direcao.veredito(leve_produto)["chave"], "incerto")        # logotipo nunca é "variação"
        mao = {"estado": "feita", "ok": True, "problemas": [{"tipo": "maos", "gravidade": "leve"}]}
        self.assertEqual(direcao.veredito(mao)["chave"], "variacao_legitima")
        nada = {"estado": "feita", "ok": True, "problemas": []}
        self.assertIn("não é garantia", direcao.veredito(nada)["texto"])
        salto = {"estado": "indisponivel", "local": {"estado": "feita", "sinais": [{"tipo": "salto"}]}}
        self.assertEqual(direcao.veredito(salto)["chave"], "provavel_defeito")
        so_forma = {"estado": "indisponivel", "local": {"estado": "feita", "sinais": [{"tipo": "forma"}]}}
        self.assertEqual(direcao.veredito(so_forma)["chave"], "incerto")
        self.assertIsNone(direcao.veredito({"estado": "indisponivel"}))

    def test_problema_vira_correcao_concreta(self):
        qc = {"estado": "feita", "problemas": [{"tipo": "deformacao"}, {"tipo": "marca"}, {"tipo": "maos"}],
              "local": {"estado": "feita", "sinais": [{"tipo": "salto"}, {"tipo": "nao_confere"}, {"tipo": "cor"}]}}
        chaves = [r["chave"] for r in direcao.recomendacoes(qc)]
        self.assertEqual(chaves, ["forma", "marca", "maos", "salto", "enquadramento", "cor"])
        self.assertIn("rotation", direcao.instrucoes_de_correcao(["forma"]) + "rotation")
        self.assertIn("Do not redraw", direcao.instrucoes_de_correcao(["marca"]))

    def test_publico_traz_veredito_so_do_clipe_atual(self):
        c = {"id": "a", "narracao": "x", "clipe": {"url": "/u", "sig": "s2"},
             "qc": {"sig": "s1", "estado": "feita", "ok": False, "problemas": []},
             "anteriores": [{"clipe": {"url": "/old"}, "qc": {"estado": "feita", "ok": True, "problemas": []}}]}
        out = criador._cena_publica(c)
        self.assertIsNone(out["veredito"])                    # parecer de outro clipe não vale para o atual
        self.assertEqual(out["anteriores"][0]["veredito"]["chave"], "sem_defeito")

    def test_patch_aceita_so_correcoes_conhecidas(self):
        c = {"id": "a", "narracao": "x", "texto_tela": "", "movimento": "m", "cena": "", "quadro": "produto", "tipo": "ia"}
        v = {"id": "vp", "roteiro": {"cenas": [c]}, "produto": {}, "duracao": 15}

        async def corpo(_r):
            return {"roteiro": {"cenas": [{"id": "a", "correcao": ["forma", "inventada", "forma"], "so_foto": True}]},
                    "edicao": {"legenda": "minima", "voz": 3}}
        with patch.object(criador, "carregar", return_value=v), patch.object(criador, "json_body", side_effect=corpo), \
                patch.object(criador, "salvar"), patch.object(criador, "publico", side_effect=lambda x: x), \
                patch.object(criador, "marcar_ia"):
            asyncio.run(criador.editar(None, "vp"))
        self.assertEqual(c["correcao"], ["forma"])
        self.assertTrue(c["so_foto"])
        self.assertEqual(v["edicao"], {"legenda": "minima", "voz": 1.6})


class ProgressoReal(unittest.TestCase):
    def test_estado_de_cada_cena(self):
        v = {"id": "vq", "job": {"cenas": {"a": "na fila"}}}
        with patch.object(criador, "salvar"):
            criador._estado_cena(v, {"id": "a"}, "gerando")
            criador._estado_cena(v, {"id": "b"}, "revisando")
        self.assertEqual(v["job"]["cenas"], {"a": "gerando", "b": "revisando"})


if __name__ == "__main__":
    unittest.main()
