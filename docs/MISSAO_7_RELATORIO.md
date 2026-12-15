# Cenara — Relatório da Missão 7

**Data:** 15/12/2026 · **Branch:** `app-simples` · **Ponto de partida:** `e40228d` · **Marca:** Cenara (provisória)

**Gasto real desta missão: R$ 0,00.** Nenhuma inferência paga, compra de crédito, recarga, assinatura, recurso de
design, provisionamento de nuvem, implantação pública, publicação real ou pagamento real. Créditos promocionais da
Magic Hour intocados. Nenhum segredo impresso ou copiado; a chave do fal exposta antes **não** foi reutilizada.

Legenda de situação usada em todo o relatório:

| Situação | Significado |
|---|---|
| **Pronto** | implementado, testado automaticamente e verificado |
| **Pronto, não validado** | software pronto e testado, mas a qualidade real depende do piloto pago (não autorizado) |
| **Demonstração** | funciona só com dados fictícios rotulados; fonte real bloqueada |
| **Preparado** | código e testes prontos, desligado de propósito (ex.: pagamento real) |
| **Pesquisado** | só pesquisa documentada, sem código |
| **Pendente** | não feito |

---

## 1. Resumo executivo

- **P0 (confiabilidade):** fila de produção com limite global e por cliente (fila não é falha; a posição aparece para
  o cliente); 25 anúncios simultâneos com provedores simulados: **25 entregues, 0 falhas**. Lentidão do teste
  ponta a ponta corrigida (Whisper rodava em narração simulada). **Pronto.**
- **Defeitos do piloto:** 10 defeitos corrigidos (franquia por rodada, custo do pipeline B, quadro POV executado,
  reservas sem órfãos, início concorrente recusado, aprovação por modelo e modo com evidência, 720p real na Runware,
  1080p nativo executável). Um erro de sintaxe no `lab.js` publicado em `6bc584c` foi achado e corrigido, com teste
  que impede a repetição. **Pronto.**
- **Modo Moda:** pessoa adulta fictícia (ou foto com autorização registrada), 6 estilos, mulher/homem, uma tomada
  contínua 720p a partir de um quadro de referência, sem narração, texto opcional na tela. ≈ **R$ 0,84 por vídeo de
  10 s**. **Pronto, não validado** (falta o piloto B).
- **Economia:** simulador ampliado (`economia.py`). Essencial e Pro fecham em 720p mesmo com uso total. **O Premium
  1080p nativo com 60 vídeos de 20 s não fecha** (−R$ 421/cliente/mês com LTX): três alternativas para decisão.
- **P2:** inteligência do criador e radar de produtos funcionam **só em demonstração** (dados fictícios rotulados):
  não há fonte oficial liberada (API do TikTok não registrada; TikTok Shop Affiliate sem Brasil confirmado; FastMoss sem
  termos de redistribuição).
- **P3:** proteção SSRF nos downloads de provedores; plano de hospedagem para 100 clientes e 3.000 vídeos/mês; kit de
  marketing com vídeo de divulgação feito só com telas reais (FFmpeg, R$ 0).
- **P4:** adaptador Asaas (sandbox) com webhook idempotente e testado contra eventos duplicados, atrasados, inválidos
  e fora de ordem; **pagamento real desligado**. Proposta de afiliados.
- **Testes:** backend 451/451; frontend 44/44; ponta a ponta 16/16; build ok. Detalhes na seção 24.

## 2. Orçamento e travas

| Item | Autorizado | Gasto |
|---|---|---|
| Inferência de IA paga | R$ 0 | R$ 0 |
| Crédito/recarga/assinatura | R$ 0 | R$ 0 |
| Nuvem, domínio, design | R$ 0 | R$ 0 |
| Pagamentos reais | nenhum | nenhum |

Travas mantidas: chave de provedor nunca vai para o cliente; o cliente nunca vê modelo, provedor, custo ou crédito
(a palavra "modelo" não aparece em texto do cliente — conferido por teste); pagamento real exige
`ASAAS_AMBIENTE=producao` **e** `PAGAMENTOS_REAIS=1`; publicação real continua simulada.

