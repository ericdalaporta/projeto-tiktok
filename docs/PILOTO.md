# Piloto real no fal.ai (preparado, travado, não autorizado)

O piloto responde se os modelos baratos servem para anúncios de verdade. Está pronto no laboratório (seção Piloto, `piloto.py`), mas **não foi executado**: o gasto autorizado é R$ 0. Depois da limpeza do legado, este é o próximo marco: validar som e imagem de verdade, não aumentar o software.

> **Redesenhado em 2026-12-15** para os planos de 720p/1080p e os modos de criação. A versão anterior (480p, três
> modelos, US$ 2 de depósito) está no histórico do git.

## Missão 7: piloto em etapas e três orçamentos (não executado)

O piloto foi reorganizado em **etapas independentes**; cada uma tem confirmação própria no laboratório e só roda se a
anterior aprovar. Valores gerados por `docs/relatorio/tabelas_missao7.py` (a partir de `piloto.orcamentos()`).

| Etapa | O que testa | Onde |
|---|---|---|
| A — núcleo 720p | LongCat × Mischief nos 4 modos (a fase 1 abaixo) | Piloto → "Executar" |
| B — Moda | 1 estilo por vez, pessoa fictícia, sem narração, 10 s 720p, pipeline B (`piloto.estimativa_moda()`: até US$ 0,262 por anúncio) | Piloto → "Piloto da Moda" (exige um 720p aprovado na etapa A) |
| C — voz e legendas | 8 prévias de voz e as narrações da etapa A; legendas são locais (grátis) | junto da etapa A |
| D — Premium 1080p | 1 clipe por candidato 1080p (fase 2 abaixo) | só depois de A |
| E — validação comercial | 5–10 testadores com vídeos já gerados; **sem nova inferência** | fora do app |

| Orçamento | Anúncios (Moda) | Repetições | 1080p | Esperado | Teto | Depósito | Incerteza |
|---|---|---|---|---|---|---|---|
| Mínimo | 4 (0) | 0 | não | R$ 2,88 (US$ 0,51) | R$ 5,40 (US$ 0,97) | US$ 10 ≈ R$ 55,89 | alta: 4 anúncios em 2 modos não aprovam os outros modos, o quadro POV nem a Moda |
| **Equilibrado (núcleo + Moda)** — recomendado | 15 (4) | 1 | não | R$ 10,79 (US$ 1,93) | R$ 22,99 (US$ 4,11) | US$ 10 ≈ R$ 55,89 | média: 1 anúncio por combinação; refação real medida em ~15 anúncios |
| Ampliado | 20 (6) | 3 | sim | R$ 17,49 (US$ 3,13) | R$ 41,86 (US$ 7,49) | US$ 10 ≈ R$ 55,89 | média-baixa para 720p; o 1080p continua com 1 amostra só |

**Depósito ≠ consumo.** O fal exige uma recarga mínima (US$ 10 ≈ R$ 55,89 com IOF/câmbio); o que o piloto
**consome** é o "esperado" (teto no pior caso). O restante do depósito fica como saldo na conta do fal, não é gasto.
Nenhuma etapa foi executada: gasto real desta missão = R$ 0.

## Perguntas que ele responde

1. Qual modelo 720p (LongCat ou Mischief 1) dá movimento natural e preserva o produto?
2. Os modos POV ficam críveis sem o quadro preparado (pipeline A), ou o quadro POV (pipeline B) é necessário?
3. Quanto custa de verdade um anúncio aproveitável (com refação)? O Essencial cabe em R$ 0,75? O Pro em R$ 1,14?
4. Qual voz ElevenLabs soa mais natural em pt-BR?
5. Algum 1080p nativo justifica o Premium (qualidade e custo)?
6. A ampliação local 720p → 1080×1920 é aceitável a olho?

## Configuração exata (`piloto.py`)

