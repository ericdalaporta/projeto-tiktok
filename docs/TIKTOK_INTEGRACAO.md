# Publicação no TikTok: o que existe, o que é simulação e o que falta

**Estado:** a publicação é uma **SIMULAÇÃO** completa.
- **Não existe:** nenhuma conta real conectada, nenhum OAuth do TikTok configurado, nenhum post enviado.
- **Nunca é pedido:** senha ou cookie do TikTok.
- **Nunca é usado:** automação de navegador.
- **Rótulos na tela:** "Simulado", "Conta de demonstração" e "Publicada (simulação)".
- **Código:** `publicacao.py` (fila, regras e rotas `/api/c/tiktok*` e `/api/c/publicacoes`),
  `frontend/src/components/publishing/PublishPanel.tsx` e `frontend/src/features/publishing/PublishingPage.tsx`.
- **Testes:** `tests/test_publicacao.py` e `tests/test_area_cliente.py::test_publicacoes_do_cliente_sao_simulacao_rotulada`.
  O fluxo completo está no passo 12 do teste de ponta a ponta.

## Fontes oficiais consultadas (públicas)

- Content Posting API: https://developers.tiktok.com/products/content-posting-api/
- Primeiros passos: https://developers.tiktok.com/docs/en/content-posting-api-get-started
- Direct Post: https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post
- Upload para a caixa de entrada: https://developers.tiktok.com/docs/en/content-posting-api-reference-upload-video
- Informações do criador: https://developers.tiktok.com/docs/en/content-posting-api-reference-query-creator-info
- Status do post: https://developers.tiktok.com/docs/en/content-posting-api-reference-get-video-status
- Transferência de mídia: https://developers.tiktok.com/docs/en/content-posting-api-media-transfer-guide
- Diretrizes de compartilhamento: https://developers.tiktok.com/docs/en/content-sharing-guidelines
- Tokens: https://developers.tiktok.com/doc/oauth-user-access-token-management e
  https://developers.tiktok.com/docs/en/oauth-refresh-a-user-access-token
- Organizações: https://developers.tiktok.com/doc/working-with-organizations
- TikTok Shop Partner Center: https://partner.tiktokshop.com/docv2

## Dois tipos de post (diferentes de verdade)

| | Post comum | Post com produto (âncora do TikTok Shop) |
|---|---|---|
| API | Content Posting API | TikTok Shop Partner API (afiliado/criador) |
| Endpoint | `POST /v2/post/publish/video/init/` (Direct Post, escopo `video.publish`) ou `/v2/post/publish/inbox/video/init/` (rascunho na caixa de entrada, escopo `video.upload`) | `POST /affiliate_creator/202607/videos` (escopo `creator.video.write`) |
| Autorização | app de desenvolvedor TikTok + revisão do app | outro cadastro (Partner Center), outra revisão |
| No app hoje | simulado de ponta a ponta | **bloqueado e rotulado**: "Produto vinculado — Indisponível: exige a API do TikTok Shop" |

- **Escopos no Brasil:** não está confirmado que os escopos de criador/afiliado estejam disponíveis para o Brasil.
  O TikTok Shop abriu no Brasil em 8 de maio de 2025.
- **A simulação não finge vínculo de produto:** `GET /api/c/tiktok` devolve
  `loja: {disponivel: false, simulada: true}`.

## Regras da documentação que a tela já segue

- **Nome:** apelido da conta visível antes de publicar (`creator_info`).
- **Privacidade:** **sem valor padrão**. As opções vêm de `privacy_level_options` (aqui: Todo mundo, Amigos,
  Seguidores, Só eu). Sem escolha, o botão fica desligado.
- **Interações:** comentários, dueto e costura começam **desligados**; ficam bloqueados quando a conta não permite.
- **Divulgação comercial:**
  - desligada por padrão;
  - ligada, exige "Sua marca" ou "Conteúdo de marca";
  - conteúdo de marca não pode ser "Só eu";
  - o texto da declaração muda conforme a escolha.
