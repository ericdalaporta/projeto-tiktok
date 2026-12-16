"""Busca segura de UMA página ou imagem que o cliente pediu (Missão 10, fase E: importar produto por link).

Só biblioteca padrão. Defesas (SSRF e afins):
- só https na porta 443; sem usuário ou senha na URL; sem IP literal; nomes de rede interna (localhost, .local,
  .internal...) recusados;
- o nome é resolvido e TODOS os endereços precisam ser públicos (is_global, sem multicast, reservado, privado,
  loopback ou link-local), inclusive o IPv4 escondido em IPv6 (::ffff:, NAT64 64:ff9b::/96, 6to4); Teredo e NAT64 de
  uso local são recusados;
- **IP fixado**: a conexão vai para o endereço que acabou de ser conferido, sem resolver o nome de novo (DNS rebinding
  não troca o destino). O SNI e o certificado são conferidos contra o NOME;
- redirecionamento à mão, no máximo 3, e cada salto passa por todas as conferências de novo;
- tempo de conexão e prazo total; o tamanho é contado enquanto lê (o Content-Length não é confiado);
- gzip/deflate descomprimidos com limite (bomba de compressão para no limite); outra codificação é recusada;
- sem cookies, sem credenciais, User-Agent genérico; robots.txt respeitado (RFC 9309: 4xx = sem regras; erro de
  servidor ou de rede = tudo proibido);
- TikTok e domínios da loja e da CDN dele são recusados: não há extração de produto por link do TikTok.

O transporte é injetável (`Sessao(transporte=...)`): os testes trocam a rede por respostas falsas e nada sai do
computador. Nada aqui é assíncrono: quem chama usa `asyncio.to_thread`.
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
import threading
import time
import zlib
from dataclasses import dataclass
from typing import Callable, Optional, Protocol, Union
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

USER_AGENT = "CenaraImport/1.0 (leitura de uma pagina de produto a pedido do usuario)"
AGENTE_ROBOTS = "CenaraImport"
MAX_REDIRECTS = 3
TEMPO_CONEXAO = 5.0
PRAZO_TOTAL = 15.0
MAX_ROBOTS = 512 * 1024
MAX_URL = 2048
REDIRECIONA = {301, 302, 303, 307, 308}
BLOQUEADOS = ("tiktok.com", "tiktokv.com", "tiktokshop.com", "tiktokglobalshop.com", "tiktokcdn.com",
              "tiktokcdn-us.com", "tiktokw.us", "ttwstatic.com", "byteoversea.com", "ibytedtos.com", "ibyteimg.com",
              "muscdn.com")
_INTERNOS = (".localhost", ".local", ".internal", ".intranet", ".lan", ".home", ".corp", ".arpa", ".test",
             ".invalid", ".example", ".onion")
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_NAT64_LOCAL = ipaddress.ip_network("64:ff9b:1::/48")


class Recusado(Exception):
    """Pedido recusado ou que não deu certo, com a mensagem para o cliente (nunca detalhes da rede interna)."""

    def __init__(self, motivo: str, msg: str):
        super().__init__(msg)
        self.motivo, self.msg = motivo, msg


@dataclass
class Resposta:
    url: str            # a URL final, depois dos redirecionamentos
    tipo: str           # o Content-Type declarado, sem parâmetros, minúsculo
    corpo: bytes
    charset: str = ""


class RespostaHTTP(Protocol):
    status: int

    def getheader(self, nome: str, padrao: Optional[str] = None) -> Optional[str]: ...

    def read(self, n: int) -> bytes: ...

    def close(self) -> None: ...


class _ConexaoFixa(http.client.HTTPSConnection):
    """HTTPS para um IP já conferido. O nome serve só para o SNI, o Host e a conferência do certificado."""

    def __init__(self, ip: str, host: str, timeout: float):
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self._ip = ip

    def connect(self) -> None:
        sock = socket.create_connection((self._ip, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


class Transporte:
    """A rede de verdade: resolver o nome e abrir uma conexão HTTPS para um IP já conferido."""

    def resolver(self, host: str) -> list[str]:
        return [str(i[4][0]) for i in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]

    def abrir(self, ip: str, host: str, caminho: str, cabecalhos: dict, tempo: float,
              prazo: Optional[float] = None) -> RespostaHTTP:
        """`tempo` limita cada espera do socket; `prazo` (relógio monotônico) é o fim da importação inteira: um vigia
        derruba a conexão nessa hora, mesmo que o site mande um byte a cada poucos segundos (cabeçalho ou corpo)."""
        con = _ConexaoFixa(ip, host, tempo)
        vigia = None
        if prazo is not None:
            vigia = threading.Timer(max(0.0, prazo - time.monotonic()), _derrubar, (con,))
            vigia.daemon = True
            vigia.start()
        try:
            con.request("GET", caminho, headers=cabecalhos)
            resposta = con.getresponse()
        except BaseException:
            if vigia is not None:
                vigia.cancel()
            con.close()
            raise
        resposta._cenara_conexao = con          # type: ignore[attr-defined]  # fechada junto com a resposta
        resposta._cenara_vigia = vigia          # type: ignore[attr-defined]
        return resposta


def _derrubar(con) -> None:
    """Fim do prazo: interrompe a leitura em andamento (o recv volta com erro) e fecha a conexão."""
    try:
        if getattr(con, "sock", None) is not None:
            con.sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        con.close()
    except Exception:                                      # noqa: BLE001
        pass


def endereco_publico(texto: str) -> bool:
    """O endereço é da internet pública (nada de rede interna, metadados de nuvem ou endereço especial)."""
    try:
        ip = ipaddress.ip_address(texto.split("%")[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            return endereco_publico(str(ip.ipv4_mapped))
        if ip.teredo or ip in _NAT64_LOCAL:
            return False
        if ip in _NAT64:
            return endereco_publico(str(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)))
        if ip.sixtofour:
            return endereco_publico(str(ip.sixtofour))
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_unspecified or ip.is_loopback
                                 or ip.is_link_local or ip.is_private)


def do_tiktok(host: str) -> bool:
    h = host.rstrip(".").lower()
    return any(h == d or h.endswith("." + d) for d in BLOQUEADOS)


def conferir_url(url: str) -> tuple[str, str]:
    """(nome do site em ASCII, caminho com a busca) de um link aceitável; senão, Recusado com o motivo."""
    url = str(url or "").strip()
    if not url:
        raise Recusado("url", "Cole o link da página do produto.")
    if len(url) > MAX_URL:
        raise Recusado("url", "O link é longo demais.")
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
        raise Recusado("url", "O link tem espaços ou caracteres inválidos.")
    try:
        p = urlsplit(url)
        porta = p.port
    except ValueError:
        raise Recusado("url", "Esse link não é válido.") from None
    if p.scheme.lower() != "https":
        raise Recusado("esquema", "Use um link seguro, que comece com https://.")
    if p.username is not None or p.password is not None or "@" in p.netloc:
        raise Recusado("credencial", "Links com usuário ou senha não são aceitos.")
    if porta not in (None, 443):
        raise Recusado("porta", "Só links na porta padrão do site são aceitos.")
    host = (p.hostname or "").rstrip(".").lower()
    if not host:
        raise Recusado("url", "Esse link não tem o endereço do site.")
    try:
        ipaddress.ip_address(host.strip("[]"))
        raise Recusado("ip", "Use o endereço do site (como loja.com.br), não um número de IP.")
    except ValueError:
        pass
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        raise Recusado("url", "O endereço do site não é válido.") from None
    if "." not in host or host == "localhost" or host.endswith(_INTERNOS):
        raise Recusado("privado", "Esse endereço não é público e não pode ser aberto.")
    if do_tiktok(host):
        raise Recusado("tiktok", "Links do TikTok não podem ser importados: o TikTok não oferece a leitura de produtos "
                                 "por link para aplicativos como a Cenara. Envie a foto ou o print do produto.")
    caminho = urlunsplit(("", "", p.path or "/", p.query, ""))        # o fragmento (#...) nunca vai ao servidor
    return host, caminho


def _tipo(cabecalho: str) -> tuple[str, str]:
    partes = [x.strip() for x in (cabecalho or "").split(";")]
    charset = next((x.split("=", 1)[1].strip("\"' ").lower() for x in partes[1:] if x.lower().startswith("charset=")), "")
    return partes[0].lower(), charset


def _fechar(r: RespostaHTTP) -> None:
    vigia = getattr(r, "_cenara_vigia", None)
    if vigia is not None:
        vigia.cancel()
    for alvo in (r, getattr(r, "_cenara_conexao", None)):
        try:
            if alvo is not None:
                alvo.close()
        except Exception:                                  # noqa: BLE001 — fechar nunca derruba a importação
            pass


class Sessao:
    """Uma importação: o mesmo prazo total e o mesmo robots.txt de cada site para a página e a imagem."""

    def __init__(self, transporte=None, prazo: float = PRAZO_TOTAL):
        self.t = transporte or Transporte()
        self.fim = time.monotonic() + prazo
        self._robots: dict[str, RobotFileParser] = {}
        self._ips: dict[str, str] = {}             # um nome é resolvido UMA vez por importação (IP fixado)

    def _restante(self) -> float:
        r = self.fim - time.monotonic()
        if r <= 0:
            raise Recusado("tempo", "O site demorou demais para responder. Tente de novo.")
        return r

    def _ip(self, host: str) -> str:
        if host in self._ips:
            return self._ips[host]
        try:
            ips = self.t.resolver(host)
        except (OSError, UnicodeError):
            raise Recusado("dns", "Não encontramos esse site. Confira o link.") from None
        if not ips:
            raise Recusado("dns", "Não encontramos esse site. Confira o link.")
        if not all(endereco_publico(x) for x in ips):
            raise Recusado("privado", "Esse endereço não é público e não pode ser aberto.")
        self._ips[host] = ips[0]
        return ips[0]

    def _pedir(self, host: str, caminho: str) -> RespostaHTTP:
        ip = self._ip(host)
        cab = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip, deflate", "Connection": "close",
               "Accept": "text/html,application/xhtml+xml,image/webp,image/png,image/jpeg;q=0.9,*/*;q=0.5",
               "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.6,es;q=0.5"}
        try:
            if isinstance(self.t, Transporte):             # a rede de verdade: com o vigia do prazo total
                return self.t.abrir(ip, host, caminho, cab, min(TEMPO_CONEXAO, self._restante()), prazo=self.fim)
            return self.t.abrir(ip, host, caminho, cab, min(TEMPO_CONEXAO, self._restante()))
        except Recusado:
            raise
        except (socket.timeout, TimeoutError):
            raise Recusado("tempo", "O site demorou demais para responder. Tente de novo.") from None
        except ssl.SSLError:
            self._restante()                               # o vigia derrubou a conexão no fim do prazo: "tempo"
            raise Recusado("certificado", "O certificado de segurança do site não confere.") from None
        except (OSError, http.client.HTTPException):
            self._restante()
            raise Recusado("rede", "Não foi possível abrir o site agora. Tente de novo.") from None

    def _ler(self, r: RespostaHTTP, maximo: int) -> bytes:
        tamanho = (r.getheader("Content-Length") or "").strip()
        if tamanho.isdigit() and int(tamanho) > maximo:
            raise Recusado("tamanho", "A página ou a imagem é grande demais.")
        codificacao = (r.getheader("Content-Encoding") or "identity").strip().lower()
        if codificacao not in ("identity", "", "gzip", "x-gzip", "deflate"):
            raise Recusado("compressao", "O site respondeu num formato que não conseguimos ler.")
        dec = None if codificacao in ("identity", "") else zlib.decompressobj(zlib.MAX_WBITS | 32)
        partes, total, bruto = [], 0, 0
        while True:
            self._restante()
            try:
                lido = r.read(65536)
                bruto += len(lido)                 # o que veio pela rede também tem limite (lixo depois do gzip)
                if bruto > maximo:
                    raise Recusado("tamanho", "A página ou a imagem é grande demais.")
                bloco = lido
                if dec is not None and lido:
                    bloco = dec.decompress(lido, maximo + 1 - total)
                    if dec.unconsumed_tail:                      # passou do limite descomprimido
                        raise Recusado("tamanho", "A página ou a imagem é grande demais.")
            except Recusado:
                raise
            except (socket.timeout, TimeoutError):
                raise Recusado("tempo", "O site demorou demais para responder. Tente de novo.") from None
            except (OSError, http.client.HTTPException, zlib.error, ValueError):
                self._restante()                           # o vigia derrubou a conexão no fim do prazo: "tempo"
                raise Recusado("rede", "A resposta do site veio incompleta. Tente de novo.") from None
            if not lido:
                break
            total += len(bloco)
            if total > maximo:
                raise Recusado("tamanho", "A página ou a imagem é grande demais.")
            partes.append(bloco)
        return b"".join(partes)

    def _robots_permite(self, host: str, caminho: str) -> bool:
        if host not in self._robots:
            regras = RobotFileParser()
            try:
                r = self.buscar(f"https://{host}/robots.txt", lambda _tipo: True, MAX_ROBOTS, robots=False)
                regras.parse(r.corpo.decode(r.charset or "utf-8", "replace").splitlines())
            except Recusado as e:
                if e.motivo in ("acesso", "nao_encontrado", "http4xx"):
                    regras.parse([])                       # sem robots.txt (4xx): sem regras
                elif e.motivo in ("tiktok", "privado", "ip", "credencial", "porta", "esquema", "url", "dns", "tempo",
                                  "rede", "certificado"):
                    raise                                  # lugar proibido ou rede fora do ar: diz o motivo de verdade
                else:
                    regras.parse(["User-agent: *", "Disallow: /"])   # erro de servidor ou de rede: por cautela, não
            self._robots[host] = regras
        return self._robots[host].can_fetch(AGENTE_ROBOTS, f"https://{host}{caminho}")

    def buscar(self, url: str, aceitar: Callable[[str], bool], maximo: Union[int, Callable[[str], int]],
               robots: bool = True) -> Resposta:
        """GET de uma página ou imagem. `aceitar` diz quais tipos servem; `maximo` é o limite em bytes (ou uma
        função do tipo, para a página e a imagem terem limites diferentes)."""
        atual = url
        for _ in range(MAX_REDIRECTS + 1):
            host, caminho = conferir_url(atual)
            self._ip(host)                                 # endereço conferido antes de tudo (e fixado)
            if robots and not self._robots_permite(host, caminho):
                raise Recusado("robots", "Esse site não permite a leitura automática desta página. Envie a foto ou "
                                         "preencha os dados à mão.")
            r = self._pedir(host, caminho)
            try:
                status = int(r.status)
                if status in REDIRECIONA:
                    destino = (r.getheader("Location") or "").strip()
                    if not destino:
                        raise Recusado("redirecionamento", "O site redirecionou para um endereço inválido.")
                    atual = urljoin(f"https://{host}{caminho}", destino)
                    continue
                if status in (401, 403):
                    raise Recusado("acesso", "O site não permitiu abrir essa página.")
                if status in (404, 410):
                    raise Recusado("nao_encontrado", "Essa página não foi encontrada. Confira o link.")
                if 400 <= status < 500:
                    raise Recusado("http4xx", f"O site recusou o pedido ({status}).")
                if not 200 <= status < 300:
                    raise Recusado("http5xx", f"O site respondeu com erro ({status}). Tente mais tarde.")
                tipo, charset = _tipo(r.getheader("Content-Type") or "")
                if not aceitar(tipo):
                    raise Recusado("tipo", "Esse link não é uma página de produto nem uma imagem.")
                limite = maximo(tipo) if callable(maximo) else maximo
                return Resposta(f"https://{host}{caminho}", tipo, self._ler(r, limite), charset)
            finally:
                _fechar(r)
        raise Recusado("redirecionamento", "O link redireciona vezes demais.")