**Vídeo de referência:** `data/files/d3b119ea55a84f8e933c46e6f8195a26.mp4`, SHA-256
`46703db45abba0b8a79564c69d96996e4f6f4c513446b6396e2269eb5b1e44e3` — conferido antes de cada commit, inalterado.

## 3. Checkpoints

| Commit | Conteúdo |
|---|---|
| `e40228d` | ponto de partida (Missão 6) |
| `6bc584c` | Missão 7 P0/P1: confiabilidade, piloto corrigido, modo Moda |
| (este commit) | economia, Moda no piloto, radar, inteligência do criador, Asaas, SSRF, marketing, relatório |

## 4. P0 — Confiabilidade e concorrência (Pronto)

- **Fila de produção** (`comercial.py`): limite global de produções simultâneas e limite por cliente; o pedido além
  do limite **espera** (não falha) e o cliente vê a posição na fila. Pedido duplicado pela mesma chave não gera
  segunda produção; início concorrente do piloto é recusado.
- **Reservas financeiras** (`financeiro.py`, SQLite WAL, `BEGIN IMMEDIATE`): reserva atômica antes de cada gasto;
  reservas pendentes de produção interrompida são liberadas (sem órfãos).
- **Etapas pesadas** (Whisper, FFmpeg) sob semáforo próprio; narração simulada não passa mais pelo Whisper.

**Medição de carga** (`tests/carga/producao.py`, provedores simulados, máquina de 8 CPUs/16 GB):

| Cenário | Resultado |
|---|---|
| 10 simultâneos, antes | 441,6 s no total |
| 10 simultâneos, depois | 148 s (−66%) |
| 10 simultâneos + 6 processos queimando CPU | 233,8 s |
| **25 de uma vez** | **25 entregues, 0 falhas**, 430,9 s no total; por anúncio mín. 47,3 / mediana 240,1 / máx. 429,9 s |
| Recursos (25) | CPU média 597% (pico 765%), memória média 1.094 MB (pico 1.568 MB), 11 processos filhos no pico, disco +247 MB |
| Responsividade (25) | GET mediana 0,061 s, p95 0,266 s, máx. 1,1 s; POST máx. 3,42 s; posição na fila visível |

Limite: provedores simulados — mede o software (fila, composição, FFmpeg), não o tempo real dos provedores.

## 5. Defeitos do piloto corrigidos (Pronto)

| Defeito | Correção |
|---|---|
| franquia consumida por anúncio do piloto em vez de por rodada | franquia por rodada |
| custo do pipeline B (quadro POV) fora da estimativa | somado à estimativa e ao teto |
| quadro POV estimado mas não executado | executado nos modos POV com quadro |
| embalagem não chegava à produção do piloto | propagada |
| fase 2 (1080p nativo) não executável | executável, só depois da fase 1 aprovada |
| reserva órfã em falha no meio | liberada |
| dois pilotos ao mesmo tempo | o segundo é recusado (409) |
| aprovação genérica | aprovação por modelo **e** por modo, com evidência registrada |
| Runware devolvia resolução diferente da pedida | 720p real conferido; o fal recusa quando ignora a resolução |
| `lab.js` com parêntese a mais (publicado em `6bc584c`) | corrigido + teste `node --check` em todos os scripts do laboratório |

## 6. Modo Moda — produto (Pronto, não validado)

Detalhes em `docs/MODA.md`. O cliente escolhe: foto da peça (obrigatória), outra foto da peça, quem veste
(mulher/homem fictícios), foto de pessoa real **só com autorização declarada** (`moda-pessoa-v1`, guardada com data),
um de 6 estilos (selfie no espelho, gravando com o celular, pose natural, apresentação da peça, lookbook, caimento em
movimento) e até 90 caracteres de texto na tela. Sem narração, sem voz, sem reconhecimento de fala, sem troca de
rosto, sem personagem persistente, sem LoRA. Saída 9:16 720p nativa, 10 s (Essencial) ou 15 s (Pro).