| Item | Valor |
|---|---|
| Modelos de vídeo (fase 1) | LongCat Distilled 720p (`fal-ai/longcat-video/distilled/image-to-video/720p`) · Mischief 1 720p (`tbc/mischief-1/image-to-video`) |
| Modos | POV Unboxing, POV Review, Demonstração, Cinematográfico (este sem narração: confere a produção muda) |
| Anúncio | 10 s (Essencial), 3 cenas de IA, mesmo roteiro e mesma voz nos dois modelos |
| Quadro POV (pipeline B) | FLUX.2 Flash Edit (`fal-ai/flux-2/flash/edit`) em um anúncio de cada modo POV |
| Voz | ElevenLabs Eleven v4 Turbo (`elevenlabs/tts/eleven-v4-turbo`), voz Júlia; 8 prévias com a mesma frase (Júlia, Sara, Gui, Bruno, Rogério, Raquel, Aline, Daniel) |
| Texto (leitura e roteiro) | só modelo gratuito (OpenRouter `:free` ou cota gratuita do Gemini) |
| Fase 2 (só se a fase 1 aprovar um 720p) | 1 clipe 1080p de cada candidato com o mesmo primeiro quadro: LTX 2.3 Fast no fal (6 s) e Pruna P-Video na Runware (5 s) |
| Exportação | 1080×1920 (720p ampliado; a fase 2 mede o 1080p nativo) |
| Ordem | um anúncio por vez |

## Orçamento itemizado (preços públicos conferidos em 2026-12-14/15)

| Fase | Item | Qtde | US$ unit. | US$ |
|---|---|---|---|---|
| 1 | Anúncio LongCat 720p, 10 s (3 cenas + 1 refeita) | 4 | 0,1737 | 0,6948 |
| 1 | Anúncio Mischief 1 720p, 10 s (3 cenas + 1 refeita) | 4 | 0,2000 | 0,8000 |
| 1 | Narração Eleven v4 Turbo (uma por modo narrado, usada nos dois modelos) | 3 | 0,00816 | 0,0245 |
| 1 | Quadros POV preparados, FLUX.2 Flash Edit (3 quadros por anúncio) | 2 | 0,0600 | 0,1200 |
| 1 | Prévias de voz (frase padrão) | 8 | 0,0032 | 0,0256 |
| | **Subtotal fase 1** | | | **1,6649** |
| 2 | Clipe LTX 2.3 Fast 1080p, 6 s (fal) | 1 | 0,3600 | 0,3600 |
| 2 | Clipe Pruna P-Video 1080p, 5 s (Runware) | 1 | 0,2000 | 0,2000 |
| | **Total** | | | **2,2248** |
| | **Teto com 25% de folga** | | | **2,7809 ≈ R$ 15,55** (cotação 5,40 + IOF 3,5%) |

- Cabe no alvo do piloto (US$ 3,50) e na faixa que o fundador pode autorizar (R$ 15–25).
- Erros 5xx do fal não são cobrados (FAQ oficial). As cenas estão no pior caso (cada cena inteira em IA).
- **Runware:** o clipe Pruna da fase 2 roda na Runware, que só libera vídeo com fatura paga ou US$ 5 comprados (o
  bônus promocional não basta). Se o fundador não quiser outra conta paga, a fase 2 fica só com o LTX no fal
  (US$ 0,36) e o total cai para US$ 2,02.

## Depósito

- O fundador informou que o painel de cobrança da conta dele no fal pede **recarga mínima de US$ 10 (≈ R$ 55,89)**.
  O guia geral do fal citava US$ 1, que não vale para esta conta.
- O piloto usa ≈ US$ 2,2–2,8; o resto fica como saldo (créditos comprados valem 365 dias).
- **Nada foi depositado.** Sem cartão salvo, sem recarga automática.
- **Antes de tudo:** revogar a chave do fal que foi exposta numa conversa anterior e gerar uma nova, colocada só no
  `.env` (hoje `FAL_KEY` não está no `.env`; o laboratório mostra "não configurado").

## Creatify Boreal

- **Não está disponível no fal hoje (14/12/2026).** A API pública de modelos responde "não encontrado" para `creatify/boreal` e variações, e a página do modelo dá 404. O catálogo do fal só lista a Creatify Aurora (avatar, US$ 0,07–0,14/s, aposentadoria anunciada para 03/01/2027).
- Fontes de terceiros citam US$ 0,01/s em 720p, com áudio próprio (fala e música).
- Mesmo de volta, não ajuda neste piloto:
  - custa o mesmo que LongCat 720p e Mischief 720p, e o dobro das opções de 480p;
  - o áudio dele teria de ser descartado (o app usa a própria narração).
- Reavaliar se ele voltar ao catálogo com preço publicado.

## Travas (todas precisam abrir)

