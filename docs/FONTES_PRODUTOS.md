# Fontes de dados para "Produtos em alta" (Missão 10, fase E)

Pesquisa feita em 16/12/2026, sem criar conta, sem chave e sem gasto. Nada foi ativado. O objetivo é saber de onde a
Cenara poderia tirar, com direito, uma lista de produtos com foto, nome, categoria, preço e data, para o cliente
escolher e criar um vídeo. Mostrar números de vendas, comissão ou tendência não é objetivo: sem fonte licenciada, eles
seriam inventados.

## Critérios

1. Cobertura no Brasil.
2. Direito de usar a imagem e os dados dentro do produto da Cenara, mostrando-os a clientes.
3. Autenticação: que conta ou credencial precisa.
4. CNPJ ou cadastro empresarial exigido.
5. Limites de requisição.
6. Atualização dos dados.
7. Custo.
8. Termos de uso: o que proíbem (redistribuir, guardar, usar com IA).

**Nível de prova.** "Oficial" quer dizer documentação ou página da própria plataforma. "Terceiros" quer dizer blog,
biblioteca não oficial ou intermediário: o dado precisa ser conferido no portal oficial antes de qualquer decisão.

## Comparação

| Fonte | Brasil | Imagem e dados | Autenticação | CNPJ | Limites | Custo | Termos | Prova | Veredito |
|---|---|---|---|---|---|---|---|---|---|
| **TikTok Shop Affiliate API** (Partner Center) | Matriz Brasil→Brasil citada em guia de dez/2026; outro blog diz que a integração BR ainda aguarda aprovação | Só dentro do app aprovado, para o fim declarado na revisão | App no Partner Center + OAuth de cada afiliado | Para app usado por vários afiliados: revisão do Partner Center com **CNPJ ativo há ≥ 1 ano** (terceiros) | Por app; não publicados | Sem custo de API | Revisão de app e de segurança de dados; escopos por produto | Oficial (existência e escopo: buscar produtos por categoria, comissão e palavra-chave) + terceiros (Brasil, CNPJ) | **Não ativar.** Depende de CNPJ, de aprovação e de afiliado conectado; a missão proíbe depender disso |
| **TikTok Research API** (consulta de produtos do Shop) | Variável | Só pesquisa acadêmica, sem uso comercial | Aprovação como pesquisador | — | Cota de pesquisa | Grátis | Uso não comercial | Oficial (docs da Research API) | **Não serve**: uso comercial proibido |
| **Shopee Afiliados — Open API** (GraphQL `productOfferV2`, `open-api.affiliate.shopee.com.br`) | Sim | Para divulgação como afiliado; a Shopee pode exigir remoção de conteúdo; uso de PI só o que os termos concedem (termos de SG; termos BR não localizados) | Conta de afiliado aprovada → App ID + App Secret, assinatura SHA256 | Cadastro de afiliado (CPF ou CNPJ); revisão manual de ~5–15 dias (terceiros) | Existe limite (erro 10030); números não publicados | Grátis | Conteúdo segue as regras da Shopee; links de afiliado em posts oficiais podem bloquear a conta | Terceiros (endpoint, consultas, prazo) + oficial SG (termos) | **Candidata futura**, só com conta de afiliado do fundador e leitura dos termos BR. A Cenara mostraria produto Shopee para cliente que publica no TikTok: precisa de parecer sobre uso fora da divulgação de afiliado |
| **Mercado Livre API** (`/sites/MLB/search`) | Sim | Termos da plataforma; imagens são dos vendedores | OAuth de app | Não para app simples | Relatos de **403 para apps não certificados desde 2025**, mesmo com token (terceiros) | Grátis | Uso conforme termos do desenvolvedor | Oficial (rota existe, com token) + terceiros (bloqueio) | **Não ativar.** Busca pública restrita; exigiria certificação |
| **Amazon PA-API 5 → Creators API** | Amazon.com.br existe; nada específico de BR na pesquisa | Só para divulgar como Associado, com as regras de exibição (preço com data, etc.) | Conta de Associado + Creators API (OAuth 2.0); chaves antigas não valem | Não, mas exige vendas qualificadas (ex.: 10 em 30 dias, terceiros) | Ligados às vendas | Grátis | PA-API descontinuada em 2026; regras rígidas de exibição e cache | Oficial (descontinuação) + terceiros (requisitos) | **Não ativar.** Exige histórico de vendas como afiliado |
| **Awin** (feed de produtos para publisher, JSONL) | Há anunciantes BR (≈250, terceiros) | Feed licenciado para o publisher aprovado em cada anunciante | Conta de publisher + chave do feed (diferente da chave da API) | Cadastro de publisher | Feeds por anunciante | Grátis para publisher | Só anunciantes que aprovaram o publisher | Oficial (API de feed) + terceiros (cobertura BR) | **Candidata futura** com contrato: dados com direito claro, mas só dos anunciantes que aprovarem a Cenara |
| **Lomadee** | Sim | Ofertas dos anunciantes do programa | Token de API + sourceId | Cadastro de afiliado | ~10 req/min (terceiros) | Grátis | Busca pode trazer anunciante não aprovado; sem atualização confiável por id (terceiros) | Terceiros (documentação oficial atual não localizada) | **Não ativar** sem documentação oficial |
| **FastMoss / Kalodata** | Cobrem TikTok Shop | Proibido redistribuir ou mostrar no próprio produto sem consentimento escrito; Kalodata proíbe uso com IA sem consentimento (terceiros, sobre os termos) | Assinatura paga | — | Por plano | Pago | Restritivos | Terceiros (resumo dos termos por concorrente) | **Não serve**: pago e sem direito de redistribuir |
| **Raspagem do TikTok ou de lojas** | — | Sem direito | — | — | — | — | Viola termos; a missão proíbe | — | **Proibido** |
| **Dados do próprio cliente** (link da página do produto, foto enviada) | Sim | O cliente escolhe o produto dele e responde pela foto; a Cenara busca **uma página** a pedido dele, respeita robots.txt e não guarda nada além do que ele confirma | Nenhuma | Não | Limite por cliente (`limites` "importar") | Grátis | Não usa API privada nem automação de navegador; TikTok não é buscado | — | **Ativado** (importar por link, com as defesas abaixo) |