Exemplo na galeria: vídeo Mixkit (licença gratuita conferida), rotulado **ilustrativo** — não é saída do Cenara.

![Moda — etapa 2 (desktop, claro)](ui/capturas/missao7/criar-2-moda_1440x900_light.jpg)

## 7. Moda — pipelines e licenças (Pesquisado + implementado)

| Pipeline | Situação |
|---|---|
| A — vídeo direto da foto da peça | descartada (a pessoa é inventada no 1º quadro; a peça deforma) |
| **B — quadro de referência (FLUX.2 Flash Edit) + 1 tomada 720p** | **implementada** |
| C — prova virtual (FASHN v1.6, US$ 0,075) + quadro + tomada | documentada; só se o piloto B deformar a peça |
| CatVTON / IDM-VTON / catvton-flux | **proibidos**: licenças não comerciais (CC BY-NC-SA; FLUX.1 dev) |

Riscos: o TikTok exige rótulo de IA em conteúdo realista (a publicação marca `is_aigc`); a ANPD trata mídia sintética
de pessoa real sob a LGPD (biometria pode ser dado sensível). O texto de autorização **precisa de revisão jurídica**.

## 8. Moda — economia

Gerado por `docs/relatorio/tabelas_missao7.py` (inclui 30% de refação, 15% de falha do quadro, câmbio R$ 5,40 + 6%).

| Duração | Resolução | Pipeline | Quadro | Prova virtual | Vídeo | Total US$ | Total R$ | Com entrega |
|---|---|---|---|---|---|---|---|---|
| 10 s | 720p | B | US$ 0,0172 | — | US$ 0,1300 | US$ 0,1472 | R$ 0,84 | R$ 0,87 |
| 10 s | 720p | C | US$ 0,0172 | US$ 0,0862 | US$ 0,1300 | US$ 0,2335 | R$ 1,34 | R$ 1,37 |
| 15 s | 720p | B | US$ 0,0172 | — | US$ 0,1950 | US$ 0,2122 | R$ 1,21 | R$ 1,24 |
| 15 s | 720p | C | US$ 0,0172 | US$ 0,0862 | US$ 0,1950 | US$ 0,2985 | R$ 1,71 | R$ 1,74 |
| 20 s | 1080p (LTX 2.3 Fast) | B | US$ 0,0172 | — | US$ 1,5600 | US$ 1,5772 | R$ 9,03 | R$ 9,06 |
| 20 s | 1080p (LTX 2.3 Fast) | C | US$ 0,0172 | US$ 0,0862 | US$ 1,5600 | US$ 1,6635 | R$ 9,52 | R$ 9,55 |
| 20 s | 720p | B | US$ 0,0172 | — | US$ 0,2600 | US$ 0,2772 | R$ 1,59 | R$ 1,62 |

Conclusão: Moda em 720p cabe no Essencial e no Pro com a mesma ordem de custo dos outros modos. Moda 1080p de 20 s
custa ~11× mais.

## 9. Arquitetura de cenas e custo por vídeo

O que define o custo é **quantos segundos são cobrados**, não o provedor (nenhum concorrente encontrado é mais
barato que US$ 0,01/s em 720p nativo).

| Arquitetura (10 s, 720p) | Cobrado | Custo com refação |
|---|---|---|
| LongCat, 1–2 cenas | 10 s | US$ 0,13 (≈ R$ 0,74) |
| Mischief, 2 × 5 s | 10 s | US$ 0,13 |
| 3 cenas (clipes mínimos) | ~15 s | US$ 0,195 |
| 1 cena de 10 s em modelo de clipe curto | — | inviável |

| Modo (10 s, 720p) | US$ | R$ |
|---|---|---|
| narrado | 0,1412 | 0,81 |
| mudo | 0,1330 | 0,76 |
| POV com quadro | 0,1872 | 1,07 |
| Moda | 0,1472 | 0,84 |

1080p: LTX 10 s em 1 tomada US$ 0,78; 3 cenas (18 s cobrados) US$ 1,40. 20 s 1080p: LTX US$ 1,56; Wan na Runware
2 × 10 s US$ 0,975; Pruna 2 × 10 s US$ 1,04.

