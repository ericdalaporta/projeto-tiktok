# Missão 9: refinamento final, auditoria do pipeline e prontidão de integração

Gasto desta missão: **R$ 0,00**. Nenhuma inferência paga, nenhuma prévia de voz paga, nenhuma assinatura, nenhuma
conta real conectada, nada publicado. A chave do fal exposta antes **continua precisando ser revogada** antes de
qualquer uso real.

Pesquisa pública feita em 2026-12-15. Não é parecer jurídico. Onde a fonte oficial não carregou (portais do TikTok
Shop que só abrem com JavaScript ou com login), está escrito "não confirmado".

## 1. O que mudou no produto (resumo)

| Item | Onde | Teste |
|---|---|---|
| Moda: "quem veste" obrigatório (mulher/homem fictícios ou foto autorizada), na tela e na API | `comercial.opcoes_do_pedido`, `FashionOptions.tsx`, `draft.ts` | `test_moda`, `create.test.tsx`, `unit.test.ts` |
| Arquivo final conferido antes de "pronto" (1080×1920, H.264 yuv420p, 30 fps, AAC, duração) | `criador.problemas_do_final` | `test_missao9.ArquivoFinal` |
| "O que criar agora" só com produtos | `Discover.tsx` | `discover.test.tsx` |
| Biblioteca de vozes pelo contêiner, 10 principais + "Todas as vozes" | `VoiceLibrary.tsx`, `vozes.PRINCIPAIS` | `voices.test.tsx`, `test_vozes` |
| Legendas compactas (6 + "Ver todos os estilos") | `CaptionGallery.tsx` | `create.test.tsx`, `unit.test.ts` |
| Fotos adicionais: um campo = largura toda | `CreatePage.tsx` | `create.test.tsx` |
| Descrição e hashtags do post | `comercial._legenda_do_post` | `test_missao9.TextoDoPost`, `test_area_cliente`, `test_moda` |
| "Levar para o TikTok": compartilhar, baixar, copiar, passo a passo | `SharePanel.tsx` | `share.test.tsx` |
| Envio como rascunho (arquitetura; real desligado) | `envio_tiktok.py` | `test_missao9.EnvioDeRascunho` |
| Pessoa real bloqueada na publicação pela Cenara | `publicacao.publicar`, `envio_tiktok` | `test_moda` |
| Espelho incremental da mídia | `operacao.backup_midia` | `test_operacao` |

## 2. Auditoria do pipeline de IA (sem chamar nada pago)

| Achado | Gravidade | Situação |
|---|---|---|
| O MP4 final nunca era conferido antes de ficar "pronto": um arquivo sem áudio, com outra resolução ou truncado seria entregue | **Alta** | **Corrigido.** `_montar` sonda o arquivo e recusa com erro claro. O cliente pode montar de novo; a montagem é local e não cobra. |
| A duração esperada vem dos limites reais da narração (`limites()`), não do nominal de 10 s. Um anúncio "de 15 s" que sai com ~17 s continua aceito | — | Conferido. A folga é max(1 s, 15%) sobre o fim da última cena. |
| Moda aceitava pedido sem "quem veste" e usava "mulher" em silêncio | Alta (produto) | **Corrigido.** A API recusa antes de reservar. O padrão antigo só vale para projetos antigos e para o laboratório. |
| O campo `voice` do Eleven v4 Turbo no fal é texto livre (não é lista), então a trava de lista em `ias.pedido_voz` não atua nele | Baixa | Sem risco no fluxo do cliente: só vozes do catálogo passam. Registrado. |
| `language_code` envia "pt"/"en"/"es" (ISO 639-1, como o esquema pede) | — | Conferido. |
| Troca silenciosa de voz ou de provedor | — | Não existe no fluxo comercial (conferido por leitura). |
| A narração termina com "Confira no carrinho deste vídeo." e a Cenara não prende produto nenhum ao vídeo | Média (verdade) | A descrição do post não promete mais carrinho/link. A tela de revisão avisa para adicionar o produto no TikTok. Mudar a fala exige decisão do fundador, porque mexe no roteiro pago. |

A arquitetura de IA não foi alterada: mesmo roteiro, mesmas cenas e o mesmo quadro de referência + vídeo contínuo da
Moda.

## 3. Vozes: curadoria e rubrica (não executada)

- **Principais** (`vozes.PRINCIPAIS`):
  - femininas: Júlia/Jessica, Sara/Sarah, Lara/Laura, Aline/Aria, Raquel/Rachel;
  - masculinas: Gui/Will, Bruno/Brian, Rogério/Roger, Léo/Liam, Daniel/Daniel.
