# Produto por assinatura: área do cliente, laboratório e produção automática

Estado em 15/12/2026 (refinamento de produto). Nada aqui está à venda: os planos são hipóteses, os pagamentos são simulados e nenhum vídeo foi gerado de verdade por um modelo pago. O gasto real autorizado continua R$ 0.

## 1. O que o cliente vê (app local, `http://127.0.0.1:8765/`)

Menu com cinco itens: **Visão geral**, **Criar vídeo**, **Meus vídeos**, **Publicações** e **Configurações**; abaixo,
o painel compacto do plano ("23 de 30 vídeos") e o sino de avisos. O plano fica em Configurações (não é mais item do
menu). Com a produção simulada ligada, uma faixa neutra avisa que os vídeos são simulados.

Criar vídeo em **três etapas**, com o rascunho salvo no navegador (sobrevive a recarregar a página):

1. **Produto e modo.** Foto do produto (obrigatória; arrastar, colar ou escolher; trocar sem recorte) ou um produto já
   usado. Um dos seis modos (Automático, POV Unboxing, POV Review, UGC Review, Demonstração, Cinematográfico) —
   **nenhum vem escolhido** —, cada um com vídeo de exemplo licenciado e rotulado "Exemplo ilustrativo". Fotos extras
   opcionais (embalagem, quando o modo usa; foto de referência) e detalhes recolhidos (nome, características,
   instruções).
2. **Personalização.** Idioma do vídeo; narração ligada/desligada (desligada não chama a voz); biblioteca de vozes com
   busca, filtros, favoritas e recentes; legendas ligadas/desligadas, independentes da narração, com 15 estilos
   animados.
3. **Revisar e gerar.** Resumo, avisos do modo, recusa explicada quando o plano não comporta o pedido, e um botão.

No computador, um painel à direita mostra o exemplo do modo ou a foto enviada (rotulado) e o resumo. **Não existe
prévia de "vídeo pronto"** antes de o vídeo existir.

Depois: progresso pelas etapas reais (sem porcentagem inventada); vídeo pronto com player, baixar, texto do post,
versões, avaliação (estrelas e problemas) e publicação (simulada). Meus vídeos: grade, busca, um filtro e o menu de
três pontos (Assistir, Baixar, Tentar de novo, Duplicar, Renomear, Publicar, Excluir — só o que vale para o estado).
**Vídeo que falhou nunca toca.** Duplicar copia as escolhas para um rascunho novo, sem gerar nada.

Se algo falhar, o cliente vê uma frase simples ("Não conseguimos terminar este vídeo agora. Ele foi guardado e não foi descontado do seu plano."). O projeto fica guardado e há "Tentar de novo".

**O que saiu das páginas do cliente:** chaves, provedores, nomes e IDs de modelos, saldos e créditos de provedor, custo por segundo, gasto interno, notas técnicas de qualidade, mensagens cruas de provedor e margens. A separação está no servidor: a API do cliente (`/api/c`, `comercial.py`) só devolve campos de uma lista fechada. Os testes procuram esses termos em todas as respostas e páginas do cliente.

## 2. O laboratório (só no computador do dono, `/laboratorio`)

O servidor recusa (403) quem não está no próprio computador, pedidos com cabeçalho de proxy (`X-Forwarded-For`, `Forwarded`) e o modo site (`TSS_WEB=1`). A regra vale também para o estúdio técnico antigo (`/laboratorio/estudio`) e a API dele (`/api/v`).

| Seção | O que tem |
|---|---|
| Topo | Receita simulada, gasto simulado, gasto real, comprometido no mês, teto mensal de gasto real, pendências e saldo do fal (separados). Liga a produção simulada e as vozes de desenvolvimento; define o teto. |
| Prontidão dos provedores | fal.ai e Runware em seis estados separados (implementado, configurado, autenticado, com saldo, testado, aprovado) + a lista de todos os provedores e a prontidão detalhada do fal. Estado da chave sem mostrá-la. |
| B. Modelos | Os 11 modelos de vídeo com preço publicado, US$/s, custo de um clipe de 10 s, segundos cobrados, durações, resolução nativa (a exportação é sempre 1080×1920) e as 8 etapas. Aprovar só depois de teste real. Anúncios terminados lado a lado, com notas do dono (realismo, fidelidade, movimento, nitidez, apelo, preferência). |
| Modos criativos | Os seis modos, suas regras (primeira pessoa, sem mãos, exige narração), se entram no piloto e as avaliações dos clientes por modo e por modelo. |
| C. Vozes | As 23 vozes, prévia, estado, notas (pronúncia, naturalidade, emoção), mostrar ao cliente, aprovar, gerar prévia (Gemini só com cota gratuita; ElevenLabs só com confirmação e teto) e prévia de teste local. |
| D. Estratégias | Cada plano: modelo que a produção usaria agora (e por quê), custo previsto por modelo e edição do plano. |
| E. Simulador | Proposta dos três planos em três cenários (otimista, realista, pessimista) contra a meta de custo; premissas editáveis, custo do anúncio que deu certo, margens, preços de equilíbrio, sensibilidade e cenários de 100, 1.000 e 10.000 clientes. |
| F. Clientes | Clientes simulados, pagamento simulado, "Entrar como", pedidos e cada lançamento do razão. |
| Piloto | Estimativa, travas, sequência, escolha do modo e o botão (travado). |