## 10. Estratégia comercial

| Plano | Preço | Vídeos | Duração | Resolução | Situação |
|---|---|---|---|---|---|
| Essencial | R$ 59,90 | 30 | 10 s | 720p | fecha (contribuição R$ 21,24/cliente com uso total) |
| Pro | R$ 99,90 | 40 | 15 s | 720p | fecha (R$ 30,12/cliente com uso total) |
| Premium | R$ 199,90 | 60 | 20 s | 1080p | **não fecha** em 1080p nativo — ver seção 12 |

Premissas (todas em `economia.py`, alteráveis): imposto 6% (ilustrativo, Simples depende do enquadramento), Pix
R$ 1,59, reembolsos 2%, suporte R$ 1,50/cliente, armazenamento R$ 0,02 e processamento R$ 0,01 por vídeo,
hospedagem R$ 0/150/900/7.500 e custos fixos R$ 150/400/1.500/6.000 para 10/100/1.000/10.000 clientes, margem-alvo 30%.

## 11. Simulador ampliado

Contribuição por cliente e resultado operacional mensal (após hospedagem e fixos) para 10/100/1.000/10.000 clientes.
"Máx. sustentável" = custo total por vídeo que ainda deixa 30% de margem.

| Proposta | Preço | Vídeos | Duração | Resol. | Uso | Custo total/vídeo | Contribuição/cliente | Máx. sustentável/vídeo | Resultado 10 | 100 | 1.000 | 10.000 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Essencial | R$ 59,90 | 30 | 10 s | 720p | 100% | R$ 0,97 | R$ 21,24 | R$ 0,96 | R$ 77,44 | R$ 1.724,45 | R$ 20.344,47 | R$ 213.944,67 |
| Essencial | R$ 59,90 | 30 | 10 s | 720p | 60% | R$ 0,97 | R$ 32,94 | R$ 1,61 | R$ 194,41 | R$ 2.894,12 | R$ 32.041,16 | R$ 330.911,60 |
| Pro | R$ 99,90 | 40 | 15 s | 720p | 100% | R$ 1,43 | R$ 30,12 | R$ 1,28 | R$ 166,19 | R$ 2.611,93 | R$ 29.219,26 | R$ 302.692,63 |
| Pro | R$ 99,90 | 40 | 15 s | 720p | 60% | R$ 1,43 | R$ 52,99 | R$ 2,14 | R$ 394,86 | R$ 4.898,60 | R$ 52.086,04 | R$ 531.360,38 |
| R$ 79,99 · 20 · 10 s | R$ 79,99 | 20 | 10 s | 720p | 100% | R$ 0,97 | R$ 49,47 | R$ 2,02 | R$ 359,75 | R$ 4.547,45 | R$ 48.574,51 | R$ 496.245,11 |
| R$ 79,99 · 20 · 15 s | R$ 79,99 | 20 | 15 s | 720p | 100% | R$ 1,43 | R$ 40,39 | R$ 2,02 | R$ 268,86 | R$ 3.638,55 | R$ 39.485,53 | R$ 405.355,32 |
| R$ 79,99 · 30 · 10 s | R$ 79,99 | 30 | 10 s | 720p | 100% | R$ 0,97 | R$ 39,73 | R$ 1,34 | R$ 262,27 | R$ 3.572,73 | R$ 38.827,27 | R$ 398.772,67 |
| R$ 79,99 · 30 · 15 s | R$ 79,99 | 30 | 15 s | 720p | 100% | R$ 1,43 | R$ 26,09 | R$ 1,34 | R$ 125,94 | R$ 2.209,38 | R$ 25.193,80 | R$ 262.437,98 |
| R$ 79,99 · 40 · 10 s | R$ 79,99 | 40 | 10 s | 720p | 100% | R$ 0,97 | R$ 29,98 | R$ 0,99 | R$ 164,80 | R$ 2.598,00 | R$ 29.080,02 | R$ 301.300,22 |
| R$ 79,99 · 40 · 15 s | R$ 79,99 | 40 | 15 s | 720p | 100% | R$ 1,43 | R$ 11,80 | R$ 0,99 | −R$ 16,98 | R$ 780,21 | R$ 10.902,06 | R$ 119.520,63 |
| R$ 79,99 · 50 · 10 s | R$ 79,99 | 50 | 10 s | 720p | 100% | R$ 0,97 | R$ 20,23 | R$ 0,79 | R$ 67,33 | R$ 1.623,28 | R$ 19.332,78 | R$ 203.827,78 |
| R$ 79,99 · 50 · 15 s | R$ 79,99 | 50 | 15 s | 720p | 100% | R$ 1,43 | −R$ 2,49 | R$ 0,79 | −R$ 159,90 | −R$ 648,97 | −R$ 3.389,67 | −R$ 23.396,71 |
| R$ 79,99 · 60 · 10 s | R$ 79,99 | 60 | 10 s | 720p | 100% | R$ 0,97 | R$ 10,49 | R$ 0,65 | −R$ 30,14 | R$ 648,55 | R$ 9.585,53 | R$ 106.355,33 |
| R$ 79,99 · 60 · 15 s | R$ 79,99 | 60 | 15 s | 720p | 100% | R$ 1,43 | −R$ 16,78 | R$ 0,65 | −R$ 302,81 | −R$ 2.078,14 | −R$ 17.681,40 | −R$ 166.314,05 |