- **Critério:** curadoria **editorial**, feita pela descrição pública de cada voz. **Não é ranking de qualidade.**
  Nenhuma voz foi ouvida em português. As vozes no provedor são as que o catálogo já usava; nenhum id foi inventado.
- **"Todas as vozes":** as outras 11 ficam numa seção secundária, recolhida. A voz escolhida nunca some.
- **Prévias de teste:** aparecem com o selo "Prévia de teste" e com a frase "amostra de demonstração, não é a voz
  final do vídeo".

**Rubrica para a avaliação paga futura.** Notas de 0 a 5, dadas no laboratório ao ouvir a prévia **real**, antes de
aprovar a voz (`vozes.RUBRICA`):

| Chave | O que ouvir |
|---|---|
| `pronuncia` | pronúncia em pt-BR |
| `naturalidade` | soa como gente, sem cadência robótica |
| `emocao` | a emoção combina com um anúncio curto |
| `persuasao` | convence sem soar a propaganda forçada |
| `precos_e_nomes` | "R$ 49,90", unidades e nomes de produto |
| `inteligibilidade` | entende-se no celular, com música baixa |
| `cabe_em_10s` | o roteiro típico cabe em 10 s sem pressa |

**Custo de ouvir as prévias.** Gerar as 10 prévias principais custaria ≈ US$ 0,031: 77 caracteres × US$ 0,04 por mil
caracteres × 10. **Não executado.** O piloto (`piloto.VOZES`) ouve 8 delas; Lara e Léo ficaram de fora. Incluí-las
custa ≈ US$ 0,006 a mais e é **decisão do fundador**.

## 4. TikTok: o que dá para fazer, com que autorização

### 4.1 Content Posting API (fontes oficiais lidas)

**Rascunho na caixa de entrada** (`POST /v2/post/publish/inbox/video/init/`, escopo `video.upload`):
- **Corpo:** só `source_info` (`FILE_UPLOAD` ou `PULL_FROM_URL`, este com domínio verificado). **Não há título nem
  descrição**: o cliente cola o texto no app. Por isso existe o botão "Copiar descrição e hashtags".
- **Depois:** o TikTok manda uma notificação e "the user finishes and posts the video in TikTok's editing flow".
- **Limites:**
  - 6 pedidos por minuto por token;
  - no máximo **5 rascunhos não publicados em 24 h** (`spam_risk_too_many_pending_share`). O código já traduz esse
    erro.

**Status** (`POST /v2/post/publish/status/fetch/`), mapeado em `envio_tiktok.estado_do_status`:

| Status do TikTok | Estado na Cenara |
|---|---|
| `PROCESSING_UPLOAD` / `PROCESSING_DOWNLOAD` | Envio iniciado |
| `SEND_TO_USER_INBOX` | Aguardando você finalizar no TikTok |
| `PUBLISH_COMPLETE` **com** `publicaly_available_post_id` | Publicado (confirmado pelo TikTok) |
| `PUBLISH_COMPLETE` sem id | Situação desconhecida. O id só vem depois da moderação e se o post for público. |
| `FAILED` | Falhou |
| qualquer outro | Situação desconhecida |

**Post direto** (`/v2/post/publish/video/init/`, escopo `video.publish`):
- **`post_info`:** `privacy_level` (obrigatório, das opções do creator_info), `title` (até 2.200 UTF-16), os três
  `disable_*`, `video_cover_timestamp_ms`, `brand_content_toggle` e `brand_organic_toggle` (obrigatórios) e **`is_aigc`**
  (rótulo de IA).
- **App não auditado:** `unaudited_client_can_only_post_to_private_accounts`.

Fontes:
- https://developers.tiktok.com/doc/content-posting-api-reference-upload-video
- https://developers.tiktok.com/doc/content-posting-api-reference-get-video-status
- https://developers.tiktok.com/doc/content-posting-api-reference-direct-post

### 4.2 Checklist do app de desenvolvedor (nada foi pedido)

1. [ ] Conta de desenvolvedor da empresa (organização) no TikTok for Developers. Exige **empresa real**: nada de
       empresa fictícia ou dado falso.
2. [ ] Site público com política de privacidade e termos; domínio verificado (para `PULL_FROM_URL`).
3. [ ] **Login Kit** (OAuth web) com URL de retorno HTTPS exata.
4. [ ] Escopos mínimos:
   - `user.info.basic`;
   - `video.upload` (rascunho, o caminho recomendado);
   - `video.publish` só se o post direto for mesmo desejado;
   - Display API: `user.info.stats` e `video.list`.