## 3. Produção automática por plano

O cliente escolhe o plano; o servidor decide o resto (`comercial.montar_producao`):

- **Texto:** sempre um modelo gratuito (OpenRouter `:free` ou Gemini com cota gratuita declarada). Sem nenhum, só a produção simulada continua (com texto simulado).
- **Vídeo:** o primeiro modelo da lista do plano que está nas 8 etapas e cujo custo previsto cabe no teto por vídeo. Nunca troca para um modelo fora da lista nem mais caro. Hoje nenhum modelo passou das etapas "testado" e "aprovado", então **a produção real está indisponível** e o cliente recebe "Não conseguimos criar vídeos com a qualidade do seu plano agora. Nada foi descontado".
- **Voz:** a voz escolhida, sem troca. Produção real exige prévia real aprovada.
- **Cobertura:** depois da narração, o app escolhe o menor conjunto de cenas de IA que cobre o mínimo do plano com folga de 0,5 s (um clipe por cena). Se a narração não comporta o mínimo, para antes de gastar. No fim, confere os segundos gerados no corte final; abaixo do mínimo, o pedido falha e o vídeo volta à franquia.
- **Dinheiro:** reserva do vídeo e do orçamento numa transação; autorização antes de cada chamada; gasto registrado por chamada; pendência aberta enquanto o provedor não responde.

Planos experimentais (`planos.py`, editáveis no laboratório):

| Plano | Preço | Vídeos/mês | Duração | Resolução nativa | Modelos (ordem) | Teto por vídeo | Meta por anúncio aproveitável | Estado |
|---|---|---|---|---|---|---|---|---|
| Essencial | R$ 59,90 | 30 | 10 s | 720p | LongCat 720p, Mischief 1 720p | US$ 0,20 | R$ 0,75 | experimental |
| Pro | R$ 99,90 | 40 | 15 s | 720p | LongCat 720p, Mischief 1 720p | US$ 0,30 | R$ 1,14 | experimental |
| Premium | R$ 199,90 | 60 | 20 s | 1080p | candidatos 1080p (Pruna P-Video e Wan 2.6 Flash na Runware, LTX 2.3 Fast no fal) | US$ 0,50 | R$ 2,00 | **em validação** (não assinável) |

Todos exportam 1080×1920. No Essencial e no Pro o vídeo é gerado em 720p e ampliado na montagem: **isso não é
"1080p nativo"** e a tela não diz que é. O 480p saiu. Contas e cenários em `docs/COMERCIAL.md` e
`docs/RELATORIO_GERAL.md`.

**Produção simulada** (ligada no laboratório): o mesmo caminho, com vídeo e voz locais de `simulacao.py`. O clipe leva a faixa "SIMULAÇÃO" e a narração são bipes. No razão entra o preço de tabela do modelo que seria usado, marcado como simulado. Nunca aparece como desempenho de provedor.

## 4. Modelos e vozes (conferidos em 14/12/2026, só leitura)

> **Histórico.** As seções 4 e 5 são a pesquisa de 14/12/2026 (ainda com os planos de 480p). Os planos atuais estão
> na seção 3; os cenários de custo atualizados, em `docs/COMERCIAL.md` (seção "Planos e metas").

Fonte: página pública de cada modelo no fal (`publicEndpointBilling`) e a API pública de modelos (estado, licença, esquema), por `docs/pesquisa/precos_fal.py`. Todos os da tabela estão ativos e com licença comercial no fal. O retrato que o app usa fica em `providers/fal_verificado.json`. Preço com mais de 30 dias deixa de valer para produção (falha fechada).