As linhas com uso de 60% estão na saída completa de `docs/relatorio/tabelas_missao7.py`. Leitura: um plano de
R$ 79,99 é saudável até **40 vídeos de 10 s** ou **30 de 15 s**; 50–60 vídeos de 15 s dão prejuízo com uso total.

**Afiliados no simulador** (comissão recorrente sobre toda mensalidade, todos os clientes indicados, uso total):

| Plano | 10% | 20% | 30% |
|---|---|---|---|
| Essencial — contribuição/cliente | R$ 15,25 | R$ 9,26 | R$ 3,27 |
| Pro — contribuição/cliente | R$ 20,13 | R$ 10,14 | R$ 0,15 |

## 12. Premium — alternativas para decisão do dono

| Alternativa | Contribuição/cliente (uso total) | Observação |
|---|---|---|
| 1080p nativo, 60 × 20 s (LTX) | **−R$ 421,37** | inviável; máx. sustentável R$ 1,78/vídeo contra R$ 10,01 |
| 1080p nativo, 60 × 20 s (Wan, Runware) | −R$ 233,52 | inviável |
| 1080p nativo, 30 × 20 s (LTX) | −R$ 121,04 | inviável |
| **A — 1080p nativo, 12 × 20 s (LTX)** | R$ 59,15 | poucos vídeos; vende qualidade |
| **B — 1080p nativo, 20 × 15 s (Wan, Runware)** | R$ 73,41 | exige conta Runware (compra mínima US$ 5) |
| **C — "HD" 720p nativo, 60 × 20 s** | R$ 69,74 | volume alto; **não pode** ser vendido como 1080p nativo |

Recomendação técnica: **C** para volume, **A** se o diferencial for 1080p. Decisão comercial do dono; nenhuma é
anunciada antes do piloto D.

## 13. Inteligência do criador (Demonstração)

`perfil.py` + `GET /api/c/perfil/analise`: análise determinística e explicável (medianas por faixa de horário e de
duração; mínimo de 3 vídeos por grupo; cada recomendação diz o porquê e a confiança; aviso "é correlação, não
causa"). Fonte real: **bloqueada** — exigiria o app do TikTok registrado com `user.info.stats` e `video.list` (só
vídeos públicos do próprio usuário, via OAuth). Cliente real vê "indisponível"; só a conta simulada vê dados
fictícios, com selo **Demonstração**. Nada de senha, cookie ou raspagem. A Research API não foi presumida para uso
comercial.

## 14. Radar de produtos (Demonstração)

`radar.py` + `GET /api/c/radar` e `/radar/{id}`; tela `/radar` (busca, categorias, ordenação, detalhe, "Criar vídeo"
que preenche o rascunho e sugere o modo — Moda para roupas). Fontes:

