"""Controles de operação (Missão 8): registros sem segredos e cópia de segurança dos bancos.

Registros: todo registro do processo (mensagem e traceback) passa por `redigir` antes de sair. Some o valor de qualquer
variável de ambiente com KEY, TOKEN, SECRET, SENHA ou PASSWORD no nome, e os formatos conhecidos de credencial
(Authorization "Key …"/"Bearer …", access_token, chaves do Asaas "$aact_…", "sk-…"). Instalado ao importar o app.

Cópia de segurança (SQLite online backup: consistente mesmo com o app aberto, sem parar nada):

    python operacao.py backup [pasta]        # padrão: data/backups/AAAAMMDD-HHMMSS
    python operacao.py midia [pasta]         # espelho incremental da mídia (padrão: data/backups/midia)
    python operacao.py conferir <pasta>      # integridade de cada banco e o sha256 do manifesto

O "backup" leva só os bancos; a mídia (data/files: fotos enviadas e vídeos prontos) tem o "midia", incremental, que
nunca apaga nada do espelho. O que não se recria de jeito nenhum (razão financeiro,
clientes, rascunhos, publicações) está nos bancos. Restaurar = parar o app, copiar os .db da cópia para a pasta de
dados e abrir de novo (docs/OPERACAO.md)."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Optional

SENSIVEL = re.compile(r"KEY|TOKEN|SECRET|SENHA|PASSWORD", re.I)
OCULTO = "[segredo omitido]"
PADROES = [   # (padrão, substituição): o rótulo fica, o valor some
    (re.compile(r"(?i)\b(key|bearer|token)\s+[A-Za-z0-9._:\-/+=]{12,}"), r"\1 " + OCULTO),
    (re.compile(r"(?i)(access_token|api[_-]?key|authorization)([\"']?\s*[:=]\s*[\"']?)[^\s\"',}]{8,}"), r"\1\2" + OCULTO),
    (re.compile(r"\$aact_[A-Za-z0-9_\-:.]+"), OCULTO),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), OCULTO),
]


def _valores_sensiveis() -> list[str]:
    return sorted({v for k, v in os.environ.items() if SENSIVEL.search(k) and v and len(v) >= 8}, key=len, reverse=True)


def redigir(texto: str) -> str:
    if not texto:
        return texto
    for v in _valores_sensiveis():
        texto = texto.replace(v, OCULTO)
    for padrao, troca in PADROES:
        texto = padrao.sub(troca, texto)
    return texto


_fabrica_original = logging.getLogRecordFactory()


def _fabrica(*args, **kwargs) -> logging.LogRecord:
    r = _fabrica_original(*args, **kwargs)
    try:
        r.msg, r.args = redigir(r.getMessage()), None
        if r.exc_info and r.exc_info[0] is not None:
            r.exc_text = redigir(logging.Formatter().formatException(r.exc_info))
    except Exception:                      # noqa: BLE001 — um registro nunca derruba o app
        pass
    return r


def instalar_filtro_de_segredos() -> None:
    """Todo registro criado daqui em diante sai redigido (vale para os registros do uvicorn também)."""
    if logging.getLogRecordFactory() is not _fabrica:
        logging.setLogRecordFactory(_fabrica)


# ── cópia de segurança ────────────────────────────────────────────────────────────────────
def _pasta_dados() -> Path:
    import library                         # só aqui: o CLI não precisa do app inteiro
    return Path(library.DATA)


def backup(destino: Optional[Path] = None, dados: Optional[Path] = None) -> Path:
    """Copia cada banco .db da pasta de dados (online, consistente) e grava um manifesto com o sha256 de cada um."""
    dados = Path(dados or _pasta_dados())
    destino = Path(destino or dados / "backups" / time.strftime("%Y%m%d-%H%M%S"))
    destino.mkdir(parents=True, exist_ok=True)
    manifesto = {"criado": int(time.time()), "origem": str(dados), "bancos": {}}
    for db in sorted(dados.glob("*.db")):
        alvo = destino / db.name
        origem = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        copia = sqlite3.connect(alvo)
        try:
            origem.backup(copia)
        finally:
            copia.close()
            origem.close()
        manifesto["bancos"][db.name] = hashlib.sha256(alvo.read_bytes()).hexdigest()
    (destino / "manifesto.json").write_text(json.dumps(manifesto, indent=2), encoding="utf-8")
    return destino


def backup_midia(destino: Optional[Path] = None, dados: Optional[Path] = None) -> dict:
    """Espelho INCREMENTAL da mídia (data/files: fotos enviadas, quadros e vídeos prontos). Copia só o que é novo ou
    mudou (tamanho/data), NUNCA apaga nada do espelho (apagar no app não apaga a cópia) e grava o sha256 de cada
    arquivo em midia.json. Leitura apenas da origem: o app pode estar aberto."""
    dados = Path(dados or _pasta_dados())
    origem = dados / "files"
    destino = Path(destino or dados / "backups" / "midia")
    destino.mkdir(parents=True, exist_ok=True)
    manifesto_path = destino / "midia.json"
    manifesto = json.loads(manifesto_path.read_text(encoding="utf-8")) if manifesto_path.is_file() else {"arquivos": {}}
    copiados = iguais = 0
    for arq in sorted(origem.rglob("*")) if origem.is_dir() else []:
        if not arq.is_file() or arq.name.endswith(".part"):
            continue
        rel = arq.relative_to(origem).as_posix()
        alvo = destino / "files" / rel
        st = arq.stat()
        if alvo.is_file() and alvo.stat().st_size == st.st_size and int(alvo.stat().st_mtime) == int(st.st_mtime) \
                and rel in manifesto["arquivos"]:
            iguais += 1
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        temp = alvo.with_name(alvo.name + ".part")
        shutil.copy2(arq, temp)                  # copia para .part e troca: cópia interrompida nunca vira "ok"
        os.replace(temp, alvo)
        manifesto["arquivos"][rel] = {"sha256": hashlib.sha256(alvo.read_bytes()).hexdigest(), "bytes": st.st_size}
        copiados += 1
    manifesto["atualizado"] = int(time.time())
    manifesto_path.write_text(json.dumps(manifesto, indent=1), encoding="utf-8")
    return {"destino": str(destino), "copiados": copiados, "iguais": iguais, "total": len(manifesto["arquivos"])}


def conferir_midia(destino: Path) -> dict:
    """{"ok": n, "problemas": {arquivo: motivo}} contra o midia.json do espelho."""
    destino = Path(destino)
    manifesto = json.loads((destino / "midia.json").read_text(encoding="utf-8"))
    problemas, ok = {}, 0
    for rel, info in manifesto["arquivos"].items():
        arq = destino / "files" / rel
        if not arq.is_file():
            problemas[rel] = "faltando"
        elif hashlib.sha256(arq.read_bytes()).hexdigest() != info["sha256"]:
            problemas[rel] = "sha256 diferente do manifesto"
        else:
            ok += 1
    return {"ok": ok, "problemas": problemas}


def conferir(pasta: Path) -> dict:
    """{banco: "ok" | motivo}: integridade do SQLite e o sha256 contra o manifesto."""
    pasta = Path(pasta)
    manifesto = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    out = {}
    for nome, sha in manifesto["bancos"].items():
        arq = pasta / nome
        if not arq.is_file():
            out[nome] = "faltando"
            continue
        if hashlib.sha256(arq.read_bytes()).hexdigest() != sha:
            out[nome] = "sha256 diferente do manifesto"
            continue
        con = sqlite3.connect(f"file:{arq}?mode=ro", uri=True)
        try:
            r = con.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            con.close()
        out[nome] = "ok" if r == "ok" else f"integridade: {r}"
    return out


if __name__ == "__main__":
    comando = sys.argv[1] if len(sys.argv) > 1 else ""
    if comando == "backup":
        pasta = backup(Path(sys.argv[2]) if len(sys.argv) > 2 else None)
        print(f"Cópia criada em {pasta}")
        for nome, estado in conferir(pasta).items():
            print(f"  {nome}: {estado}")
    elif comando == "midia":
        r = backup_midia(Path(sys.argv[2]) if len(sys.argv) > 2 else None)
        print(f"Mídia em {r['destino']}: {r['copiados']} copiados, {r['iguais']} já iguais, {r['total']} no espelho")
        c = conferir_midia(Path(r["destino"]))
        print(f"  conferidos: {c['ok']}; problemas: {len(c['problemas'])}")
        sys.exit(0 if not c["problemas"] else 1)
    elif comando == "conferir" and len(sys.argv) > 2:
        resultado = conferir(Path(sys.argv[2]))
        for nome, estado in resultado.items():
            print(f"  {nome}: {estado}")
        sys.exit(0 if all(v == "ok" for v in resultado.values()) else 1)
    else:
        print(__doc__)
        sys.exit(2)