1. `FAL_KEY` no servidor (no `.env`, nunca no código).
2. Saldo lido da conta fal (consulta gratuita no laboratório) maior que o orçamento da rodada.
3. Teto mensal de gasto real (laboratório) maior ou igual ao orçamento da rodada.
4. `PILOTO_AUTORIZADO=1` no ambiente do servidor: uma decisão do dono, fora da página.
5. O dono digita o valor do orçamento na confirmação.

Cada anúncio passa pelo mesmo caminho dos clientes:
- reserva e autorização antes de cada chamada;
- gasto registrado por chamada;
- pendência enquanto o provedor não responde.

Dois pilotos não rodam ao mesmo tempo. Se a preparação comum falhar, os outros pedidos são encerrados sem gerar nada.

## O que o dono faz

1. Revogar a chave exposta; criar uma nova com permissão de inferência. Sem cartão salvo e **sem recarga automática**.
2. Depositar a recarga mínima que o painel pede (US$ 10) e pôr `FAL_KEY` só no `.env`.
3. Opcional: `MAX_CENAS_SIMULTANEAS=2` no `.env`, para respeitar o limite de 2 pedidos simultâneos de contas novas.
4. No laboratório: ler o saldo e rodar `docs/pesquisa/precos_fal.py` de novo.
5. Escolher uma foto real e comercialmente utilizável, **com foto da embalagem** (para o POV Unboxing).
6. Teto mensal = US$ 2,80 (o teto do piloto) e `PILOTO_AUTORIZADO=1`. Ele cobre o **esperado** do Equilibrado (US$ 1,93), não o
   pior caso (US$ 4,11): se o pior caso acontecer, o teto para o piloto antes do fim (proteção). Conciliação completa em
   `docs/MISSAO_9.md` §8 e em `docs/FINANCAS_PILOTO.md` (Missão 10): na ordem sugerida, os quatro modos do núcleo
   cabem no teto até no pior caso; só a Moda e a repetição podem ficar de fora. Câmbio: o piloto soma só o IOF (3,5%),
   as projeções somam IOF + spread (6%); unificar é decisão do fundador.
7. Gerar as 8 prévias de voz, ouvir e aprovar as que soarem naturais, com as notas da rubrica (`vozes.RUBRICA`, ver
   `docs/MISSAO_9.md` §3). A voz do anúncio precisa estar aprovada e visível. As 10 vozes principais incluem Lara e Léo,
   que o piloto não ouve (+US$ 0,0064, 2 × US$ 0,0032, se o fundador quiser incluí-las).
8. Executar o piloto modo a modo (o seletor de modo fica ao lado do botão; a confirmação pede o valor exato em reais).
9. Avaliar lado a lado (seção de anúncios) e registrar as notas.
10. Opcional: segunda rodada com outro produto.
11. No simulador, usar **"Simular com o medido"**. O custo real por tentativa e a refação observada saem do razão e substituem a tabela de preços.
12. Aprovar só o que passou. Só então rever planos e preços (nada de preço final com base em estimativa).
13. Depois do piloto: `PILOTO_AUTORIZADO` de volta a vazio e teto mensal a 0 até a próxima decisão.

## Como avaliar (rubrica humana)

Assista a cada anúncio **no celular, em tela cheia, com som**, duas vezes. Dê as notas antes de comparar com os outros modelos.
- Notas de 1 a 5. **1:** inaceitável. **3:** publicaria com ressalva. **5:** parece gravado por um criador de verdade.
- Registre no laboratório (seção de anúncios) e anote o porquê de cada nota abaixo de 3.

| Critério | O que olhar | Eliminatório |
|---|---|---|
| Fidelidade do produto | formato, cor, quantidade, logotipo e texto iguais à foto do começo ao fim | **sim**: produto trocado, derretido ou com texto reescrito = 1 |
| Mãos e física | dedos, pegada, nada surgindo ou sumindo | **sim**: mão deformada visível = 1 |
| Movimento | natural, sem "imagem parada" e sem tremedeira | não |
| Gancho (primeiros 2 s) | daria vontade de parar de rolar? | não |
| Narração | pronúncia de valores, unidades e marcas; naturalidade; ritmo | **sim**: valor ou nome errado = 1 |
| Legenda | legível, dentro da área segura, no tempo da fala | não |
| Verdade | nada que o produto não tem (medida, material, resultado, oferta) | **sim**: alegação inventada = 1 |
| Venderia? | você publicaria isto na sua loja hoje? | — |