- **Consentimento:** caixa explícita, com a declaração de uso de músicas e o aviso "pode levar alguns minutos".
- **Rótulo de IA:** aplicado sempre e mostrado na tela. O post leva "Vídeo criado com IA."; na integração real, enviar também `is_aigc: true`, campo que a fila simulada ainda não usa.
- **Limites:**
  - app não auditado: só `SELF_ONLY` e no máximo 5 usuários por 24 h;
  - cerca de 15 posts por dia por conta;
  - `init` limitado a 6 por minuto por token;
  - título com até 2.200 unidades UTF-16.
- **Agendamento:**
  - a API **não tem parâmetro de agendamento**, então quem agenda é a nossa fila;
  - a hora é mostrada no fuso do navegador ("Horários em America/Sao_Paulo") e enviada em UTC;
  - data sem fuso é recusada;
  - o limite é de 30 dias.
- **Falhas:** novas tentativas em 1, 5 e 15 minutos; depois o post fica "Falhou".
- **"Confira no TikTok":** estado incerto, quando o envio pode ter ocorrido. Nunca há reenvio automático.

## Tokens (para quando houver OAuth real)

- **Validade:** o access token dura 2 h e o refresh token 180 dias. Um exemplo oficial contradiz isso; conferir na
  hora da implementação.
- **Onde guardar:** no servidor, nunca no navegador. O banco simulado não guarda token nenhum.

## O que falta para publicar de verdade (decisões do dono, nada autorizado)

1. Criar o app no TikTok for Developers, com a empresa como organização, e pedir os escopos `user.info.basic`,
   `video.upload` e `video.publish`.
2. Hospedar o app com HTTPS e domínio verificado; implementar a URL de retorno do OAuth.
3. Passar na auditoria do app. Antes dela, tudo sai como "Só eu".
4. Implementar o envio real com `PULL_FROM_URL` (domínio verificado) ou `FILE_UPLOAD`.
5. Para âncora de produto: cadastro no TikTok Shop Partner Center e confirmação de disponibilidade no Brasil.

Até lá, `publicacao.REAL = False`. Uma publicação "Publicada (simulação)" **nunca** é apresentada como post real.

## Missão 9: rascunho, compartilhar e o que cada provedor sabe fazer

- **Caminho que funciona hoje (sem aprovação externa):** o painel "Levar para o TikTok" do vídeo pronto:
  - "Compartilhar vídeo" (Web Share com o arquivo; sem suporte, explica e oferece baixar);
  - "Baixar vídeo" e "Copiar descrição e hashtags";
  - o passo a passo no app (adicionar o produto e ativar o rótulo de IA);
  - um aviso quando o vídeo chama para o carrinho.
- **Envio como rascunho:** `envio_tiktok.py`.
  - Usa o modo upload, escopo `video.upload`. A descrição **não** vai junto, e o cliente finaliza no app.
  - Cada provedor declara capacidades (rascunho, post direto, legenda, âncora, verificação, rede).
  - Os estados nunca chamam rascunho de "publicado".
  - O provedor real recusa tudo (`envio_tiktok.REAL = False`).
- **Pessoa real:** vídeo com foto de pessoa real (Moda com referência autorizada) não sai pela Cenara, nem como
  rascunho nem pela publicação simulada.
- **Pesquisa completa:** checklist do app, Affiliate Creator API (`creator.video.write`), CPF, política de IA,
  Upload-Post/Ayrshare/Postiz e Display API em `docs/MISSAO_9.md` §4.

## Atualização de 2026-12-15: Brasil, calendário e importação por link

### Elegibilidade no Brasil (pesquisa pública, não é parecer)

- **Vender no TikTok Shop Brasil:** o Seller Center oficial descreve o cadastro, mas o trecho público não lista os
  documentos aceitos. Guias de terceiros divergem: a maioria diz que **só CNPJ** (MEI, Empresário Individual, SLU) é
  aceito; outros dizem CPF ou CNPJ. Requisitos citados por todos: 18 anos, conta TikTok ativa, conta bancária no
  Brasil; produtos restritos passam por aprovação. **Confirmar no Seller Center** antes de prometer algo ao cliente.
  Fonte oficial: https://ads.tiktok.com/help/article/set-up-tiktok-shop-using-tiktok-seller-center?lang=pt
