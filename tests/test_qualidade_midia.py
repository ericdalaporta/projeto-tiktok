"""Portão de defeito fatal (criador.defeitos_fatais / defeitos_do_clipe): o que nenhum cliente aceitaria e não depende
de gosto (preto, uma cor só, imagem parada, incompleto, ilegível). Quadros SINTÉTICOS, criados aqui: não dizem nada
sobre a qualidade de um modelo real, só que a regra separa os casos. A calibração com clipes reais guardados está em
docs/AUDITORIA_PRE_PILOTO.md."""
import asyncio
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import criador  # noqa: E402

W, H = criador.QW_QC, criador.QH_QC
TEM_FFMPEG = bool(shutil.which("ffmpeg"))


def textura(semente: int, deslocamento: int = 0) -> bytes:
    """Um quadro com detalhe (como uma foto de produto), deslocado `deslocamento` pixels para simular câmera."""
    rnd = random.Random(semente)
    base = [[rnd.randrange(40, 220) for _ in range(W + 40)] for _ in range(H)]
    return bytes(base[y][x + deslocamento] for y in range(H) for x in range(W))


def medir(quadros: list[bytes]) -> dict:
    return criador.medidas_de_quadros(b"".join(quadros))


class Regra(unittest.TestCase):
    def test_preto(self):
        self.assertIn("clipe preto", criador.defeitos_fatais(medir([bytes(W * H)] * 12), 3.0, 3.0))

    def test_uma_cor_so(self):
        d = criador.defeitos_fatais(medir([bytes([128]) * (W * H)] * 12), 3.0, 3.0)
        self.assertIn("clipe sem imagem (uma cor só)", d)

    def test_imagem_parada(self):
        d = criador.defeitos_fatais(medir([textura(1)] * 12), 3.0, 3.0)
        self.assertEqual(d, ["imagem parada (o vídeo não se mexe)"])

    def test_movimento_lento_de_verdade_passa(self):
        d = criador.defeitos_fatais(medir([textura(1, k // 3) for k in range(12)]), 3.0, 3.0)
        self.assertEqual(d, [])

    def test_cena_escura_com_detalhe_nao_e_preta(self):
        escura = [bytes(max(0, b // 4) for b in textura(2, k)) for k in range(12)]
        self.assertNotIn("clipe preto", criador.defeitos_fatais(medir(escura), 3.0, 3.0))

    def test_incompleto_e_invalido(self):
        movendo = [textura(3, k) for k in range(6)]
        self.assertIn("clipe incompleto (1.0 s de 4.2 s)", criador.defeitos_fatais(medir(movendo), 1.0, 4.2))
        self.assertEqual(criador.defeitos_fatais(medir(movendo), 2.6, 4.2), [])      # 62%: a montagem cobre
        self.assertEqual(criador.defeitos_fatais(medir([]), 0.0, 4.2), ["mídia inválida (sem quadros legíveis)"])


@unittest.skipUnless(TEM_FFMPEG, "precisa do ffmpeg")
class ComFfmpeg(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def gerar(self, nome: str, *args: str) -> Path:
        p = self.d / nome
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args, "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", str(p)], check=True)
        return p

    def conferir(self, p: Path, pedido: float = 4.2) -> list[str]:
        async def f():
            return await criador.defeitos_do_clipe(p, (await criador.sonda(p))["dur"], pedido)
        return asyncio.run(f())

    def test_clipes_sinteticos(self):
        foto = self.d / "foto.png"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc2=s=360x640:d=1", "-frames:v", "1", str(foto)], check=True)
        preto = self.gerar("preto.mp4", "-f", "lavfi", "-i", "color=black:s=360x640:d=5:r=24")
        parado = self.gerar("parado.mp4", "-loop", "1", "-i", str(foto), "-t", "5", "-r", "24")
        lento = self.gerar("lento.mp4", "-loop", "1", "-i", str(foto), "-vf",
                           "zoompan=z='1+0.0006*on':d=120:s=360x640:fps=24", "-t", "5")
        self.assertIn("clipe preto", self.conferir(preto))
        self.assertEqual(self.conferir(parado), ["imagem parada (o vídeo não se mexe)"])
        self.assertEqual(self.conferir(lento), [])

    def test_arquivo_quebrado_e_midia_invalida(self):
        p = self.d / "quebrado.mp4"
        p.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 2000)
        self.assertEqual(asyncio.run(criador.defeitos_do_clipe(p, 4.0, 4.2)), ["mídia inválida (o arquivo não abre)"])


if __name__ == "__main__":
    unittest.main()
