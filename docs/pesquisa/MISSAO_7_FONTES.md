# Missão 7 — fontes consultadas (acesso em 2026-12-15)

Tudo aqui foi lido em páginas públicas, sem login, sem chave e sem gasto. Onde a fonte é secundária (blog, agregador),
está marcado. Preços mudam: nada aqui substitui a conferência no painel de cada fornecedor antes de pagar.

## Moda: provador virtual, licenças e direito de imagem

| Assunto | O que diz | Fonte | Tipo |
|---|---|---|---|
| CatVTON (código e pesos) | CC BY-NC-SA 4.0 — **uso não comercial**; não serve ao Cenara sem licença comercial dos autores | https://huggingface.co/zhengchong/CatVTON | oficial (cartão do modelo) |
| IDM-VTON (código e pesos) | CC BY-NC-SA 4.0 — **não comercial**; pedidos de licença comercial sem resposta pública | https://github.com/yisol/IDM-VTON · https://huggingface.co/yisol/IDM-VTON/discussions/26 | oficial |
| catvton-flux (porte comunitário) | código MIT, mas os pesos seguem FLUX.1 Fill [dev] (não comercial) e VITON-HD | https://huggingface.co/spaces/xiaozaa/catvton-flux-try-on | oficial do porte |
| Provador virtual e edição no fal | FASHN v1.6 US$ 0,075/geração; Bria FIBO-Edit VTO US$ 0,04; FLUX Pro VTO US$ 0,0375 + US$ 0,005/MP; FLUX.2 Flash Edit US$ 0,005/MP; Seedream 5 Flash Edit US$ 0,027; licença "commercial" nos metadados do fal | `docs/pesquisa/moda_fal.json` (gerado por `docs/pesquisa/moda_fal.py` na API pública do fal) | oficial (API pública) |
| Rótulo de IA no TikTok | o TikTok **exige** rótulo em conteúdo gerado por IA que pareça real (imagem, áudio ou vídeo); pode rotular sozinho via C2PA | https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content | oficial |
| Rótulo de IA em anúncios (jul/2026) | blog afirma que anúncios passaram a exigir rótulo; **não confirmado** na política oficial de anúncios | https://commonthreadco.com/blogs/coachs-corner/tiktok-ai-ad-disclosure-rules-ecommerce-2026 | secundária |
| ANPD — deepfakes | gerar mídia sintética com dados pessoais está sob a LGPD, mesmo com dados públicos; conteúdo sintético derivado de biometria é dado sensível (art. 11) | https://www.gov.br/anpd/pt-br/centrais-de-conteudo/documentos-tecnicos-orientativos/rt_deepfakes_anpd.pdf/@@display-file/file · https://www.gov.br/anpd/pt-br/centrais-de-conteudo/documentos-tecnicos-orientativos/nota-tecnica-no-1-2026-fis-cgf-anpd.pdf/@@download/file | oficial |
| ANPD — biometria | tomada de subsídios encerrada em 01/08/2025; sem norma final encontrada | https://www.gov.br/participamaisbrasil/ts-dados-biometricos | oficial |

Consequência no produto: a Moda usa **pessoa fictícia** por padrão; a foto de uma pessoa real só entra com a
declaração de autorização (versão `moda-pessoa-v1`, guardada no projeto com data); nada de troca de rosto,
personagem persistente ou treino. O TikTok exige o rótulo de IA: a publicação deve marcar `is_aigc` (ver abaixo).
**Não é parecer jurídico**: o texto de autorização precisa de revisão de advogado antes de clientes reais.

## TikTok (APIs oficiais)

