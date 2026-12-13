# Mapa de navegação: antes e depois

Resumo: toda função que existia continua acessível. O que mudou é **por onde se chega**. A navegação passa a ser um
cabeçalho único, igual em todas as telas, organizado por tarefa (Início, Imagem, Vídeo, Editar, Áudio, Ferramentas), com
“Minhas criações” separado à direita. Os menus que só abriam ao passar o mouse, o painel “Studios” e o menu escondido no avatar
deram lugar a itens visíveis com texto.

A tabela linha a linha (213 capturas do PDF → destino novo → teste → evidência) está em [`mapa.csv`](mapa.csv).

## 1. Antes (código recebido, commit `56b2abc`)

```
Trilho lateral (#sb)          ícone sem texto → /studio  ·  “Assets” → /studio/assets
Barra superior (.topbar)      Open Higgsfield → /studio
                              Image ▾  (menu ao passar o mouse: Create Image, AI Influencer, Face Swap, 4K Upscale Image)
                              Video ▾  (Create Video, Edit Video, Motion Control, Remix, Extend Video, Upscale Video,
                                        Lip Sync, Face Swap)
                              Audio ▾  (Text to Speech, Voice Change, Translate)
                              AI Agent → /studio/agent
                              Studios ▾ (painel: Ads, Marketing, Shorts, Faceless, Workflows, AI Clipping, Vibe Motion,
                                         AI Influencer, Explore Apps, CLI & MCP, Create Image)
                              CLI & MCP → /studio/mcp-cli · Docs (site externo) · GitHub (site externo)
Menu do avatar (#ohMenu)      Toggle theme · Settings · idioma
/studio                       abria direto o compositor de VÍDEO, com um modelo pago escolhido
```

Problemas que o PDF mostra e que este mapa resolve:

* A primeira tela era um formulário técnico (“minimax/h3 · Pago”), não uma escolha de tarefa (p. 5).
* Imagem, Vídeo e Áudio só mostravam as ferramentas ao **passar o mouse**. Em tela de toque e no teclado elas não apareciam (p. 8–10).
* “Studios” misturava estúdios, fluxos, integração e até “Create Image” num único painel sem grupos (p. 11).
* Tema, idioma e Configurações ficavam escondidos no menu do avatar (p. 6).
* A biblioteca se chamava “Assets” e ficava num ícone do trilho (p. 87).
* Rotas `/studio/tools/*` sem nenhuma indicação de onde a pessoa estava.

## 2. Depois (ramo `redesign`)

```
Cabeçalho (todas as telas, novas e antigas)
  Open Higgsfield → Início
  Início        /studio                 “O que você quer criar?” + 4 tarefas + últimas criações + situação do PC
  Imagem        /studio/create/image    tela simples: exemplo, formato, onde/custo, Criar imagem
                                        (Mais opções › “modo completo” → /studio?kind=image, o compositor antigo)
  Vídeo         /studio?kind=video      compositor antigo de vídeo, com linha Onde/Custo e confirmação de custo
  Editar        /studio/tools#editar    grupo “Editar fotos e vídeos” em Ferramentas
  Áudio         /studio?kind=audio      estúdio de voz (Texto para fala, Trocar voz, Traduzir [em breve], Música)
  Ferramentas   /studio/tools           51 entradas em 7 grupos por objetivo, com busca por palavras do dia a dia
  ─────────
  Minhas criações  /studio/library      Criações · Arquivos enviados · Vozes   (sempre visível, fora da faixa que rola)
  Tema claro/escuro (botão com texto) · Configurações · Idioma (PT · Português)
```

Grupos de **Ferramentas** (`web/ui/catalog.js`):

| Grupo | Entradas |
|---|---|
| Criar imagens | Criar uma imagem (tela simples) · Imagem — modo completo · Criar um personagem |
| Fazer vídeos | Vídeo a partir de uma descrição · Dar movimento a uma foto · Vídeo com fotos de referência · Vídeo com avatar falando · Animar um personagem · Animação de textos e gráficos |
| Editar fotos e vídeos | Mudar uma foto com uma descrição · Melhorar a nitidez de uma foto · Retocar uma foto · Trocar o rosto em uma foto · Mudar algo em um vídeo · Continuar um vídeo · Melhorar a nitidez de um vídeo · Retocar um vídeo · Trocar pessoa ou objeto no vídeo · Copiar um movimento · Trocar o rosto em um vídeo · Fazer a boca acompanhar a fala · Animal falando ou cantando · Cortes curtos de um vídeo longo |
| Áudio e voz | Transformar texto em fala · Trocar a voz de uma gravação · Criar uma música · Estúdio de voz (todas as abas) · Traduzir a fala de um vídeo (indisponível) · Minhas vozes |
| Marketing e redes sociais | Anúncios de produto · Conteúdo para vender um produto · Vídeos curtos guiados · Canal sem aparecer |
| Fluxos prontos e automação | Criar ou editar um fluxo · Galeria de fluxos prontos · os 10 fluxos, cada um com link direto |
| Assistente, integrações e ajustes | Pedir ao assistente · Conectar outros programas (CLI e MCP) · Configurações e conta na nuvem · Biblioteca completa (pastas) · Documentação (site) · Código-fonte (GitHub) |

