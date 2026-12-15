"""Missão 7 (segurança): o download do resultado de um provedor só vai a endereço público, por https, mesmo depois de
redirecionamentos (proteção contra SSRF). Nenhuma chamada externa: a rede é simulada."""

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="tss-ssrf-"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

import saving  # noqa: E402
from providers import ProviderError  # noqa: E402
from providers.base import Output  # noqa: E402


def _resolve(mapa):
    def getaddrinfo(host, *_a, **_k):
        if host not in mapa:
            raise OSError("sem nome")
        return [(2, 1, 6, "", (ip, 0)) for ip in mapa[host]]
    return getaddrinfo


class EnderecoPublico(unittest.TestCase):
    def test_recusa_rede_interna_e_metadados(self):
        mapa = {"local": ["127.0.0.1"], "lan": ["192.168.0.10"], "dez": ["10.1.2.3"], "meta": ["169.254.169.254"],
                "v6": ["::1"], "misto": ["8.8.8.8", "10.0.0.1"], "cdn": ["8.8.8.8"]}
        with patch("socket.getaddrinfo", _resolve(mapa)):
            for host in ("local", "lan", "dez", "meta", "v6", "misto", "desconhecido"):
                self.assertFalse(saving._endereco_publico(host), host)
            self.assertTrue(saving._endereco_publico("cdn"))


class Download(unittest.TestCase):
    def _baixar(self, url, rotas, mapa):
        def responder(req: httpx.Request):
            return rotas[str(req.url)]
        original = httpx.AsyncClient.__init__

        def init(self_, *a, **k):
            k["transport"] = httpx.MockTransport(responder)
            original(self_, *a, **k)
        # a suíte bloqueia saídas externas trocando AsyncClient.send; aqui a rede é um MockTransport, então volta o original
        guarda = sys.modules.get("test_area_cliente") or sys.modules.get("tests.test_area_cliente")
        envio = guarda._envio[0] if guarda else httpx.AsyncClient.send
        with patch("socket.getaddrinfo", _resolve(mapa)), patch.object(httpx.AsyncClient, "__init__", init), \
                patch.object(httpx.AsyncClient, "send", envio), \
                patch("saving.library.save_file", lambda c, k, e: f"salvo:{len(c)}:{e}"):
            return asyncio.run(saving.keep(Output(url=url), "mp4", strict=True))

    def test_baixa_de_endereco_publico(self):
        rotas = {"https://cdn.exemplo/v.mp4": httpx.Response(200, content=b"abc", headers={"content-type": "video/mp4"})}
        self.assertEqual(self._baixar("https://cdn.exemplo/v.mp4", rotas, {"cdn.exemplo": ["8.8.8.8"]}), "salvo:3:mp4")

    def test_recusa_redirecionamento_para_rede_interna(self):
        rotas = {"https://cdn.exemplo/v.mp4": httpx.Response(302, headers={"location": "https://interno/segredo"}),
                 "https://interno/segredo": httpx.Response(200, content=b"segredo")}
        with self.assertRaises(ProviderError):
            self._baixar("https://cdn.exemplo/v.mp4", rotas, {"cdn.exemplo": ["8.8.8.8"], "interno": ["169.254.169.254"]})

    def test_recusa_http_sem_tls_e_endereco_local(self):
        with self.assertRaises(ProviderError):
            self._baixar("http://cdn.exemplo/v.mp4", {}, {"cdn.exemplo": ["8.8.8.8"]})
        with self.assertRaises(ProviderError):
            self._baixar("https://localhost/v.mp4", {}, {"localhost": ["127.0.0.1"]})


if __name__ == "__main__":
    unittest.main()
