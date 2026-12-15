# Piloto real no fal.ai (preparado, travado, não autorizado)

O piloto responde se os modelos baratos servem para anúncios de verdade. Está pronto no laboratório (seção Piloto, `piloto.py`), mas **não foi executado**: o gasto autorizado é R$ 0. Depois da limpeza do legado, este é o próximo marco: validar som e imagem de verdade, não aumentar o software.

## Perguntas que ele responde

1. Qual modelo econômico dá movimento natural?
2. Qual preserva melhor o produto (formato, rótulo, logotipo, mãos)?
3. O vídeo barato é aceitável para vender?
4. Qual voz ElevenLabs soa mais natural em português do Brasil?
5. Quanto custa de verdade um anúncio utilizável (com refação)?
6. Dá para oferecer 60 anúncios por R$ 59,90?
7. Que configuração serve aos planos maiores?

## Configuração exata

| Item | Valor |
|---|---|
| Modelos de vídeo (nesta ordem) | Mischief 1 480p (`tbc/mischief-1/image-to-video`, `resolution: 480p`, clipes de 3 ou 5 s) · LongCat Distilled 480p (`fal-ai/longcat-video/distilled/image-to-video/480p`, 15 qps) · LongCat Distilled 720p (`.../720p`, 30 qps) |
| Voz | ElevenLabs Eleven v4 Turbo (`elevenlabs/tts/eleven-v4-turbo`), `language_code: "pt"`, voz Júlia (Jessica) |
| Texto (leitura e roteiro) | só modelo gratuito (OpenRouter `:free` ou cota gratuita do Gemini); sem modelo gratuito, o piloto não roda |
| Anúncio | 15 s, 3 cenas, **pelo menos 10 s de vídeo gerado** (o pedido falha se o corte final tiver menos) |
| Exportação | 1080×1920. A resolução nativa é 480p ou 720p; a exportação é ampliada |
| Igualdade | o primeiro anúncio lê a foto, escreve o roteiro e grava a narração; os outros dois recebem **cópia exata** (mesma foto tratada, roteiro, instruções de cena e voz) e só geram as próprias cenas |
| Ordem | um anúncio por vez (contas novas do fal rodam 2 pedidos ao mesmo tempo) |
| Prévias de voz | Júlia e Sara (femininas, casual e suave), Gui e Bruno (masculinas, influenciador e grave), com a mesma frase |

Os preços foram conferidos na API pública do fal em 14/12/2026 (`docs/pesquisa/precos_fal.py`).

## Custo previsto (uma rodada, um produto)

| Item | US$ |
|---|---|
| Narração (uma vez, até 296 caracteres) | 0,0118 |
| Anúncio Mischief 1 480p: 3 cenas de 5 s + 1 cena refeita | 0,1000 |
| Anúncio LongCat 480p: 3 cenas + 1 refeita | 0,1120 |
| Anúncio LongCat 720p: 3 cenas + 1 refeita | 0,2240 |
| 4 prévias de voz (frase padrão) | 0,0128 |
| **Total** | **0,4606** |
| **Com 25% de folga** | **0,5758 ≈ R$ 3,22** (cotação 5,40 + IOF 3,5%) |

As cenas estão no pior caso: cada cena inteira em IA. Erros 5xx do fal não são cobrados, segundo a FAQ oficial.

**O menor piloto útil:** uma rodada (cerca de US$ 0,58). Com saldo, faça uma segunda rodada com outro tipo de produto (embalagem com texto ou peça com conectores). Ela custa cerca de US$ 0,56, porque as prévias não se repetem. **As duas rodadas somam cerca de US$ 1,14 (≈ R$ 6,35)**, dentro dos ~US$ 2.

## Depósito

- O guia oficial do fal ("How to generate AI videos with an API", atualizado em 18/10/2026) diz: *"the minimum top-up is $1"*.
- A FAQ de cobrança do fal não cita mínimo. Isso é documentação geral, não a regra da sua conta: confirme o valor no painel de cobrança antes de pagar.
- **Depósito sugerido: US$ 2 (≈ R$ 11,18).** Cobre as duas rodadas e uma falha cobrada. O que sobrar fica na conta: créditos comprados valem 365 dias.
- Se o saldo cair abaixo do limite de bloqueio, o fal recusa os pedidos (não fica negativo).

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

1. Criar a conta no fal.ai e uma chave com permissão de inferência. Sem cartão salvo e **sem recarga automática**.
2. Depositar US$ 2 (ou o mínimo que o painel pedir, se for maior) e pôr `FAL_KEY` no `.env`.
3. Opcional: `MAX_CENAS_SIMULTANEAS=2` no `.env`, para respeitar o limite de 2 pedidos simultâneos de contas novas.
4. No laboratório: ler o saldo e rodar `docs/pesquisa/precos_fal.py` de novo.
5. Escolher uma foto real e comercialmente utilizável (por exemplo, o módulo de memória do anúncio aprovado).
6. Teto mensal = US$ 1,20 e `PILOTO_AUTORIZADO=1`.
7. Gerar as 4 prévias de voz, ouvir e aprovar as que soarem naturais. A voz do anúncio precisa estar aprovada e visível.
8. Executar o piloto (a confirmação pede o valor exato em reais).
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
- Se nenhum modelo de 480p passar: o Essencial não pode ser vendido como está. Teste o LongCat 720p no lugar e refaça a conta no simulador.
- Se só passar com refação frequente: use "Simular com o medido". Se a margem ficar negativa, o preço ou a franquia mudam antes de qualquer cliente.
- Voz: aprovar só as vozes com pronúncia ≥ 4. Os números são ditos por extenso pelo app (`fala.py`), mas a pronúncia real só se confirma ouvindo.
- Registre também a **duração final** de cada anúncio. A montagem aceita até duração + 2,5 s antes de acelerar a voz; um anúncio "de 15 s" pode sair com ~17 s.

## Mudanças da auditoria pré-piloto que afetam o piloto

- **Reserva por pedido.**
  - Cada pedido reserva o pior caso das cenas e da voz **mais uma cena refeita**, até o teto do plano de teste (US$ 0,40).
  - Uma cena preta, parada, sem imagem, incompleta ou ilegível é refeita uma vez. Se continuar, o pedido falha sem entregar.
  - A estimativa acima já contava uma cena refeita por anúncio.
  - Os três pedidos reservados somam ≈US$ 0,47, abaixo do teto mensal sugerido de US$ 1,20.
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