| Fonte | Situação |
|---|---|
| TikTok Shop Affiliate APIs | bloqueada: Brasil não confirmado; exige Partner Center |
| FastMoss (US$ 0,01/chamada; MCP US$ 16–109/mês) | bloqueada: termos de redistribuição a clientes não encontrados |
| Raspadores | descartados (raspagem não autorizada) |
| Demonstração (12 produtos genéricos fictícios) | disponível só para conta simulada, rotulada |

Ranking licenciado nunca é compartilhado entre clientes sem permissão.

![Radar (desktop, claro)](ui/capturas/missao7/radar_1440x900_light.jpg)

## 15. Publicação no TikTok (Preparado, publicação real desligada)

Já implementado (`publicacao.py`): metadados com rótulo de IA (`is_aigc`), privacidade escolhida pela pessoa sem
valor padrão, divulgação comercial, conteúdo de marca nunca privado. Regras confirmadas: cliente não auditado só
publica como `SELF_ONLY`, até 5 usuários em 24 h, ~15 posts/dia por criador, 6 req/min por token. Caminho: registrar
o app → OAuth (`video.publish` ou `video.upload` para rascunho) → auditoria → publicação pública.

## 16. Infraestrutura para os primeiros 100 clientes (Pesquisado; nada provisionado)

**Demanda:** 100 clientes × 30 vídeos = 3.000 vídeos/mês (~100/dia, picos à noite).

| Recurso | Estimativa (medida com provedores simulados) |
|---|---|
| CPU | ~103 CPU-s por anúncio (597% × 431 s / 25) → ~86 CPU-h/mês; cabe numa máquina de 4 vCPU com folga |
| Memória | pico 1,6 GB com 25 simultâneos → máquina de 4–8 GB |
| Disco | ~10 MB por anúncio (final ~4,9 MB + intermediários) → ~30 GB/mês sem limpeza |
| Retenção proposta | intermediários 7 dias; vídeos finais 90 dias (aviso antes de apagar) → ~15 GB finais em regime |

Opções: **Oracle Always Free** (Ampere; doc oficial 4 OCPU/24 GB, relatos de corte para 2 OCPU/12 GB em 2026;
instância ociosa pode ser recolhida) — boa para o teste fechado, arriscada como única máquina de produção. Para
produção paga: uma VM pequena paga + armazenamento de objetos compatível com S3 (preços a conferir antes de contratar;
a premissa do simulador é R$ 150/mês para 100 clientes).

Caminho de migração (só quando necessário): SQLite → Postgres ao passar de uma instância; disco local →
armazenamento de objetos; tarefas em memória (`criador._running`) → fila persistente antes de vários trabalhadores.
Backups diários do banco e do `data/` são obrigatórios antes de cobrar.

## 17. Segurança

| Controle | Situação |
|---|---|
| **SSRF** no download do resultado do provedor | **Pronto (novo):** só https, todo endereço resolvido precisa ser público (bloqueia localhost, 10/8, 192.168/16, 169.254.169.254, IPv6 local), conferido também a cada redirecionamento (máx. 3); `tests/test_seguranca_download.py` |
| Envio de arquivos | tamanho declarado obrigatório, limite de MB, tipo conferido, arquivo só do próprio dono (`_meu_arquivo`) |
| Isolamento entre clientes | anúncios, produtos e prints conferidos pelo dono; testes de acesso cruzado |
| Credenciais | só no `.env`; só presença é verificada; cliente nunca envia chave de IA |
| Produção duplicada | chave de idempotência por pedido; limite de produções por cliente (429) |
| Reservas pendentes | atômicas, liberadas em falha |
| Webhook de pagamento | token comparado em tempo constante; 404 sem configuração |
| Limite de taxa geral (login, envio) | **Pendente** — necessário antes de abrir ao público |

## 18. Pagamentos — Asaas (Preparado; pagamento real desligado)