- **Publicar pela API (Content Posting API):** o país não aparece como restrição na documentação. A restrição é a
  auditoria: cliente **não auditado só publica em conta privada** (`SELF_ONLY`; tentativa em conta pública é barrada
  no `/publish/video/init/`) e no máximo 5 usuários por 24 h. Fontes oficiais:
  https://developers.tiktok.com/doc/content-posting-api-reference-direct-post e
  https://developers.tiktok.com/doc/content-sharing-guidelines
- **Conclusão:** a publicação real continua **desligada**. Precisa de: app no TikTok for Developers com o escopo
  `video.publish`, revisão do app, auditoria da Content Posting API, política de privacidade e termos públicos, e um
  domínio verificado. Nada disso foi pedido; nenhuma conta real foi conectada; nada foi publicado.

### Calendário de publicações

A página Publicações ganhou um calendário mensal (segunda a domingo, hoje destacado, mês anterior/seguinte) com as
publicações agendadas e publicadas **da simulação**. Ele não fala com o TikTok: mostra o que está no banco local.

### Importar o produto pelo link do TikTok Shop: não implementado (de propósito)

- Não há API pública para um terceiro ler a página de um produto de outra loja. As APIs de produto do TikTok Shop
  (Partner Center) servem para o **vendedor gerenciar os próprios produtos**, com autorização dele e app de parceiro
  aprovado. A Research API tem consulta de produtos, mas exige acesso de pesquisa acadêmica.
- Ler a página por raspagem esbarraria em login, proteção anti-robô e nos termos da plataforma — exatamente o que a
  missão proíbe contornar.
- **Por isso a tela não tem campo de link.** Nada de resultado falso ou "importação" que só copia o endereço.
  Caminho legítimo para o futuro: o vendedor conecta a própria loja (OAuth do Partner Center) e escolhe um produto
  dele; ou envia o print da página (já aceito como foto, tratado como dado não confiável).
- Referência: https://developers.tiktok.com/doc/product-management

## Missão 10: planejamento no lugar do calendário simulado, sem carrinho, importar de outras lojas

Detalhes em `docs/MISSAO_10.md`. O que muda em relação às seções acima:

- **Calendário = planos de publicação.** O calendário de Publicações mostra os **planos** do cliente
  (`planejamento.py`): vídeo, dia e hora no fuso do navegador, descrição e hashtags próprias de cada plano. Não precisa
  de conta conectada. A simulação de publicação automática (contas de demonstração) foi para uma seção recolhida,
  "Publicação automática (simulação)", separada do planejamento.
- **Chegar a hora não é publicar.** Na hora marcada o plano fica "Pronto para compartilhar"; ninguém envia nada. O
  cliente informa "Enviei ao TikTok" (aguardando finalização no app) e "Publiquei" (**informado pelo cliente**).
  "Publicado — confirmado pelo TikTok" é reservado para uma verificação real futura; nenhuma rota o grava enquanto
  `envio_tiktok.REAL = False`, e um teste garante isso.
- **Carrinho laranja fora do escopo.** O passo "adicionar o produto" saiu do passo a passo. A narração nova não
  chama para carrinho, link, bio, perfil, direct ou WhatsApp em nenhum idioma; a correção local remove a frase; a
  descrição do post e as hashtags não usam carrinho nem `#tiktokshop`. Vídeos antigos não são refeitos: o painel avisa
  quando a fala deles convida para o carrinho.
- **Rótulo de IA.** O passo a passo pede para ativar o rótulo "Conteúdo gerado por IA" do próprio TikTok e para
  conferir em qual conta o app está; a linha "Vídeo criado com IA" na descrição não substitui o rótulo.
- **Importar pelo link (Produtos em alta).** Agora existe um campo de link para a página do produto em **outras
  lojas** (lê só os metadados públicos da página, respeita o `robots.txt`, com proteção contra endereços internos; ver
  `buscador.py`). Links do TikTok e da TikTok Shop continuam **recusados com explicação**, pelo mesmo motivo da seção
  anterior: sem API pública para terceiros e sem raspagem. Avaliação das fontes de produtos em
  `docs/FONTES_PRODUTOS.md`.