| Modelo | Endpoint | Cobrança | US$/s | Durações | Nativo | Observação |
|---|---|---|---|---|---|---|
| LongCat Distilled 480p | `fal-ai/longcat-video/distilled/image-to-video/480p` | US$ 0,005/s a 15 qps | 0,005 | livre (17–961 quadros) | 480p | cobra só o que a cena usa |
| Mischief 1 480p | `tbc/mischief-1/image-to-video` | US$ 0,005/s | 0,005 | 3 ou 5 s | 480p | cena de 4 s paga 5 s |
| LongCat Distilled 720p | `.../720p` | US$ 0,01/s a 30 qps | 0,010 | livre | 720p | |
| Mischief 1 720p | `tbc/mischief-1/image-to-video` | US$ 0,01/s | 0,010 | 3 ou 5 s | 720p | modelo novo |
| Wan 2.2 A14B Turbo | `fal-ai/wan/v2.2-a14b/image-to-video/turbo` | US$ 0,10 por vídeo (720p) | 0,020 | fixa | 720p | **fora dos planos**: o esquema não expõe duração nem quadros (o app não monta o pedido); aposentadoria anunciada para 2027-01-04 |
| Hailuo 02 Fast | `fal-ai/minimax/hailuo-02-fast/image-to-video` | US$ 0,017/s (o fal diz "estimado") | 0,017 | 6 ou 10 s | 512p | |
| LTX 2.3 22B Distilled | `fal-ai/ltx-2.3-22b/distilled/image-to-video` | US$ 0,001205 por megapixel | ≈0,027 | livre | 720p | gera áudio por padrão (o app desliga) |
| Wan 2.6 Flash | `wan/v2.6/image-to-video/flash` | US$ 0,05/s | 0,05 | 5, 10, 15 s | 720p | |
| MiniMax H3 480p | `minimax/h3/image-to-video` | US$ 0,05/s | 0,05 | 5–15 s | 480p | |
| Kling 2.5 Turbo Std | `fal-ai/kling-video/v2.5-turbo/standard/image-to-video` | US$ 0,21 por 5 s + 0,042/s | 0,042 | 5 ou 10 s | 720p | |
| Kling 4.0 Flash | `kling/v4/flash/image-to-video` | US$ 0,094/s | 0,094 | 3–20 s | 720p | referência premium |

Marca d'água: o fal não anuncia em nenhum destes endpoints (conferir no piloto). Latência e qualidade com produto: **não medidas** (sem geração real). Os seis primeiros estão na faixa pedida (US$ 0,005–0,02/s); Wan 2.2 e Hailuo ficam no limite de cima.

Vozes ElevenLabs pelo fal (preço por mil caracteres): Eleven v4 Turbo 0,04 (padrão), Turbo v2.5 0,05, Eleven v4 0,08, Multilingual v2 0,10, Eleven v3 0,10. As 12 vozes da biblioteca são vozes prontas da ElevenLabs com nome amigável: Júlia (Jessica), Lara (Laura), Sara (Sarah), Mariana (Matilda), Alice (Alice), Aline (Aria), Gui (Will), Cris (Chris), Léo (Liam), Bruno (Brian), Eduardo (Eric) e Daniel (Daniel). São vozes de origem inglesa: a pronúncia em português do Brasil **não foi validada**, e nenhuma prévia real foi gerada (custaria cerca de US$ 0,003 cada). Clara e Pedro (Gemini) são vozes de desenvolvimento, só com autorização no laboratório.

## 5. Custo de um anúncio e sustentabilidade (estimativas)

Anúncio que deu certo = vídeo × (1 + 30% de refação) + voz (Eleven v4 Turbo) + texto (US$ 0,003 de folga). As cenas de IA cobrem o mínimo com um clipe por cena (na prática, quase o anúncio inteiro).

| Modelo | 10 s de IA (anúncio de 15 s) | 15 s de IA (20 s) | 20 s de IA (25 s) |
|---|---|---|---|
| Mischief 1 480p | US$ 0,112 | US$ 0,149 | US$ 0,185 |
| LongCat 480p | US$ 0,120 | US$ 0,159 | US$ 0,198 |
| Mischief 1 720p | US$ 0,210 | US$ 0,279 | US$ 0,347 |
| LongCat 720p | US$ 0,225 | US$ 0,299 | US$ 0,373 |
| Wan 2.2 Turbo | US$ 0,405 | US$ 0,539 | US$ 0,672 |
| Hailuo 02 Fast | US$ 0,413 | US$ 0,549 | US$ 0,685 |
| MiniMax H3 480p | US$ 1,185 | US$ 1,579 | US$ 1,972 |
| Kling 4.0 Flash | US$ 2,214 | US$ 2,951 | US$ 3,688 |

