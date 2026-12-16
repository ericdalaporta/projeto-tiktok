# Finanças do piloto: conciliação do câmbio e do teto (Missão 10, fase G)

Este documento **não muda nenhum valor**. Limites, preços, franquias, orçamentos e tetos continuam como estão. Um
teste (`tests/test_missao10.ConciliacaoSemMudarValores`) prende os números atuais. Todos os valores abaixo foram
recalculados pelo próprio código (`piloto.estimativa()`, `piloto.orcamentos()`, `economia.simular_plano()`), com a
cotação de referência de R$ 5,40 por US$.

## 1. As duas conversões que existem hoje

| Onde | Constante | Valor | O que soma ao dólar | Usada em |
|---|---|---|---|---|
| `economia.py` | `CAMBIO_EXTRA` | **6%** | IOF de 3,5% do cartão internacional + 2,5% de spread do banco (hipótese) | projeções comerciais, simulador de planos, margem, custo máximo por vídeo |
| `piloto.py` | `IOF_CARTAO` (antes `SPREAD_CARTAO`) | **3,5%** | só o IOF; **não** inclui o spread do banco | depósito, orçamentos do piloto, valor que o dono digita na confirmação |

O nome antigo `SPREAD_CARTAO` dizia "spread", mas o valor é só o IOF. Nesta missão ele virou `IOF_CARTAO`. O nome
antigo continua como sinônimo (mesmo objeto), sem efeito numérico.

## 2. Efeito de cada conversão

| Item | Em dólar | +3,5% (piloto) | +6% (economia) | Diferença |
|---|---:|---:|---:|---:|
| Depósito mínimo da conta fal | US$ 10,00 | R$ 55,89 | R$ 57,24 | R$ 1,35 |
| Piloto inteiro: esperado | US$ 1,9708 | R$ 11,02 | R$ 11,29 | R$ 0,27 |
| Piloto inteiro: teto (com folga de 25%) | US$ 4,3526 | R$ 24,33 | R$ 24,92 | R$ 0,59 |
| Orçamento Mínimo: esperado / teto | US$ 0,5148 / 0,9650 | R$ 2,88 / 5,40 | R$ 2,95 / 5,53 | até R$ 0,13 |
| Orçamento Equilibrado: esperado / teto | US$ 1,9304 / 4,1120 | R$ 10,79 / 22,99 | R$ 11,05 / 23,54 | até R$ 0,55 |
| Orçamento Ampliado: esperado / teto | US$ 3,1288 / 7,4881 | R$ 17,49 / 41,86 | R$ 17,91 / 42,87 | até R$ 1,01 |
| Teto mensal sugerido (passo 6 do `PILOTO.md`) | US$ 2,80 | R$ 15,65 | R$ 16,03 | R$ 0,38 |
| Alvo do piloto (`piloto.ALVO_USD`) | US$ 3,50 | R$ 19,57 | R$ 20,04 | R$ 0,47 |
| Etapa B (Moda, 6 estilos): teto | US$ 1,9650 | R$ 10,99 | R$ 11,25 | R$ 0,26 |
| Prévias de Lara e Léo (2 × 80 caracteres) | US$ 0,0064 | R$ 0,04 | R$ 0,04 | — |
| Essencial: custo de IA por vídeo (mistura de modos, refação 30%) | US$ 0,1500 | R$ 0,84 | R$ 0,86 | R$ 0,02 |
| Essencial: custo total por vídeo (+10% de reserva + entrega) | — | R$ 0,95 | R$ 0,97 | R$ 0,02 |
| Essencial: contribuição por cliente (100 clientes, franquia cheia) | — | R$ 21,91 | R$ 21,24 | R$ 0,67 |
| Essencial: margem de contribuição (100 clientes), uso 100% / 60% | — | 36,58% / 55,66% | 35,47% / 54,99% | ≈ 1 ponto |
| Meta de R$ 0,75 por anúncio aproveitável, em dólar | — | US$ 0,1342 | US$ 0,1310 | — |
| Custo máximo sustentável por vídeo (margem-alvo de 30%) | — | R$ 0,96 | R$ 0,96 | não depende do câmbio |