| Assunto | O que diz | Fonte |
|---|---|---|
| Direct Post | `POST /v2/post/publish/video/init/`, escopo `video.publish`; `privacy_level` obrigatório e vindo de `creator_info`; `brand_content_toggle` e `brand_organic_toggle` obrigatórios; `is_aigc` opcional (rótulo "Creator labeled as AI-generated"); 6 req/min por token | https://developers.tiktok.com/doc/content-posting-api-reference-direct-post |
| Cliente não auditado | tudo fica **privado** (`SELF_ONLY`); até 5 usuários em 24 h; contas precisam estar privadas; erro 403 `unaudited_client_can_only_post_to_private_accounts`; ~15 posts/dia por criador | https://developers.tiktok.com/doc/content-sharing-guidelines (atualizada em 30/11/2026) |
| Regras de tela | mostrar apelido do criador; privacidade escolhida pela pessoa **sem valor padrão**; comentário/dueto/costura desmarcados por padrão; divulgação comercial ("Your brand" → "Promotional content", "Branded content" → "Paid partnership"); conteúdo de marca não pode ser privado; prévia; sem marca d'água | mesma página |
| Rascunho | escopo `video.upload` envia como rascunho para o criador terminar no app | https://developers.tiktok.com/doc/tiktok-api-scopes |
| Perfil e métricas | `user.info.basic` (open id, avatar, nome); `user.info.profile` (bio, verificado, links); `user.info.stats` (curtidas, seguidores, seguindo, nº de vídeos); `video.list` (vídeos **públicos** do usuário, com `view_count`, `like_count`, `comment_count`, `share_count`) | https://developers.tiktok.com/doc/tiktok-api-scopes · https://developers.tiktok.com/doc/tiktok-api-v1-video-list |
| TikTok Shop — Affiliate APIs | busca de criadores e de produtos com colaboração aberta (categoria, comissão, palavra-chave) via Partner Center; **países não informados** (Brasil não confirmado) | https://developers.tiktok.com/blog/2024-tiktok-shop-affiliate-apis-launch-developer-opportunity |
| Research API | para pesquisa acadêmica/sem fins comerciais; não presumir acesso comercial | https://developers.tiktok.com/docs/en/research-api-specs-query-tiktok-shop-products |

## Radar de produtos

| Assunto | O que diz | Fonte |
|---|---|---|
| FastMoss REST API | "a partir de US$ 0,01 por chamada", sem cobrança em resultado vazio; cota = ceil(pagesize/10) | https://developers.fastmoss.com/api/overview.html · https://developers.fastmoss.com/api/pricing.html |
| FastMoss MCP/CLI | Basic US$ 16/mês (500 créditos), Pro US$ 49 (1.800), Max US$ 109 (5.000); créditos extras US$ 0,032–0,040 | https://developers.fastmoss.com/mcp/pricing.html |
| FastMoss — redistribuição | **não encontrada** nas páginas de preço/visão geral; sem termos lidos, não se pode mostrar os dados a clientes | — (pendente) |
| Raspadores (SearchAPI, Apify, Oxylabs) | existem, mas raspar o TikTok Shop fere a regra da missão (sem raspagem não autorizada) | descartados |

## Pagamentos (Asaas)

| Assunto | O que diz | Fonte |
|---|---|---|
| Pix | R$ 1,59 por cobrança recebida (R$ 0,79 nos 3 primeiros meses); só cobra se pago | https://www.asaas.com/precos-e-taxas · https://asaas.com/pix-asaas |
| Boleto | R$ 1,59 (R$ 0,79 nos 3 primeiros meses); sem custo se não pago | https://www.asaas.com/boleto-bancario |
| Cartão | "a partir de 1,99% + R$ 0,49" nos 3 primeiros meses; recebimento D+32; sem mensalidade | https://www.asaas.com/cobranca-cartao |
| Webhook | cabeçalho `asaas-access-token` (token definido por nós; nunca a chave da API); entrega **pelo menos uma vez** (mesmo `id` pode repetir); `SEQUENTIALLY` ou `NON_SEQUENTIALLY` (sem ordem garantida); fila para após 15 falhas; eventos guardados por 14 dias | https://docs.asaas.com/docs/sobre-os-webhooks · https://docs.asaas.com/docs/tipos-de-envio · https://docs.asaas.com/docs/como-implementar-idempotencia-em-webhooks |
| Eventos | `PAYMENT_CONFIRMED` (pago, saldo ainda não disponível), `PAYMENT_RECEIVED` (disponível), `PAYMENT_OVERDUE`, `PAYMENT_REFUNDED`, `PAYMENT_DELETED`, `PAYMENT_CHARGEBACK_REQUESTED`… | https://docs.asaas.com/docs/webhook-para-cobrancas |
| Sandbox | `https://api-sandbox.asaas.com/v3` (produção `https://api.asaas.com/v3`); conta separada em sandbox.asaas.com; chaves não compartilhadas | https://docs.asaas.com/docs/sandbox |

