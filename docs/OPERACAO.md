# Operação do Cenara

Um processo só (FastAPI + SQLite), sem microsserviços, Kubernetes ou Redis.

## Abrir neste computador

```
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
```

O script faz o seguinte:
- usa o Python da `.venv` e o Node portátil de `.venv\node`;
- recompila o painel só se o código mudou;
- reaproveita um Cenara já aberto, em vez de abrir outro;
- escolhe a próxima porta livre se a 8765 estiver ocupada por outro programa;
- espera o servidor responder em `/saude` e abre o navegador.

Opções: `-Reiniciar` (abre a versão atualizada), `-Parar`, `-Porta N`, `-SemNavegador`, `-Reconstruir`.

O script só para um processo que responda como Cenara **e** cujo comando seja o servidor deste projeto (`uvicorn app:app` ou `app.py`). O registro fica em `data\logs\servidor-<porta>.log`.

## Saúde e configuração

| Item | Onde |
|---|---|
| Saúde | `GET /saude` → `{"ok", "app": "cenara", "ffmpeg", "ffprobe"}`. É a verificação do Docker e do `iniciar.ps1`. |
| Configuração | Só variáveis de ambiente (`.env` fora do git). A tela de prontidão do laboratório mostra se cada chave está **presente**, nunca o valor. |
| Pagamento real | Desligado. Exige `ASAAS_AMBIENTE=producao` **e** `PAGAMENTOS_REAIS=1`. |
| Produção paga | Teto mensal no razão (`financeiro.py`): falha fechada; o gasto real autorizado hoje é zero. |

## Limites de requisições (`limites.py`)

Janela deslizante em memória, por cliente (cookie) e por endereço. Configuração por ambiente: `LIMITE_<GRUPO>_CLIENTE` e `LIMITE_<GRUPO>_IP` no formato `n/segundos`; `0` desliga a regra. `LIMITES=0` desliga tudo (só para desenvolvimento).

| Grupo | Cliente | Endereço | Rotas |
|---|---|---|---|
| conta | — | 30/600 | primeira visita sem cookie (cria conta) |
| envio | 30/600 | 120/600 | `POST /api/c/envio` |
| producao | 10/600 | 40/600 | `POST /api/c/anuncios`, `…/tentar` |
| assinatura | 10/600 | 30/600 | `POST /api/c/assinatura` |
| rascunho | 60/600 | 240/600 | `POST`/`PUT /api/c/rascunhos` |

Quem passa do limite recebe 429 com `Retry-After`, antes de gravar ou reservar qualquer coisa.

O endereço é sempre o que o servidor recebe. O app **nunca** lê `X-Forwarded-For` nem `X-Real-IP`. Atrás de um proxy, só o uvicorn troca o endereço, e só para o proxy listado em `--forwarded-allow-ips` (127.0.0.1 no Dockerfile).

Com mais de um processo, cada um conta sozinho. Nesse caso o limite passa para o proxy. O token do laboratório tem limite próprio: 5 tentativas por minuto.

## Registros

O filtro de `operacao.py` é instalado ao importar o app e vale para mensagens e tracebacks, inclusive os do uvicorn. Ele troca por `[segredo omitido]`:
- o valor de qualquer variável com KEY, TOKEN, SECRET, SENHA ou PASSWORD no nome;
- credenciais no formato `Key …`, `Bearer …`, `access_token`, `api_key`, `$aact_…` ou `sk-…`.

Coberto por `tests/test_operacao.py`.

## Cópia de segurança e recuperação

```
python operacao.py backup              # data/backups/AAAAMMDD-HHMMSS (online, com o app aberto)
python operacao.py conferir <pasta>    # integridade do SQLite + sha256 do manifesto
```

- **O que entra:** todos os `.db` da pasta de dados: razão financeiro, clientes, pedidos, rascunhos, biblioteca e publicações.
- **O que não entra no `backup`:** a mídia (`data/files`), que é grande. Ela tem comando próprio:
  ```
  python operacao.py midia [pasta]       # padrão: data/backups/midia
  ```
  - O espelho é **incremental**: copia só o que é novo ou mudou e **nunca apaga** (apagar no app não apaga a cópia).
  - Grava o sha256 de cada arquivo em `midia.json` e confere na hora.
  - Leva as fotos enviadas, os quadros e os vídeos prontos. Arquivos `.part` (envio em andamento) ficam fora.
  - Guarde o espelho fora do servidor (disco externo ou outra máquina).
- **Frequência sugerida:** diária, mantendo 14 cópias, guardadas **fora** do servidor.
- **Restaurar:** `iniciar.ps1 -Parar`, depois `operacao.py conferir <cópia>`, copiar os `.db` da cópia para a pasta de dados e `iniciar.ps1`.
  - Antes de copiar, mova os `.db` atuais para uma pasta à parte; nunca apague.

## Retenção

- **Site (`TSS_WEB=1`):** arquivos de sessão apagados `TTL_HORAS` depois (padrão 24 h); temporários apagados na partida.
- **Área do cliente:** vídeos e rascunhos ficam até o cliente apagar.
- **Pendente:** a política definitiva (prazo depois do cancelamento, pedido de exclusão LGPD) depende de revisão jurídica.

## Deploy e reversão

- **Deploy:** imagem Docker (`Dockerfile`, volume `/data`), um processo, atrás de um proxy HTTPS.
  - A CI (`.github/workflows`) constrói a imagem e confere `/saude` a cada push.
- **Antes de subir:** rode `python operacao.py backup`.
- **Reverter:** volte à imagem (ou ao commit) anterior e reinicie.
  - O esquema do banco só ganha tabelas e colunas novas (`CREATE TABLE IF NOT EXISTS`), então a versão anterior lê o banco novo.
  - Nenhuma migração apaga dados.
  - **Exceção:** a partida alinha a franquia de períodos **simulados** antigos ao plano atual. Ela nunca desce abaixo do que já foi usado e nunca toca cliente ou pagamento real.

## Asaas: validação no sandbox (antes de qualquer cobrança real)

Nada aqui cobra de verdade. Conta sandbox: <https://sandbox.asaas.com>.

1. [ ] Criar a conta sandbox; gerar a chave e guardar como `ASAAS_API_KEY` só no `.env` (`ASAAS_AMBIENTE=sandbox`).
2. [ ] Definir `ASAAS_WEBHOOK_TOKEN` (aleatório, 32+ caracteres) e cadastrar o webhook `POST /api/pagamentos/asaas/webhook` com esse token.
3. [ ] Laboratório → prontidão: chave e token aparecem como **presentes**; "reais liberados" = **não**.
4. [ ] Criar uma cobrança Pix do Essencial (R$ 79,99). Conferir no painel do sandbox o valor, a descrição e a `externalReference`.
5. [ ] Pagar no sandbox. O webhook chega uma vez, abre **um** período de 30 vídeos, e reenviar o mesmo evento não abre outro.
6. [ ] Eventos fora de ordem (confirmado depois de recebido), atrasados e com token errado: só o válido muda o estado; o inválido responde 401.
7. [ ] Estorno e contestação no sandbox: a cobrança muda de estado; o período já concedido segue a regra documentada em `pagamentos.py`.
8. [ ] Boleto e cartão de teste: mesmo roteiro do passo 5.
9. [ ] Registros conferidos: nenhuma chave, token ou dado de cartão.
10. [ ] Revisão jurídica (termos, privacidade, reembolso) **antes** de `ASAAS_AMBIENTE=producao`.
11. [ ] Decisão do fundador. Só depois: `PAGAMENTOS_REAIS=1`.