## 3. Para onde foi cada entrada antiga

| Entrada antiga | Onde está agora | Caminho mais curto |
|---|---|---|
| Ícone do trilho → /studio | Início | Cabeçalho › Início (ou o logotipo) |
| Assets (trilho) | Minhas criações; a visão com pastas continua | Cabeçalho › Minhas criações · Ferramentas › Biblioteca completa (`/studio/assets`) |
| Image › Create Image | Criar uma imagem (tela simples) e o modo completo | Cabeçalho › Imagem |
| Image › AI Influencer | Criar um personagem | Início › Criar uma imagem › “Criar um personagem” · Ferramentas › Criar imagens |
| Image › Face Swap | Trocar o rosto em uma foto | Cabeçalho › Editar |
| Image › 4K Upscale Image | Melhorar a nitidez de uma foto | Início › Editar um arquivo · Cabeçalho › Editar |
| Video › Create Video | Vídeo a partir de uma descrição | Cabeçalho › Vídeo · Início › Fazer um vídeo |
| Video › Edit Video, Remix, Extend, Upscale, Lip Sync, Motion Control, Face Swap | Grupo “Editar fotos e vídeos” | Cabeçalho › Editar |
| Audio › Text to Speech, Voice Change | Áudio e voz | Cabeçalho › Áudio · Início › Criar áudio |
| Audio › Translate | Continua visível, marcada como “(em breve)” e “indisponível”, com alternativas | Cabeçalho › Áudio › Traduzir |
| AI Agent | Pedir ao assistente | Ferramentas › Assistente… (e na busca sem resultado: “Descrever ao assistente”) |
| Studios › Ads, Marketing, Shorts, Faceless | Marketing e redes sociais | Cabeçalho › Ferramentas |
| Studios › Workflows, Explore Apps | Fluxos prontos e automação (com os 10 fluxos listados um a um) | Cabeçalho › Ferramentas |
| Studios › AI Clipping | Cortes curtos de um vídeo longo | Cabeçalho › Editar |
| Studios › Vibe Motion | Animação de textos e gráficos | Ferramentas › Fazer vídeos |
| CLI & MCP | Conectar outros programas | Ferramentas › Assistente, integrações e ajustes |
| Docs, GitHub | Documentação (site), Código-fonte (GitHub), com a etiqueta “Abre no navegador · site externo” | Ferramentas › Assistente, integrações e ajustes |
| Avatar › Toggle theme | Botão “Tema claro/escuro” | Cabeçalho, à direita |
| Avatar › Settings | Configurações | Cabeçalho, à direita |
| Idioma | Seletor “PT · Português” | Cabeçalho, à direita |
| `/studio/tools/<ferramenta>` | Mesmo endereço, agora com o grupo marcado no cabeçalho (Editar, Vídeo ou Áudio) | — |

## 4. Atalhos de quem já conhece

* Todos os endereços antigos continuam funcionando, inclusive `?kind=…&tab=…`, `/studio/tools/*` e `/studio/workflows?app=…`.
  Favoritos e links salvos não quebram.
* `/studio` **com** parâmetros abre o compositor antigo como antes. Só `/studio` puro virou o Início.
* “Imagem — modo completo” fica a um clique da tela simples e leva a descrição junto.
* Em Ferramentas, “/” leva à busca.
* A biblioteca antiga com pastas continua em `/studio/assets`.

## 5. Rotas agrupadas (equivalentes)

| Grupo | Rotas |
|---|---|
| Compositor de imagem | `/studio?kind=image&tab=text_to_image`, `…reference_to_image`, `…ai_influencer`, `…face_swap`, `…upscale_image` |
| Compositor de vídeo | `/studio?kind=video&tab=text_to_video`, `image_to_video`, `reference_to_video`, `edit_video`, `extend_video`, `upscale_video`, `remix`, `lip_sync`, `motion_control` · `/studio/tools/{edit-video, extend-video, video-upscale, remix, lip-sync}` |
| Ferramentas próprias (mesma página `index.html`) | `/studio/tools/{face-swap, photo-enhance, video-enhance, pet-lip-sync, avatar-video, act, voice-studio}` |
| Estúdio de voz | `/studio?kind=audio&tab={tts, voicechange, translate, music}` · `/studio/tools/voice-studio` |
| Estúdios com páginas próprias | `/ads-studio`, `/marketing-studio`, `/shorts-studio`, `/faceless-studio[/<id>]`, `/studio/vibe-motion`, `/studio/clipping` |
| Fluxos | `/studio/workflows[?app=<fluxo>]`, `/studio/apps` |
| Biblioteca | `/studio/library[?tab=files\|voices]` (nova) · `/studio/assets` (antiga) |
| Outros | `/studio/agent[/<sessão>]`, `/studio/mcp-cli`, `/settings` |