## Provedores de vídeo (comparação)

| Provedor | O que diz | Fonte | Tipo |
|---|---|---|---|
| fal (catálogo atual) | LongCat 720p US$ 0,01/s; Mischief US$ 0,01/s (clipes de 3/5 s); LTX 2.3 Fast 1080p US$ 0,06/s (mín. 6 s); LTX 2.5 Fast 720p US$ 0,09/s; Wan 2.6 720p US$ 0,10/s | `docs/pesquisa/moda_fal.json`; https://fal.ai/models/lightricks/ltx-2.5/image-to-video/fast · https://fal.ai/models/wan/v2.6/image-to-video/playground | oficial |
| Runware | cobra por segundo devolvido; exemplo da doc: Wan 3.0 US$ 0,10/s 720p, US$ 0,05/s 480p; vídeo exige compra mínima de US$ 5 (Missão 6) e não está ligado à produção | https://runware.ai/docs/models-api/pricing | oficial (exemplo) |
| WaveSpeedAI | Seedance v1 Lite I2V 720p US$ 0,16 por 5 s (≈ US$ 0,032/s); Wan 2.5 I2V 480p US$ 0,05/s; Seedance 2.5 720p US$ 1,80 por 5 s | https://wavespeed.ai/models/bytedance/seedance-v1-lite-i2v-720p · https://wavespeed.ai/models/alibaba/wan-2.5/image-to-video · https://wavespeed.ai/blog/cost-and-billing/how-much-does-seedance-25-cost/ | oficial (páginas com banners promocionais) |

Nenhum concorrente encontrado é mais barato que LongCat/Mischief a US$ 0,01/s em 720p nativo: a economia está em
**quantos segundos são cobrados** (arquitetura de cenas), não em trocar de provedor.

## Infraestrutura

| Assunto | O que diz | Fonte | Tipo |
|---|---|---|---|
| Oracle Always Free (Ampere A1) | doc oficial ainda cita 3.000 OCPU-h e 18.000 GB-h/mês (4 OCPU/24 GB); relatos de 2026 falam em corte para **2 OCPU/12 GB** (data não confirmada oficialmente); instância ociosa (p95 de CPU < 20% em 7 dias) pode ser recolhida | https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm · https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/ | oficial + secundária |

## Marketing

| Assunto | O que diz | Fonte |
|---|---|---|
| Remotion | gratuito para empresas com **até 3 pessoas**, inclusive SaaS comercial; acima disso, licença paga (Automators US$ 0,01/render, mínimo US$ 100/mês); a licença muda na versão 5.0 | https://www.remotion.dev/docs/license/faq · https://github.com/remotion-dev/remotion/blob/main/LICENSE.md |

## Concorrentes

| Ferramenta | O que diz | Fonte | Tipo |
|---|---|---|---|
| CreatOK | US$ 0 (grátis) e US$ 10/mês no básico (preço de lançamento; normal US$ 14) | https://www.aitoolsspace.com/pt/tools/creatok | secundária |
| Creatify | grátis 10 créditos; Starter US$ 39/mês (100 créditos); Pro US$ 99 (300); 5 créditos por 15 s no app | https://sovran.ai/blog/creatify-pricing | secundária |
| Arcads | sem preço público (página /pricing 404 em ago/2026); ~US$ 110 por 8.000 créditos ≈ US$ 11/vídeo | https://www.eesel.ai/en/blog/arcads-ai-pricing | secundária |
| TikTools Studio | 60 créditos por US$ 349,50 (US$ 5,83/vídeo) | https://tik.tools/pt-br/studio | oficial |
| TokStudio IA, BatchBot, Orbi, TokScale, Pippit | **nenhum preço encontrado** em busca pública | — | — |
| "60 vídeos por R$ 49,90" | **não verificado**: nenhuma página pública com essa oferta foi encontrada | — | — |