## Critérios de aceite

**Um modelo é aprovado para um plano quando:**
- nenhum critério eliminatório recebeu 1;
- a média de fidelidade, mãos e narração é **≥ 3,5**;
- "Venderia?" é **≥ 3**;
- o custo real medido (razão, com refação) cabe no teto do plano;
- o portão de defeito fatal não barrou mais que **1 em cada 4 cenas**.

**Decisões:**
- Se nenhum modelo 720p passar: o Essencial e o Pro não podem ser vendidos como estão.
- Se os POV só ficarem críveis com o quadro preparado: o custo do quadro (≈ US$ 0,06 por anúncio) não cabe na meta do Essencial; o POV passa a ser só do Pro ou a meta muda.
- Se nenhum 1080p nativo passar ou couber: o Premium continua "em validação" (ver `docs/COMERCIAL.md`).
- Se só passar com refação frequente: use "Simular com o medido". Se a margem ficar negativa, o preço ou a franquia mudam antes de qualquer cliente.
- Voz: aprovar só as vozes com pronúncia ≥ 4. Os números são ditos por extenso pelo app (`fala.py`), mas a pronúncia real só se confirma ouvindo.
- Registre também a **duração final** de cada anúncio. A montagem aceita até duração + 2,5 s antes de acelerar a voz; um anúncio "de 15 s" pode sair com ~17 s.

## Mudanças da auditoria pré-piloto que afetam o piloto

- **Reserva por pedido.**
  - Cada pedido reserva o pior caso das cenas e da voz **mais uma cena refeita**, até o teto do plano de teste (US$ 0,40).
  - Uma cena preta, parada, sem imagem, incompleta ou ilegível é refeita uma vez. Se continuar, o pedido falha sem entregar.
  - A estimativa acima já contava uma cena refeita por anúncio.
  - Os três pedidos reservados somam ≈US$ 0,47, abaixo do teto mensal sugerido na época (US$ 1,20; **superado** pelo
    passo 6 acima, US$ 2,80).
- O LongCat agora pede a duração exata da cena em quadros (antes, até 0,25 s a menos).
- O pedido aos modelos vai todo em inglês quando a análise traz a descrição em inglês. Nenhum modelo reescreve o pedido.
- Detalhes em `docs/AUDITORIA_PRE_PILOTO.md`.

## Mudanças da reconstrução do produto (modos, idioma e prontidão do fal)

- **Prontidão:** o laboratório tem a aba **Prontidão para publicar** (`GET /api/lab/prontidao`), com seis estados
  separados e a evidência de cada um. Hoje, sem `FAL_KEY` neste computador:

  | Estado | Situação |
  |---|---|
  | Configurado | não |
  | Autenticado | não testável |
  | Com saldo | desconhecido; o saldo nunca foi lido e não é presumido |
  | Preparado tecnicamente | os modelos estão ativos e com preço conferido, mas falta a chave |
  | Testado na prática | não |
  | Aprovado para produção comercial | não |

- **Conferências gratuitas** (só leitura, sem inferência, a chave nunca aparece):
  - "Conferir chave (grátis)": consulta de status de um pedido inexistente na fila;
  - "Ler saldo (grátis)": API de cobrança do fal. A resposta HTTP é guardada (`fal_billing_status`), porque a chave
    pode não ter permissão de leitura de cobrança.
- **Modos:** o piloto continua com o formato das rodadas anteriores. Para comparar os modos (`docs/POV.md`), rode uma
  rodada por modo com o mesmo produto:
  - POV Review e Cinematográfico primeiro (o Cinematográfico não tem custo de quadro);
  - depois POV Unboxing, com a foto da embalagem.
  - O quadro POV (FLUX.2 Flash Edit, ~US$ 0,010–0,020 por cena) só entra quando o modelo for aprovado. Até lá, o
    pipeline é o A (mãos criadas direto pelo modelo de vídeo).
- **Idioma:** o piloto avalia só pt-BR. Inglês e espanhol estão implementados (roteiro, voz, legendas e post), mas a
  pronúncia não foi ouvida. Avaliar exige prévias reais pagas, que não foram autorizadas.
- **Gasto autorizado:** continua R$ 0. Nada desta mudança gerou gasto.