Simulador com as premissas padrão: uso médio de 50% da franquia, câmbio R$ 5,40 + 6%, taxa de pagamento 4,99% + R$ 0,40, impostos 6%, reserva 10%, suporte R$ 1,50 por cliente, hospedagem R$ 150/mês para 100 clientes, margem-alvo 30%.

| Plano (1º modelo) | Anúncio | Margem, uso médio | Margem, 60 vídeos | Vídeos sustentáveis* | Preço de equilíbrio com 60 vídeos |
|---|---|---|---|---|---|
| Essencial (LongCat 480p) | R$ 0,69 | R$ 26,62 | R$ 3,33 | 41 | R$ 84,71 |
| Pro (LongCat 720p) | R$ 1,71 | R$ 28,38 | −R$ 28,76 | 29 | R$ 199,42 |
| Premium (LongCat 720p) | R$ 2,25 | R$ 55,32 | −R$ 19,39 | 34 | R$ 258,96 |

\* Máximo de vídeos por mês que ainda deixa a margem-alvo de 30%.

Leitura:
- O **Essencial** fecha com uso médio e fica perto de zero se o cliente usar os 60 vídeos.
- **Pro e Premium** dão prejuízo com uso total.
- Um aumento de 25% no preço do provedor já deixa o Essencial negativo no uso máximo.
- Tudo depende de três números que só o piloto mede: a qualidade dos modelos baratos, a taxa de refação real e o uso médio.
- Depois do piloto, o simulador aceita o custo medido por tentativa (`video_medido_usd`, `voz_medida_usd`) e a refação observada. O laboratório calcula esses valores no razão real ("Simular com o medido") e o resultado diz de onde veio cada custo. Os preços dos planos não mudam com base só em estimativa.

Com qualidade insuficiente nos modelos baratos (o próximo degrau é Wan 2.2 ou Hailuo, ≈ US$ 0,41 por anúncio), nenhum plano de 60 vídeos se sustenta nesses preços. Seria preciso reduzir a franquia (por exemplo, 20–30 vídeos) ou subir o preço.

## 6. Dinheiro: como funciona a conta única no provedor

- **Uma conta fal.ai pré-paga, do serviço.** Todos os clientes usam a mesma; o cliente nunca vê nem paga o provedor.
- **Separado no razão** (`financeiro.py`, SQLite com dinheiro em inteiros):
  - receita (pagamentos, hoje só simulados);
  - franquia (períodos de 30 dias);
  - orçamento por pedido (reserva);
  - gasto (por chamada: informado pelo provedor, preço de tabela ou simulado);
  - saldo do provedor (último lido, com data);
  - pendências (pedido aceito pelo provedor sem resultado).
- **Falha fechada:**
  - teto mensal de gasto real = 0 recusa qualquer produção real;
  - saldo não lido = "desconhecido", nunca inventado;
  - preço velho, licença não comercial ou modelo não testado ficam fora da produção.
- **Duplicidade:** cada clique carrega uma chave. Repetir devolve o mesmo pedido, e há um pedido em produção por vídeo. As reservas concorrentes nunca passam da franquia (testado com 12 pedidos simultâneos).
- **Falha:** o pedido vira "falhou", o vídeo volta à franquia e o gasto real que houve continua registrado.

## 7. O que continua simulado ou sem verificação comercial

- **Simulado:**
  - clientes, login (um cookie) e pagamentos;
  - a produção do modo demonstração (vídeo e voz locais);
  - as prévias de teste (bipes).
- **Sem verificação:**
  - a qualidade dos modelos baratos com produtos (fidelidade, mãos, logotipo, movimento);
  - a pronúncia das vozes ElevenLabs em português;
  - marca d'água e latência;
  - a duração real do Wan 2.2 Turbo;
  - o mínimo de recarga da sua conta fal (o guia oficial cita US$ 1; a FAQ não cita mínimo; confirmar no painel);
  - impostos e taxas reais de um meio de pagamento brasileiro;
  - uso médio e refação.

## 8. Como verificar

```
python -m unittest discover -s tests                         # com o ffmpeg no PATH
<venv com playwright>/python tests/e2e/cliente.py <python do app> 8798   # área do cliente, 12 passos
<venv com playwright>/python tests/e2e/fluxo.py <python do app> 8799     # estúdio técnico
python docs/pesquisa/precos_fal.py                           # confere preços e licenças de novo (só leitura)
```