5. [ ] Revisão do app, depois auditoria da Content Posting API. Antes da auditoria, o post direto só vai para conta
       privada.
6. [ ] Tokens no servidor, cifrados (ver §6). Revogar ao desconectar.
7. [ ] Só então: `envio_tiktok.REAL = True` com a implementação real de `RascunhoReal` (hoje recusa tudo).

### 4.3 Produto no vídeo (âncora do TikTok Shop)

- **Partner API:** existe a Affiliate Creator API do TikTok Shop Partner Center, com `POST
  /affiliate_creator/202607/videos` e escopo `creator.video.write`. O fluxo é: enviar o arquivo, escolher o produto da
  vitrine, pré-checagem, postar e consultar o status. Ela exige:
  - app de **parceiro** aprovado (outro cadastro, outra revisão);
  - token de usuário do tipo criador;
  - criador com vitrine ("Showcase") que autorize o parceiro.

  Fonte, resumo de busca (os portais só abrem com JavaScript, então os textos completos **não foram lidos**):
  https://partner.tiktokshop.com/docv2/page/post-shoppable-video-202607 e
  https://partner.tiktokshop.com/docv2/page/affiliate-creator-api-overview
- **Disponibilidade no Brasil:** **não confirmada.**
- **"Mais de 30 s":** a recomendação de vídeo com mais de 30 s **não foi encontrada** em fonte oficial legível. Não dá
  para dizer se ela é exigida ou só recomendada. O Essencial (10 s) **não deve** ser vendido como "vídeo para vitrine"
  até isso ser confirmado no Partner Center.
- **Vincular produto depois de publicado:** **não confirmado** em fonte oficial legível. A tela da Cenara orienta
  adicionar o produto **ao publicar**.
- **Na Cenara:** a âncora continua simulada e rotulada ("Indisponível: exige a API do TikTok Shop"). Nenhum
  provedor declara `ancora_produto = True`.

### 4.4 CPF primeiro (Brasil)

- **Afiliado (criador):** segundo **blogs de terceiros** que citam uma política de 01/07/2026, o afiliado entra como
  **pessoa física, com CPF**, 18 anos ou mais e cerca de 1.000 seguidores. Há relatos de um período de teste para
  contas pequenas. Fontes antigas falam em 10.000. **Não confirmado oficialmente.** Conferir no app (TikTok Studio →
  TikTok Shop para criadores).
  - https://www.ihubcreators.com.br/tiktok-shop/requisitos-tiktok-shop
  - https://ligadoscreators.com.br/blog/tiktok-shop-afiliado
- **Vendedor (loja):** a maioria das fontes diz CNPJ (inclusive MEI). Vale o que já está no `TIKTOK_INTEGRACAO.md`.
- **Para a Cenara:** o cliente-alvo com CPF é **afiliado**. O fluxo que funciona sem nenhuma aprovação externa é:
  1. a Cenara gera o vídeo;
  2. o cliente baixa ou compartilha;
  3. o cliente publica no app e adiciona o produto da vitrine dele.

  É exatamente o fluxo do painel "Levar para o TikTok".

### 4.5 Política de conteúdo de IA (TikTok)

- **Diretrizes da Comunidade (Integrity and Authenticity), vigentes desde 24/09/2026:** o TikTok exige rotular
  conteúdo de IA com cenas ou pessoas realistas. Conteúdo sem rótulo pode ser removido, restrito ou rotulado pela
  plataforma.
  https://www.tiktok.com/community-guidelines/en/integrity-authenticity
- **Página de transparência de IA:**
  - proíbe a semelhança de menores;
  - proíbe a de **adultos privados sem permissão**;
  - proíbe endosso falso por figuras públicas.

  https://www.tiktok.com/safety/en/policies-and-engagement/supporting-responsible-transparent-ai-generated-content
- **Política de Conteúdo de Marca, vigente desde 30/10/2026:**
  - comissão de afiliado conta como conteúdo de marca, e a divulgação comercial é obrigatória;
  - nada de alegação falsa sobre o produto;
  - o produto precisa ficar claro sem o espectador abrir links;
  - a tabela do Brasil proíbe, entre outros, remédios de receita, suplementos vitamínicos, preservativos e
    lubrificantes.

  https://www.tiktok.com/legal/page/global/bc-policy/en