O que a tabela mostra:
- A maior diferença está no depósito: R$ 1,35. No resto do piloto, fica abaixo de R$ 1,01 mesmo no pior caso do
  Ampliado.
- **Nenhuma trava muda com o câmbio.** O teto mensal de gasto real e a reserva por pedido são contados em dólar no
  razão. A conversão só muda o valor em reais mostrado ao dono e digitado na confirmação.
- O Essencial já não cabia na meta de R$ 0,75 com 30% de refação (`docs/COMERCIAL.md`, `docs/CONTINUACAO.md`). O
  câmbio só move isso em R$ 0,02. Essa conta não muda com a conciliação; ela depende da refação real que o piloto vai
  medir.

## 3. Proposta de cálculo canônico (não aplicada)

1. **Antes do primeiro depósito**, usar uma conversão só para todo gasto em dólar no cartão: `R$ = US$ × cotação ×
   1,06`. É a hipótese conservadora: o IOF de 3,5% mais um spread de banco que ainda não foi medido. Assim o valor
   mostrado no depósito passaria a R$ 57,24, e a confirmação pediria o valor um pouco mais alto.
2. **Depois do primeiro depósito**, trocar a hipótese pelo fator medido: `fator = valor cobrado na fatura em R$ ÷
   (US$ depositados × cotação do dia)`. Esse número inclui o IOF e o spread reais do cartão usado.
3. **No código, quando o fundador aprovar:** `piloto` passa a importar a conversão de `economia` e deixa de ter
   constante própria. Hoje só a troca de nome foi feita (`IOF_CARTAO`), sem efeito em nenhum número.

**Decisão do fundador:** unificar em 6% antes do piloto (recomendado), manter as duas como estão (a diferença máxima
é R$ 1,35), ou esperar a fatura do primeiro depósito e usar o fator medido.

## 4. O teto mensal de US$ 2,80 no Equilibrado

O Equilibrado prevê:
- **gasto esperado de US$ 1,93**: cada cena com a duração nominal e metade das repetições;
- **pior caso de US$ 4,11**: cada anúncio com uma cena refeita, a repetição inteira e a folga de 25%.

O teto de US$ 2,80 fica entre os dois.

O teto é verificado **antes de cada pedido** (`financeiro.reservar_pedido`). O gasto real do mês mais as reservas
abertas mais a reserva do pedido novo precisam caber no teto; senão, o pedido é recusado sem chamar nenhum provedor.
Uma rodada POV reserva até US$ 0,64 de uma vez; as outras, até US$ 0,39. A sobra volta quando o pedido termina. Por
isso, se o pior caso acontecer, o piloto **para no meio** em vez de gastar mais. Isso é proteção, não defeito.

Gasto acumulado do Equilibrado, na ordem da sequência abaixo (recalculado com as mesmas fórmulas de
`piloto.orcamentos()`; o total confere com a tabela):

| Etapa | Anúncios ou falas | Esperado | Teto da etapa | Esperado acumulado | Teto acumulado |
|---|---:|---:|---:|---:|---:|
| Prévias das 8 vozes | 8 | US$ 0,0256 | US$ 0,0320 | US$ 0,0256 | US$ 0,0320 |
| POV Review + Cinematográfico (2 modelos; narração) | 6 | US$ 0,6694 | US$ 1,2554 | US$ 0,6950 | US$ 1,2874 |
| Demonstração + POV Unboxing (com o quadro POV) | 7 | US$ 0,6758 | US$ 1,2656 | US$ 1,3708 | US$ 2,5530 |
| Moda, 4 estilos | 4 | US$ 0,4600 | US$ 1,3100 | US$ 1,8308 | US$ 3,8630 |
| 1 anúncio repetido | 1 | US$ 0,0996 | US$ 0,2490 | US$ 1,9304 | US$ 4,1120 |

