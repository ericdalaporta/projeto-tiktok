"""Diagnóstico pontual, fora da suíte. Execute em processo próprio, na raiz do repositório."""
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import AsyncMock, patch


def main():
    with tempfile.TemporaryDirectory(prefix="tss-verificar-") as pasta:
        os.environ.update(DATA_DIR=pasta, TSS_WEB="1", OH_HOSTED="0", HOST="127.0.0.1",
                          COTACAO_USD_BRL="5.40", CREDITO_BRL="0.01", MARGEM="1.5",
                          CREDITOS_INICIAIS="0", MAX_PRODUCOES="3", LIMITE_DIA_USD="20")
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from fastapi.testclient import TestClient
        import app
        import creditos as cr
        import criador as c
        import hospedagem as h
        import ias
        import library

        erros = []
        def validar(nome, obtido, esperado):
            print("OK" if obtido == esperado else "REVER", nome, obtido, "esperado", esperado)
            if obtido != esperado:
                erros.append(nome)

        library.FILES.mkdir(exist_ok=True)
        escolha = {"texto": {"in": 0.25e-6, "out": 1.50e-6}}
        with (patch.object(c, "escolher", AsyncMock(return_value=escolha)),
              patch.object(ias, "verificar", AsyncMock(return_value={})),
              patch.object(ias, "chave_de", return_value=""),
              patch("httpx.AsyncClient.send", side_effect=RuntimeError("sem rede")),
              TestClient(app.app, base_url="http://127.0.0.1") as cliente):
            validar("legado indisponível na web", cliente.get("/studio").status_code, 404)
            validar("admin protegido", cliente.get("/studio/api/hub").status_code, 403)
            url = library.save_file(b"teste isolado de acesso", "image/png")
            cliente.get("/saude")
            h.sessao.set(cliente.cookies[h.COOKIE_SESSAO])
            v = c.novo(url)
            c.salvar(v)
            rota = "/api/v/videos/" + v["id"]
            validar("dono acessa projeto", cliente.get(rota).status_code, 200)
            cliente.cookies.clear()
            validar("projeto privado", cliente.get(rota).status_code, 404)
            validar("mídia privada", cliente.get(url).status_code in {403, 404}, True)
            r = cliente.post("/api/v/upload", files={"file": ("arquivo.png", b"invalido", "image/png")})
            validar("formato verificado", r.status_code in {400, 415, 422}, True)
            # Recurso da segunda sessão, sem decodificação de mídia nas recusas.
            import base64
            png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
            arquivo = cliente.post("/api/v/upload", files={"file": ("foto.png", png, "image/png")}).json()["url"]
            pedido = {"print": arquivo, "modo": "economico"}
            validar("recusa sem saldo", cliente.post("/api/v/videos", json=pedido).status_code, 402)
            validar("sem projeto residual", len(cliente.get("/api/v/videos").json()["videos"]), 0)
            conta = cliente.cookies.get(h.COOKIE_SESSAO)
            cr.adicionar(conta, 100)
            with patch.object(h, "LIMITE_DIA", 0):
                validar("recusa no teto", cliente.post("/api/v/videos", json=pedido).status_code, 429)
            validar("reserva liberada", cr.saldo(conta)["reservado"], 0)
            for _ in range(2):
                cr.cobrar(conta, "piloto", .014, "piloto", "cena", "simulado")
            validar("duas cenas originais", cr.relatorio(1)[0]["regeneracoes"], 0)
            for i in range(5):
                try:
                    h.reservar(str(i), 0)
                except h.Recusado:
                    break
            validar("limite inclui produção gratuita", len(h._reservas) <= h.MAX_PRODUCOES, True)
            v["roteiro"] = {"cenas": [{"narracao": "ab", "texto_tela": ""} for _ in range(3)]}
            v["narracao"] = {"url": "audio"}
            v["render"] = {"sig": c.assinatura_render(v)}
            v["quadro_base"] = "outra imagem"
            validar("recorte invalida montagem", c.publico(v)["atual"], False)
            tempos = c.dividir(v, 2.4, [[1.4, 1.9]])
            validar("intervalos crescentes", all(t["ini"] < t["fala_fim"] <= t["fim"] for t in tempos), True)
        print(len(erros), "pontos a rever")
        return int(bool(erros))


if __name__ == "__main__":
    raise SystemExit(main())
