# Kit de marketing orgânico (Missão 7)

Separado do app: nada aqui entra no Docker, nas dependências do cliente ou no `requirements.txt`. Custo: R$ 0.

## O que tem

| Item | O que é | Como usar |
|---|---|---|
| `promo.py` | vídeo 9:16 (720×1280, 30 fps, ~19 s, sem áudio) feito **só com telas reais do app** e FFmpeg | `python marketing/promo.py docs/ui/capturas/missao7` → `marketing/saida/promo_app.mp4` |
| `roteiros.md` | 10 roteiros curtos para o perfil da Cenara (bastidores, tutorial, antes/depois honesto) | gravar com o celular; sem ator pago |
| este arquivo | regras de verdade, canais e calendário | — |

O vídeo de divulgação gerado nesta missão está em `marketing/saida/promo_app.mp4`. Ele mostra a interface; **não**
é um anúncio gerado pelo Cenara e não deve ser apresentado como tal.

## Ferramentas gratuitas (conferidas em 2026-12-15)

- **FFmpeg** (LGPL/GPL, já usado no projeto): cortes, texto, transições, legendas ASS. É o que `promo.py` usa.
- **Remotion**: gratuito para empresas com **até 3 pessoas**, inclusive uso comercial; acima disso exige licença paga
  (Automators: US$ 0,01 por render, mínimo US$ 100/mês). Não foi adotado: exigiria Node/React só para isso e a
  licença muda com o tamanho da empresa. Reavaliar se o time crescer ou se houver orçamento.
- **Playwright** (já usado para as capturas): gera as telas reais que alimentam o vídeo.
- Banco de mídia: só itens com licença conferida item a item (ver `docs/MIDIA_EXEMPLOS.md`). Mixkit "Restricted"
  não serve.

## Regras de verdade (não negociáveis)

1. Nada de depoimento inventado, número de clientes, vendas ou "resultados" que não existam.
2. Vídeo de terceiros (Mixkit etc.) é **ilustrativo** e rotulado; nunca "feito pelo Cenara".
3. Não prometer 1080p onde o plano entrega 720p; não chamar ampliação de nativo.
4. Não citar concorrente por nome em anúncio; comparar só com dado público e datado.
5. Vídeo com IA realista publicado no TikTok leva o rótulo de IA (regra da plataforma).
6. Enquanto o app não tiver cobrança real: falar em "lista de espera" ou "teste fechado", nunca "assine já".

## Estratégia de aquisição (primeiros 100 clientes)

1. **Perfil próprio no TikTok** com bastidores e tutoriais (roteiros em `roteiros.md`), 3–5 posts/semana.
2. **Comunidades de afiliados do TikTok Shop** (grupos de WhatsApp/Telegram/Discord): oferecer teste fechado para
   10 pessoas em troca de opinião honesta — sem pagamento por avaliação positiva.
3. **Programa de indicação** (proposta em `docs/MISSAO_7_RELATORIO.md`, seção de afiliados): comissão sobre a
   primeira mensalidade paga, só depois da confirmação do pagamento, sem pirâmide.
4. **Conteúdo de busca**: páginas curtas "como fazer vídeo de produto para TikTok Shop" com as telas reais.
5. Medir: lista de espera → teste → primeiro vídeo baixado → pagamento. Sem esses números reais, não há meta inventada.

## Calendário sugerido (4 semanas, antes do lançamento)

| Semana | Foco | Peças |
|---|---|---|
| 1 | apresentar o problema | 3 roteiros "por que vídeo de produto dá trabalho" + `promo.py` |
| 2 | mostrar o app | tutorial por modo (Moda, POV, Demonstração) com telas reais |
| 3 | teste fechado | convite para 10 afiliados; bastidores do piloto |
| 4 | aprendizado | o que os testadores acharam (com autorização, sem editar a opinião) |