`pagamentos.py`: cobrança (Pix/boleto/cartão) no sandbox `api-sandbox.asaas.com/v3`; produção exige
`ASAAS_AMBIENTE=producao` **e** `PAGAMENTOS_REAIS=1`. Webhook `POST /api/pagamentos/asaas/webhook`:

- autenticação pelo cabeçalho `asaas-access-token` (token próprio, nunca a chave da API);
- **idempotente** pelo `id` do evento (entrega "pelo menos uma vez");
- **fora de ordem**: estados terminais não regridem; `OVERDUE` só a partir de pendente;
- valor ou referência divergente **não libera** o plano;
- `PAYMENT_CONFIRMED`/`RECEIVED` liberam o plano uma vez; estorno/contestação/remoção encerram o período.

Nenhuma afirmação do frontend é aceita como prova de pagamento. Tabelas novas: `cobrancas`, `eventos_pagamento`.
13 testes com transporte simulado (duplicado, atrasado, inválido, fora de ordem). Taxas: Pix e boleto R$ 1,59
(R$ 0,79 nos 3 primeiros meses); cartão a partir de 1,99% + R$ 0,49.

## 19. Afiliados — proposta (não implementada)

- Comissão de **20% só nas 3 primeiras mensalidades pagas** do indicado (recorrente para sempre a 20–30% derruba a
  contribuição do Pro para R$ 0,15–10 com uso total — seção 11).
- Liberada só após `PAYMENT_RECEIVED` **e** 7 dias (direito de arrependimento em compra on-line).
- Sem autoindicação, sem multinível, sem comissão sobre estorno; saque mínimo R$ 50 por Pix, manual no início.
- Registro em tabela própria do razão, ligada à cobrança; relatório para o afiliado sem dados do indicado.

## 20. Marketing orgânico (Pronto: kit inicial)

`marketing/` (fora do app e do Docker): `promo.py` gera um vídeo 9:16 de ~19 s só com **telas reais do app** e
FFmpeg (R$ 0) — `marketing/saida/promo_app.mp4`; `roteiros.md` com 10 roteiros; `README.md` com regras de verdade,
estratégia para os primeiros 100 clientes e calendário. Remotion: gratuito para empresas de até 3 pessoas; não
adotado (dependência e licença que muda com o tamanho). Nenhum depoimento ou resultado inventado.

## 21. Concorrentes

| Ferramenta | Preço público | Tipo de fonte |
|---|---|---|
| CreatOK | grátis; US$ 10/mês (lançamento) | secundária |
| Creatify | US$ 39/mês por 100 créditos (5 créditos por 15 s) | secundária |
| Arcads | ~US$ 11 por vídeo | secundária |
| TikTools Studio | 60 créditos por US$ 349,50 | oficial |
| TokStudio IA, BatchBot, Orbi, TokScale, Pippit | nenhum preço encontrado | — |
| **"60 vídeos por R$ 49,90"** | **não verificado** — nenhuma página pública encontrada | — |

## 22. Piloto revisado (não executado)

Etapas: **A** núcleo 720p · **B** Moda · **C** voz e legendas · **D** Premium 1080p · **E** validação comercial (sem
inferência). Cada etapa tem confirmação própria no laboratório. Detalhes em `docs/PILOTO.md`.

| Orçamento | Anúncios (Moda) | Repetições | 1080p | Consumo esperado | Teto | Depósito mínimo |
|---|---|---|---|---|---|---|
| Mínimo | 4 (0) | 0 | não | R$ 2,88 | R$ 5,40 | US$ 10 ≈ R$ 55,89 |
| **Equilibrado (núcleo + Moda)** | 15 (4) | 1 | não | **R$ 10,79** | **R$ 22,99** | US$ 10 ≈ R$ 55,89 |
| Ampliado | 20 (6) | 3 | sim | R$ 17,49 | R$ 41,86 | US$ 10 ≈ R$ 55,89 |

**Depósito não é consumo:** a recarga mínima fica como saldo; o consumo é o esperado (teto no pior caso).
Recomendação: **Equilibrado**.

## 23. Interface