- **Regra própria do TikTok Shop Brasil para vídeo de IA ou humano virtual:** **não encontrada** nas páginas legíveis.
- **Consequências na Cenara:**
  - rótulo de IA sempre: linha no post, passo a passo e `is_aigc` documentado para a integração real;
  - a foto de pessoa real só entra com autorização registrada e **não sai pela Cenara** (§1);
  - nenhuma alegação inventada (regra do roteiro);
  - a pessoa fictícia da Moda é adulta (`moda.PESSOAS`).

### 4.6 Ferramentas de terceiros (comparação, nada assinado)

| | Upload-Post | Ayrshare | Postiz |
|---|---|---|---|
| Como posta no TikTok | conta conectada pelo painel deles; a documentação aponta para a Content Posting API | conta conectada pelo painel deles (reautorizar todo ano) | Content Posting API com **app próprio** (Login Kit) e OAuth do usuário |
| Rascunho | sim: `post_mode=MEDIA_UPLOAD`. **Cuidado:** o post direto cai no rascunho sozinho quando o TikTok bate o limite (`fallback_to_inbox`) | sim: `draft: true` | sim: `UPLOAD`. **Cuidado:** relata "publicado" para rascunho |
| Âncora do TikTok Shop | não consta | não consta | não consta |
| Rótulo de IA | `is_aigc` | `isAIGenerated` | `video_made_with_ai` |
| Plano mais barato com TikTok | US$ 24/mês (US$ 16 no anual) | US$ 149/mês | US$ 29/mês, ou auto-hospedado AGPL-3.0 |

- **Recomendação:** **não contratar nenhuma agora.** Nenhuma resolve a âncora, que é o que importa para afiliado.
  Todas guardariam o token do cliente num terceiro. A Cenara já tem a mesma arquitetura (`envio_tiktok`) esperando só
  o app aprovado. O Postiz serve de **referência de código aberto** para o fluxo OAuth; usá-lo como dependência não se
  justifica.
- **Fontes:**
  - https://docs.upload-post.com/api/upload-video
  - https://www.ayrshare.com/docs/apis/post/social-networks/tiktok
  - https://www.ayrshare.com/pricing
  - https://docs.postiz.com/public-api/providers/tiktok
  - https://postiz.com/pricing
  - https://github.com/gitroomhq/postiz-app

### 4.7 Display API: inteligência de perfil

- **Usuário** (`/v2/user/info/`, escopo `user.info.stats`): `follower_count`, `following_count`, `likes_count`,
  `video_count`. São **totais acumulados**.
- **Vídeos** (`/v2/video/list/`, escopo `video.list`):
  - devolve só vídeos públicos, até 20 por página, do mais novo para o mais antigo;
  - campos: `view_count`, `like_count`, `comment_count`, `share_count`, `create_time`, `duration` e `is_aigc`;
  - também são **totais acumulados do vídeo**. **Não existe métrica por período.**
- **Consequência para a Cenara:** "views nos últimos 30 dias" só existe como **diferença entre duas leituras
  guardadas**:
  - **sincronização:** uma vez por dia por conta, guardando a foto (snapshot) de cada vídeo com a data;
  - **cache:** a tela lê a última foto e nunca chama a API ao abrir a página;
  - **período:** a variação sai da diferença entre fotos; antes de existir histórico, mostrar "sem histórico" e nunca
    estimar;
  - **capa:** o `cover_image_url` vence em 6 h, então não pode ser guardado como permanente.

  O `perfil.py` atual (simulado) já trata os números como correlação e não promete causa.
- **Fontes:**
  - https://developers.tiktok.com/doc/tiktok-api-v2-get-user-info
  - https://developers.tiktok.com/doc/tiktok-api-v2-video-list
  - https://developers.tiktok.com/doc/tiktok-api-v2-video-object

## 5. Estados de publicação

| Estado | Significa | Pode dizer "publicado"? |
|---|---|---|
| Rascunho preparado na Cenara | registro criado, nada saiu | não |
| Envio iniciado | o arquivo está indo para o TikTok | não |
| Enviado ao TikTok | o TikTok recebeu | não |
| Aguardando você finalizar no TikTok | está na caixa de entrada do cliente | **não** |
| Publicado (confirmado pelo TikTok) | `PUBLISH_COMPLETE` + id público do post | sim |
| Falhou | motivo traduzido | não |
| Situação desconhecida | sem confirmação; nunca reenvia sozinho | não |

- **Transições:** só as válidas (`envio_tiktok.TRANSICOES`). Estado final não volta.
- **Limites de envio:** um rascunho ativo por vídeo e por conta, e a mesma chave de clique devolve o mesmo envio.
- **A simulação** nunca chega a "Publicado": ela não tem como saber se o cliente postou.

## 6. Dependências e segurança do OAuth

