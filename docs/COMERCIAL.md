# Bases comerciais: estado atual e desenho mínimo

Para quem vai transformar o app num serviço pago. Primeiro, o que já existe e é sólido. Depois, os riscos e o que foi corrigido agora. Por fim, o desenho mínimo de cada peça que falta, com os pontos do código onde ela se liga e como saber que está pronta.

Este documento não decide preço, provedor de pagamento nem hospedagem. Nada aqui foi publicado, e nenhum pagamento foi integrado.

> Atualização (14/12/2026): a área do cliente por assinatura, o razão financeiro (`financeiro.py`), os planos experimentais e o laboratório estão descritos em `docs/PRODUTO.md`. Os pagamentos ali continuam simulados.

## 1. O que já existe

| Peça | Onde | Situação |
|---|---|---|
| Sessão anônima por navegador | `app.py`, middleware (cookie `tss_sessao`) e `hospedagem.sessao` | 128 bits aleatórios; HttpOnly, SameSite=Lax e Secure em HTTPS. Cada pessoa só vê os próprios vídeos (`criador.carregar` devolve 404 para os de outra). |
| Dono de cada arquivo | `hospedagem._marcar_dono` e `pode_usar` | `/files` só entrega ao dono. Outra sessão recebe 404, mesmo com a URL. |
| Razão de créditos | `creditos.py` (`creditos.jsonl`) | Só acréscimos. Reserva antes de gastar; cobrança pelo custo real; falhas registradas sem cobrança. Se o arquivo estiver ilegível, nenhum gasto novo é aceito. |
| Confirmação do gasto | `criador._reservar` | A pessoa confirma o teto: créditos do app e créditos da conta do provedor (`max_externo`). Se o plano cresceu depois da confirmação, nada é enviado. |
| Tetos do site | `hospedagem.reservar` e `registrar` | Teto diário em US$, produções simultâneas, chamadas de IA por hora e por sessão, cota de envio por dia. |
| Chaves dos provedores | variáveis de ambiente ou central de IAs | Nunca vão para o navegador. |
| Administração | `ADMIN_TOKEN`, cookie `tss_admin` | Troca chaves, modo e orçamento; adiciona créditos. No máximo 5 tentativas de token por minuto por endereço. |
| Histórico | `creditos.relatorio`, `v["gastos"]` por vídeo | Consumo por etapa, com custo estimado e real. |

## 2. Riscos encontrados e o que mudou agora

1. **Cookie de administrador sem validade no servidor.** O selo era um valor fixo: copiado uma vez, valia até alguém trocar o `ADMIN_TOKEN`.
   - Agora o selo carrega a validade (7 dias), assinada com HMAC, e o servidor confere: cookie vencido, adulterado ou no formato antigo não vale.
   - Trocar o token continua invalidando todos de uma vez.
   - Implementado em `hospedagem.selo_admin` e `e_admin`; testes em `tests/test_comercial.py`.
2. **Créditos de demonstração ilimitados.** Uma conta é só um cookie, então cada navegador novo recebia os `CREDITOS_INICIAIS` de novo.
   - Agora há um teto diário de contas que recebem esses créditos (`CREDITOS_INICIAIS_POR_DIA`, padrão 50). Passado o teto, a conta nova começa com zero.
   - Com `CREDITOS_INICIAIS=0`, o visitante não grava mais uma linha no razão a cada visita.
   - A solução definitiva é a conta com e-mail verificado (seção 3.1).
3. **Mensagens de cobrança fora do estado real.**
   - O erro de "limite de uso" dizia "Nada foi cobrado" mesmo depois de um pedido aceito pela Magic Hour.
   - Depois de o app fechar no meio, refazer uma cena mostrava o custo cheio, embora o app só retome o pedido já enviado.
   - Agora a mensagem diz que o consumo pode já ter acontecido, e o plano mostra "retomar o pedido já enviado", sem custo novo (`erros.da_cena` e `criador.plano`).
4. **Trocar uma cena por arquivo apagava o clipe pago das versões e esquecia uma tarefa já enviada.**
   - Agora o clipe vai para as versões da cena (volta sem custo).
   - A tarefa continua registrada, então o consumo dela não se perde.

Riscos que continuam, e por quê:
- **Sem contas, não há como devolver créditos a uma pessoa nem cobrá-la.** A sessão some quando o cookie é apagado.
- **Créditos de provedor de uso pessoal** (plano gratuito da Magic Hour) não podem entrar num produto comercial. No site eles já são recusados (`ias.gratuidade`).
- **Razão em arquivo único, com trava de processo.** Serve para um servidor só. Com mais de um processo, precisa de banco com transação (seção 3.4).

## 3. Desenho mínimo do que falta

### 3.1 Autenticação

**Desenho**
- Login por link mágico enviado ao e-mail: sem senha para guardar.
- Token de uso único, 32 bytes aleatórios. No banco fica só o hash; validade de 15 min.
- A sessão é a mesma de hoje (cookie HttpOnly), mas ligada a uma conta.
- Proibido: senha em texto, token na URL depois do login, "lembrar de mim" sem validade.