## Conclusão

- Nenhuma fonte gratuita com direito de redistribuição pode ser ligada hoje sem conta, credencial, aprovação ou contrato.
  As candidatas reais (Shopee Afiliados e Awin) dependem de decisão e cadastro do fundador e de leitura jurídica dos
  termos brasileiros.
- **Nada foi ativado.** A tela "Produtos em alta" mostra uma **demonstração rotulada**: ilustrações desenhadas pelo
  código (direitos próprios), nome, categoria, preço marcado como exemplo, fonte "Demonstração" e "dados de exemplo"
  como atualização. As métricas inventadas (comissão, nota, vendas, tendência) saíram da API e dos cartões.
- A interface `Fonte` do `radar.py` continua pronta para uma fonte licenciada.
- O caminho que funciona agora é o do cliente: **importar por link** (uma página pedida por ele) ou enviar a foto.

## Decisões do fundador

1. Abrir conta de afiliado na Shopee (CPF ou CNPJ) e pedir acesso à Open API? Antes, ler os termos BR sobre uso da
   imagem fora da divulgação de afiliado.
2. Cadastrar a Cenara como publisher na Awin e pedir feeds de anunciantes BR?
3. TikTok Shop Affiliate API: só quando houver CNPJ com histórico e decisão de entrar no ecossistema da loja. Hoje o
   carrinho laranja está fora do escopo.

## Fontes consultadas

- TikTok for Developers — lançamento das Affiliate APIs:
  https://developers.tiktok.com/blog/2024-tiktok-shop-affiliate-apis-launch-developer-opportunity
- TikTok for Developers — diretrizes de revisão de app: https://developers.tiktok.com/docs/en/app-review-guidelines
- TikTok for Developers — Research API, consulta de produtos do Shop:
  https://developers.tiktok.com/docs/en/research-api-specs-query-tiktok-shop-products
- API de afiliados do TikTok Shop (terceiros, dez/2026): https://botdoafiliado.com/blog/api-de-afiliados-do-tiktok-shop/
- TikTok Shop precisa de CNPJ? (terceiros, nov/2026): https://brandaocontabilidade.cnt.br/2026/11/11/tiktok-shop-precisa-de-cnpj/
- Afiliado Shopee ou TikTok Shop em 2026 (terceiros): https://paineldoafiliado.com/blog/afiliado-shopee-ou-tiktok-shop-comissao-regras
- Biblioteca Shopee Affiliate (terceiros): https://github.com/gregojoao/shopee-affiliate
- Shopee Affiliate Products Finder (terceiros): https://apify.com/viralanalyzer/shopee-affiliate-products
- Shopee — programa de afiliados de vendedores (SG): https://help.shopee.sg/4/article/88952-Seller-Affiliate-Program
- Mercado Livre — Items & Searches (oficial): https://developers.mercadolivre.com.br/en_us/items-and-searches
- Cliente da API do Mercado Livre, rotas restritas (terceiros): https://github.com/Santosl2/mercado-livre-cli
- Issue de 403 na busca (repositório do Mercado Livre): https://github.com/mercadolibre/golang-restclient/issues/9
- Amazon — descontinuação da PA-API 5 (oficial): https://affiliate-program.amazon.com/creatorsapi/docs/en-us/paapiv5-deprecation
- PA-API desligada em 15/05/2026 (terceiros): https://blog.freshstore.com/amazon-creators-api-pa-api-retirement/
- Amazon Product API para afiliados (terceiros): https://affilicraft.com/guides/amazon-product-api/
- Awin — Enhanced Feed API para publisher (oficial): https://developer.awin.com/apidocs/retail-publisher-productapidocumentation-1
- Awin — anunciantes BR (terceiros): https://apify.com/viralanalyzer/awin-multi-merchant-affiliate
- Lomadee — cliente Node.js (terceiros, 2016): https://www.npmjs.com/package/lomadee
- Lomadee — módulo Content Egg (terceiros): https://ce-docs.keywordrush.com/modules/affiliate/lomadeeproducts
- Kalodata e FastMoss — termos resumidos por concorrente (terceiros): https://www.socialcrawl.dev/blog/kalodata-api-alternative
