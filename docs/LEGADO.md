# Legado do Open Higgsfield: o que saiu, o que ficou e por quê

O TikTok Shop Studio nasceu do [Open Higgsfield](https://github.com/synvia-corp/Open-Higgsfield) (MIT). Em 14/12/2026 as ferramentas genéricas dele foram retiradas do app ativo.

- **Ponto de recuperação:** o ramo `arquivo/open-higgsfield-legado` (commit `bc95fae`, no GitHub) tem tudo como estava. Para consultar ou trazer algo de volta: `git checkout arquivo/open-higgsfield-legado -- <arquivo>`.
- **Licença:** o aviso MIT e o copyright da Synvia Corp continuam em `LICENSE`. O README original continua em `docs/README-original.md`.

## Como foi decidido

Nada saiu por estar na lista de candidatos; cada item foi conferido no código.

1. **Grafo de imports.** O motor de anúncios (`criador`, `comercial`, `laboratorio` e o que eles importam) não usava nenhum módulo removido.
2. **Endereços chamados pelas três interfaces mantidas** (`web/app`, `web/cliente`, `web/laboratorio`). Do estúdio antigo, só as rotas de conexões de chave (`/studio/api/hub`, `/hub/key`, `/hub/check`, `/hub/key/{id}`) eram usadas.
3. **Funções sem nenhuma referência** depois da retirada, encontradas por varredura e removidas em rodadas.
4. **Testes.** Nenhum teste existente cobria só as ferramentas retiradas, então nenhum foi aposentado. Entrou um teste que confirma que os endereços antigos não respondem (`test_area_cliente.Separacao`).

## Retirado do app

| Ferramenta | O que saiu |
|---|---|
| Troca de rosto (vídeo e foto) e influenciador virtual | rotas `/studio/api/generate/face-swap*`, `ai-influencer`; `portrait.py`; `web/js/face-swap*.js`, `ai-influencer.js` |
| Sincronização labial (inclui a de pets) | `/studio/api/generate/lipsync`, `/studio/api/pet-lipsync/*`; `web/js/lip-sync.js` |
| Trocador de voz, estúdio de voz e músicas | `audio_routes.py`, `songs.py`; `web/js/voice-changer.js`, `voice-studio.js`, `music.js` |
| Estúdios de anúncios, marketing, shorts e faceless, e o agente | `studios/` inteiro (gateway, auth, skills), `studios_app.py`; páginas `ads`, `marketing`, `shorts`, `faceless`, `agent` |
| Recortes (clipping) e Vibe Motion | `clipping.py`, `vibe.py` e as páginas e scripts deles |
| Editor de fluxos (workflows) | rotas `/studio/api/workflows`; `web/js/workflows.js`; funções de fluxos da biblioteca |
| Instaladores de modelos locais | `localgen/` (Wan2GP e motor local), `scripts/build_video_engine.sh`, `requirements-local.txt`; rotas `/studio/api/local/*` |
| Estúdio genérico de imagem e vídeo, biblioteca, envios e pastas | as rotas `/studio/api/*` de geração, histórico, envios e pastas; o coletor de tarefas da biblioteca; as páginas `/studio`, `/studio/*` e `/settings`; o painel antigo de chaves e provedor padrão (`/studio/api/key`, `/providers`, `/hub/default`, `/hub/chat-models`) |
| Página antiga da loja TikTok | `tiktok_shop.py`, `/studio/tiktok-shop` (versão anterior ao criador) |
| CLI e servidor MCP | `oh.py`, `/studio/mcp-cli` |
| Interface antiga inteira | `web/index.html`, `web/js/`, `web/pages/`, `web/ui/`, `web/samples/`, `web/assets/` e os CSS/JS soltos em `web/`; `scripts/i18n_*` |
| Empacotamento do Open Higgsfield | `packaging/open-higgsfield.spec`, `build.sh`, `windows.iss`, `sign_mac.sh`, `entitlements.plist`, `install.sh` (apontava para o repositório original), `desktop_server.py` (sem uso) |
| Dependências | `websockets` e `pypdf` (só o estúdio antigo usava) |

Também saiu o botão "Abrir ferramentas avançadas" das Configurações do estúdio técnico.

**Testes e documentos aposentados junto:** `docs/redesign/`, o redesign das telas antigas do Open Higgsfield, com 15 MB de capturas.
- Os scripts de `docs/redesign/teste/` (Playwright e o servidor simulado do modelo local Z-Image) testavam só as telas retiradas, como `/studio`, `/studio/create/image`, `/settings` e a biblioteca. Eles não rodam mais.
- A suíte `tests/` não tinha nenhum teste exclusivo do legado, então nada saiu de lá.
- Tudo continua no ramo de arquivo.

Endereços antigos agora respondem 404 (ou 405 para POST). No site (`TSS_WEB=1`) nada mudou: eles já eram bloqueados.

## Mantido (e por quê)

| Parte | Por quê |
|---|---|
| `providers/` inteiro (fal, ElevenLabs, Gemini, OpenRouter, Replicate, Together, OpenAI, Groq, Hugging Face, Vercel, VideoRouter) | adaptadores reutilizáveis. Os métodos de recursos retirados (lip sync, trocador de voz) ficam nos adaptadores, sem rota que os chame |
| `hub.py`, `hub_routes.py`, `keystore.py`, `common.py` | conexões e verificação das chaves (usadas pelas Configurações do estúdio técnico) e leitura das chaves do `.env` |
| `hosted.py` e o modo `OH_HOSTED` | a pasta por visitante da biblioteca e o prefixo de caminho dependem dele. Retirá-lo exigiria reescrever `library` e `common` |
| `library.py` (arquivos, pastas de dados, tabelas) | arquivos de todos os vídeos (`/files`). As tabelas antigas ficam no banco: nada é apagado dos dados de ninguém |
| `saving.keep` | baixa e guarda o resultado dos provedores (usado pelo criador) |
| Recuperação de tarefas | é a do criador (id da tarefa guardado na cena antes da espera), não o coletor antigo |
| `visao.py` (OpenCV, U²-Net, Depth Anything, Faster Whisper), ffmpeg, legendas, histórico de versões das cenas | motor de anúncios |
| `criador.py`, `direcao.py`, `ias.py`, `geradores.py`, `creditos.py` | criação, inteligência criativa, análise do produto, orquestração e créditos |
| `comercial.py`, `laboratorio.py`, `financeiro.py`, `planos.py`, `registro.py`, `simulador.py`, `vozes.py`, `piloto.py`, `simulacao.py` | área do cliente, laboratório, razão, escolha automática e piloto |
| `desktop.py` e `packaging/tiktok-shop-studio.*` | aplicativo e instalador do Windows |

## Medições (antes → depois)

Medido com o mesmo script nos dois estados (`git ls-files`; rotas contadas por método).

| Medida | Antes (`bc95fae`) | Depois |
|---|---|---|
| Rotas HTTP do app | 231 | 72 |
| Rotas sob `/studio` | 155 | 4 (conexões de chave) |
| Python do app (fora de testes e docs) | 91 arquivos · 23.583 linhas · 1,2 MB | 41 arquivos · 12.589 linhas · 0,67 MB |
| Interface (`web/`) | 342 arquivos · 6,0 MB | 14 arquivos · 0,62 MB |
| Repositório sem docs e testes | 480 arquivos · 66.522 linhas · 7,8 MB | 72 arquivos · 15.277 linhas · 1,8 MB |
| Repositório inteiro (com docs e testes) | 652 arquivos · 80.119 linhas · 22,8 MB | 115 arquivos · 23.971 linhas · 2,6 MB |
| Dependências em `requirements.txt` | 6 | 4 (fastapi, uvicorn, httpx, python-multipart) |
| Arquivos de requisitos | 3 | 2 (`requirements.txt`, `requirements-visao.txt`) |
| Módulos locais carregados ao abrir o app | 49 | 40 |
| Tempo para importar o app | 1,24 s | 0,86–1,35 s (varia entre execuções; sem diferença medível) |