| Candidata | Precisa agora? | Quando passa a precisar |
|---|---|---|
| `cryptography` (Fernet/AES-GCM) | não: nenhum token real é guardado | **no dia do OAuth real**, para cifrar access e refresh token em repouso, com chave fora do banco |
| Authlib | não | provavelmente nunca: o fluxo de código do TikTok cabe no `httpx` que já existe, com `state` e verificação manual |
| Armazenamento de objetos (S3 e afins) | não | quando a mídia passar do disco do servidor, ou houver mais de um servidor |
| Postgres | não | mais de um processo escrevendo ao mesmo tempo; o SQLite WAL atende o piloto |
| Redis | não | limite de requisições entre vários processos (`limites.py` hoje é em memória, um processo) |

**OAuth: o que a implementação real precisa cumprir.** Hoje não existe OAuth: as contas são simuladas e o banco
guarda só datas de validade, sem token.
- `state` aleatório por tentativa, ligado ao cookie do cliente e de uso único (CSRF).
- URL de retorno **exata**, só HTTPS.
- Escopos mínimos (§4.2).
- Tokens só no servidor, cifrados. Nunca no navegador nem nos registros. O filtro de `operacao.py` já apaga
  `Bearer …` e `access_token`.
- Renovar com o refresh token. Se o refresh vencer: estado "reconectar", sem tentar sem parar (já é assim na
  simulação).
- Ao desconectar: chamar a revogação do TikTok e apagar os tokens.
- Nada de senha, cookie ou sessão do navegador do cliente. Nada de endpoint privado ou automação.

## 7. Cópia da mídia

`python operacao.py midia [pasta]` faz um espelho **incremental** de `data/files`: fotos enviadas, quadros e vídeos
prontos.
- Copia só o que é novo ou mudou.
- **Nunca apaga** do espelho.
- Grava o sha256 de cada arquivo (`midia.json`) e confere na hora.
- Arquivo `.part` (envio em andamento) fica fora.
- Guardar o espelho **fora do servidor**. Detalhes em `docs/OPERACAO.md`.

## 8. Custos do piloto: conciliação

Todos os valores foram recalculados pelo código (`piloto.orcamentos()`, `planos`, `registro`).

| Fonte | Valor | Situação |
|---|---|---|
| Tabela de orçamentos do `PILOTO.md` | Mínimo R$ 2,88 / R$ 5,40; Equilibrado R$ 10,79 / R$ 22,99; Ampliado R$ 17,49 / R$ 41,86; depósito R$ 55,89 | **bate** com o código |
| Moda por anúncio | até US$ 0,262 | bate (`piloto.custo_moda`) |
| Reserva por rodada | US$ 0,64 (POV, 3 anúncios) e US$ 0,39 (os outros, 2) | — |
| Teto mensal do passo 6 | US$ 2,80 | cobre o **esperado** do Equilibrado (US$ 1,93), **não** o pior caso (US$ 4,11). No pior caso, o teto para o piloto antes do fim: é proteção, não erro. Subir exige decisão do fundador |
| `piloto.ALVO_USD` | US$ 3,50 | o pior caso do Equilibrado passa do alvo (`cabe_no_alvo = false`); o esperado cabe |
| "teto mensal sugerido de US$ 1,20" | — | número da auditoria pré-piloto (3 pedidos). **Superado** pelo passo 6 |
| Essencial (`planos`) × plano de teste do piloto | US$ 0,20 × US$ 0,40 por vídeo | diferença proposital: o teste reserva uma cena refeita e folga |
| Câmbio | `economia`: +6% (IOF + spread, hipótese); `piloto`: +3,5% (só IOF) | **divergem**. O piloto usa a hipótese mais otimista para o depósito; a diferença em US$ 10 é ≈ R$ 1,35. Unificar é decisão do fundador |

## 9. Recomendação: inferência paga

**Ainda NÃO (no-go) para hoje.** Vira **sim** quando estas quatro condições forem cumpridas, todas do fundador e nenhuma
executada nesta missão:
1. revogar a chave exposta e criar outra **sem recarga automática**;
2. depositar a recarga mínima;
3. pôr `PILOTO_AUTORIZADO=1` e teto mensal de US$ 2,80;
4. rodar **só o orçamento Equilibrado**, etapa por etapa.

O código está pronto para isso:
- reserva antes de cada chamada;
- teto mensal;
- arquivo final conferido;
- "quem veste" obrigatório;
- nada de troca silenciosa de provedor.

Nenhuma geração simulada prova qualidade real. Só o piloto prova.