Conclusão: com o teto de US$ 2,80, **os quatro modos do núcleo cabem até no pior caso** (US$ 2,55 com a folga; cerca
de US$ 2,04 de gasto real, mais a reserva da rodada seguinte). Só a Moda e a repetição, no todo ou em parte, podem
ficar de fora se tudo der errado ao mesmo tempo: no pior caso, cabem cerca de 2 dos 4 estilos de Moda. O depósito de US$ 10 cobre o pior caso inteiro de
qualquer um dos três orçamentos.

**Opções do fundador:**

| Teto mensal | Cobre | Efeito |
|---|---|---|
| US$ 2,80 (sugerido hoje) | o núcleo inteiro, mesmo no pior caso; a Moda inteira só no caso esperado | o piloto pode parar antes da Moda; aí o fundador decide subir o teto |
| US$ 4,12 | o pior caso do Equilibrado inteiro, já com a folga | nada para no meio; gasto máximo de R$ 22,99 a R$ 23,54 |

## 5. Lara e Léo

`piloto.VOZES` tem 8 vozes (Júlia, Sara, Gui, Bruno, Rogério, Raquel, Aline, Daniel). Lara e Léo estão entre as
vozes principais do app, mas o piloto não ouve a prévia delas. Incluir as duas custa 2 × US$ 0,0032 = **US$ 0,0064**
(cerca de R$ 0,04). O valor é desprezível perto do teto. Recomendação: incluir. Isso exige mudar `piloto.VOZES`, que
é decisão do fundador e não foi feito nesta missão.

## 6. Sequência progressiva (cada etapa abre a próxima)

0. **Pré-requisito:** revogar a chave do fal que foi exposta e criar uma nova (só inferência, sem cartão salvo, sem
   recarga automática). Sem isso, nada abaixo acontece.
1. Depósito mínimo (US$ 10; R$ 55,89 a R$ 57,24). Anotar o valor da fatura para medir o fator real do câmbio
   (seção 3).
2. Prévias das 8 vozes (até US$ 0,03), ou das 10 com Lara e Léo (até US$ 0,04). **Continua se** pelo menos uma voz
   feminina e uma masculina tiverem pronúncia ≥ 4.
3. POV Review e Cinematográfico: o orçamento Mínimo amplo (até US$ 1,29 acumulado). **Continua se** algum modelo
   720p passou sem nenhum critério eliminatório.
4. Demonstração e POV Unboxing, com o quadro POV (até US$ 2,55 acumulado). **Continua se** o fundador aprovar modelo
   por modo. Se os POV só funcionarem com o quadro, rever a meta do Essencial (`PILOTO.md`, decisões).
5. Moda, 4 estilos (até US$ 3,86 acumulado; passa do teto de US$ 2,80 só no pior caso). **Só se** algum 720p foi
   aprovado.
6. Uma repetição para medir a variação entre tentativas (até US$ 4,11 acumulado).
7. Fase 2 (1080p) e os outros estilos de Moda: **só** no orçamento Ampliado, por decisão à parte.
8. Fechar: "Simular com o medido" no laboratório, `PILOTO_AUTORIZADO` vazio e teto mensal a 0.

## 7. Decisões que ficam com o fundador

1. Revogar a chave do fal exposta. Bloqueia qualquer gasto real.
2. Câmbio: unificar em 6% (recomendado), manter os dois, ou usar o fator medido na primeira fatura.
3. Teto mensal: US$ 2,80 (o piloto pode parar antes da Moda) ou US$ 4,12 (cobre o pior caso do Equilibrado).
4. Orçamento: Mínimo, Equilibrado ou Ampliado.
5. Incluir Lara e Léo nas prévias (+US$ 0,0064).
6. Meta do Essencial: R$ 0,75 por anúncio aproveitável não fecha com 30% de refação (R$ 0,84 a R$ 0,86 só de IA).
   Rever depois do piloto, com a refação medida, antes de vender.