**Onde liga**
- No middleware de `app.py`, a sessão passa a ter `conta_id` opcional.
- `hospedagem.sessao` continua existindo para quem não entrou.

**Pronto quando**
- Link vencido, já usado ou adulterado não entra.
- Cinco pedidos de link por hora por e-mail, no máximo.
- Sair invalida a sessão no servidor.
- Os vídeos da sessão anônima passam para a conta no primeiro login, e só os daquela sessão.

### 3.2 Contas e posse

**Desenho**
- Tabela `contas`: id, e-mail verificado, criada_em, estado (ativa ou bloqueada).
- Cada vídeo e cada arquivo ganham `conta_id`, que tem precedência sobre `sessao`.

**Onde liga**
- `criador.conta(v)`: hoje é `v.get("sessao") or "local"`; passa a ser `v.get("conta_id") or v.get("sessao")`.
- `criador.carregar`, `hospedagem.pode_usar` e `_marcar_dono` aceitam conta ou sessão.

**Pronto quando**
- Um teste com duas contas mostra que nenhuma vê, baixa, edita ou gera no vídeo da outra: API e `/files`, incluindo URLs adivinhadas.

### 3.3 Painel da pessoa

**Desenho**
- Saldo, consumo por vídeo e por etapa (a partir de `creditos.relatorio` filtrado pela conta) e vídeos com validade.
- Nenhum custo interno em US$ nem nome de provedor (como `_para_visitante` já faz).

**Pronto quando**
- A soma do consumo mostrado bate com o razão.
- O visitante nunca vê `usd` nem `provider_id`.

### 3.4 Créditos

**Desenho**
- O mesmo modelo de hoje: reserva, cobrança e liberação, só com acréscimos. O arquivo vira tabela `lancamentos` num banco com transação (SQLite em modo WAL num servidor; Postgres com mais de um).
- Cada lançamento traz: conta, tipo (inicial, compra, assinatura, consumo, estorno, ajuste), créditos, referência externa (id do pagamento ou do provedor) e quem fez (sistema ou admin).
- O saldo é sempre a soma dos lançamentos.

**Onde liga**
- `creditos.reservar`, `cobrar`, `liberar`, `adicionar` e `saldo`. A assinatura das funções não muda.

**Pronto quando**
- Dois pedidos simultâneos nunca reservam além do saldo (teste com concorrência).
- Reiniciar no meio de uma reserva não deixa crédito preso.
- Um estorno é um lançamento novo, nunca uma edição.

### 3.5 Assinaturas

**Desenho**
- Plano = créditos por mês + limites (duração máxima, modos permitidos, vídeos ao mesmo tempo).
- Na renovação, um lançamento `assinatura` com os créditos do mês.
- Sem acúmulo infinito: teto de saldo de assinatura.

**Onde liga**
- Os limites entram onde já existem hoje (`hospedagem.MAX_VIDEOS`, `MAX_PRODUCOES`, `ias.MODOS`), lidos da conta em vez do ambiente.

**Pronto quando**
- Renovar duas vezes no mesmo período não credita duas vezes (chave de idempotência pelo período).

### 3.6 Administração

**Desenho**
- Hoje há um token só. Para o serviço: administradores são contas com papel `admin`, que entram pelo mesmo login.
- Toda ação de admin vira lançamento ou registro de auditoria: quem, quando, o quê, antes e depois.

**Onde liga**
- `hospedagem.e_admin` passa a consultar o papel da conta.
- As rotas `/api/v/admin` e `/api/v/creditos` continuam as mesmas.

**Pronto quando**
- Um ajuste de créditos sem motivo é recusado.
- O histórico de auditoria não pode ser editado pela interface.

### 3.7 Uso e limites

**Desenho**
- Os contadores de hoje (por hora e por dia) passam a valer por conta, além de por sessão.
- O teto diário do site em US$ continua: é a proteção contra um erro de preço.

**Pronto quando**
- Uma conta no limite recebe 429 com mensagem clara.
- As outras contas não são afetadas.

### 3.8 Pagamentos (futuro)

**Desenho**
- Checkout hospedado pelo provedor de pagamento: o app nunca toca no número do cartão.
- O crédito só entra pelo webhook assinado do provedor. O retorno do navegador nunca credita.
- O id do pagamento é a chave de idempotência do lançamento `compra`.

**Onde liga**
- Uma rota nova de webhook que chama `creditos.adicionar(conta, n, obs, referencia=id_pagamento)`.

**Pronto quando**
- O mesmo webhook entregue duas vezes credita uma vez.
- Assinatura inválida é recusada.
- O reembolso gera estorno.
- Nada disso roda sem as chaves do ambiente de produção.

## 4. Ordem sugerida

1. Banco com transação para o razão (3.4). Tudo depende disso.
2. Login por link mágico e contas (3.1 e 3.2).
3. Painel (3.3) e limites por conta (3.7).
4. Pagamento avulso de créditos (3.8).
5. Depois, assinatura (3.5).
6. A administração por papel (3.6) entra junto com as contas.