Direção visual mantida (monocromática, sem laranja, barra lateral compacta). Novos: modo Moda na criação (estilo,
quem veste, texto, autorização), área "Descobrir" na visão geral (análise do perfil + acesso ao radar), tela `/radar`.
Capturas em `docs/ui/capturas/missao7/`: o conjunto completo (5 tamanhos × claro/escuro, PNG) é gerado por
`docs/ui/capturas.py`; uma seleção em JPG (1440×900 e 390×844, claro e escuro) fica versionada. Nenhuma página com
rolagem lateral. Achado nas capturas: o servidor não entregava o painel ao abrir `/radar` direto pelo endereço
(só pela navegação interna) — corrigido, com teste que lê todas as rotas do `router.tsx` e confere cada uma.

![Visão geral (celular, escuro)](ui/capturas/missao7/inicio_390x844_dark.jpg)

## 24. Testes e CI

| Conjunto | Resultado |
|---|---|
| Backend (`unittest discover`) | **451/451 OK** (160 s), com FFmpeg; 1 falha instável encontrada e corrigida (ver abaixo) |
| Frontend (`tsc -b`, `vitest`) | sem erros de tipo; 44/44 |
| Build do painel | ok |
| Ponta a ponta (`tests/e2e/cliente.py`, navegador real, provedores simulados) | 16/16 (o script ainda esperava 6 modos: atualizado para os 7) |
| Novos nesta missão | economia 14, pagamentos 13, descoberta 10, Moda 11, confiabilidade 26, SSRF 4 |

Falha instável: `DefeitoFatal.test_defeito_que_continua…` contava um número exato de envios; com a fila de produção,
uma cena que ainda esperava a vez quando o defeito virou fatal não é enviada (correto: economiza). O teste passou a
conferir o teto exato (no máximo uma refação) e que a cena ruim foi refeita — não foi enfraquecido.

CI (Windows e Docker): conferida após o push; resultado na `docs/CONTINUACAO.md`.

## 25. Prontidão, GO/NO-GO e próximos passos

**Prontidão (0–10, avaliação técnica):**

| Área | Nota | Motivo |
|---|---|---|
| Produção 720p (software) | 8 | fila, reservas, carga medida; qualidade real ainda não medida |
| Modo Moda | 6 | software pronto; nenhum vídeo real gerado |
| Economia/planos | 7 | simulador completo; premissas a confirmar com dados reais |
| Pagamentos | 5 | adaptador e webhook testados; sandbox real não exercitado |
| Segurança | 6 | SSRF, isolamento, uploads; falta limite de taxa geral |
| Infraestrutura | 3 | plano e medições; nada provisionado |
| Publicação TikTok | 4 | regras implementadas; app não registrado |
| Radar / inteligência do criador | 3 | só demonstração |
| Marketing | 4 | kit inicial; sem canal ativo |

**GO/NO-GO para o teste fechado pago:**

| Item | Estado |
|---|---|
| Revogar a chave do fal exposta e criar outra | **NO-GO até o dono fazer** |
| Piloto A aprovado (um 720p por modo) | NO-GO (não autorizado) |
| Piloto B (Moda) aprovado | NO-GO (não autorizado) |
| Revisão jurídica: termos, privacidade, autorização de imagem | NO-GO |
| Asaas: conta sandbox + teste ponta a ponta; depois produção | NO-GO |
| Hospedagem com backup | NO-GO |
| Limite de taxa geral | NO-GO |
| Fila, reservas, isolamento, SSRF, webhook idempotente | **GO** |
| Planos Essencial e Pro em 720p | **GO** (economia fecha) |
| Premium | decisão do dono (seção 12) |

**Próximos passos (em ordem):** 1) revogar a chave do fal; 2) autorizar o piloto Equilibrado (consumo esperado
R$ 10,79, teto R$ 22,99, depósito US$ 10); 3) decidir o Premium; 4) conta sandbox no Asaas; 5) revisão jurídica;
6) limite de taxa e hospedagem; 7) registrar o app do TikTok; 8) teste fechado com 5–10 afiliados.

Fontes de toda a pesquisa: `docs/pesquisa/MISSAO_7_FONTES.md` (acesso em 15/12/2026).
