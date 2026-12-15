# Área do cliente (frontend React)

A área do cliente é um app React estático em `frontend/`, compilado para `web/painel/` e servido pelo próprio
FastAPI, na **mesma origem** (sem CORS, sem servidor extra). O FastAPI continua sendo a autoridade:
- planos, franquia, razão financeiro, validação dos pedidos, produção e publicação vivem no backend;
- o frontend só mostra e envia.

## Pilha (versões exatas, `package-lock.json` versionado, `.npmrc` com `save-exact`)

| Pacote | Versão | Para quê |
|---|---|---|
| react / react-dom | 19.3.1 | interface |
| typescript | 7.0.2 | tipagem estrita (`strict`, `noUncheckedIndexedAccess`) |
| vite / @vitejs/plugin-react | 8.4.3 / 6.3.1 | build e servidor de desenvolvimento |
| tailwindcss / @tailwindcss/vite | 4.3.5 | estilos (tokens em `src/styles/globals.css`) |
| shadcn (CLI) + radix-ui | 4.24.1 + 1.8.4 | componentes acessíveis, copiados para `src/components/ui` |
| class-variance-authority / clsx / tailwind-merge / tw-animate-css | 0.7.1 / 2.1.1 / 3.7.3 / 1.4.0 | variantes e classes |
| motion | 15.0.2 | movimento (respeita movimento reduzido) |
| lucide-react | 1.91.0 | ícones |
| @tanstack/react-query | 5.108.7 | dados do servidor, cache, consulta periódica durante a produção |
| react-router | 8.5.4 | rotas, páginas carregadas sob demanda |
| i18next / react-i18next | 27.2.12 / 18.0.3 | pt-BR, en, es |
| @fontsource-variable/inter | 5.3.2 | fonte servida localmente |
| sonner | 2.0.8 | avisos curtos (toasts) que seguem o tema |
| media-chrome | 4.19.5 | player do vídeo pronto (só na página do vídeo) |
| vitest / jsdom / @testing-library/* | 5.1.2 / 31.3.0 / 16.3.3 · 14.6.15 · 8.0.0 | testes |

Nada pago, nenhum modelo comprado, nenhuma fonte ou recurso de terceiros fora dessas licenças abertas.

## Estrutura

```
frontend/
  index.html                 script sem flash (tema e idioma antes do React)
  src/app/                   App (providers), router (páginas lazy), brand
  src/components/ui/         shadcn/ui
  src/components/{brand,layout,creation,media,publishing}/
  src/features/{home,create,library,video,publishing,settings}/   (create/draft.ts: rascunho)
  src/hooks/                 useTheme, consultas (TanStack Query)
  src/services/api.ts        cliente tipado da API /api/c (fetch + XHR para o envio com progresso)
  src/types/api.ts           tipos das respostas do backend
  src/i18n/                  pt-BR (fonte, define o tipo do dicionário), en, es
  src/test/                  setup, utilitários e specs (vitest)
```

## Rotas (as mesmas no FastAPI, que devolve `web/painel/index.html`)

| Rota | Página |
|---|---|
| `/` | Visão geral |
| `/criar` | criação em 3 etapas: produto e modo, personalização (idioma, narração, legendas), revisão; rascunho salvo |
| `/meus-videos` | biblioteca: busca, um filtro de estado, grade, menu de três pontos |
| `/anuncio/{id}` | progresso, vídeo pronto (player) ou falha (sem player), versões, avaliação |
| `/publicacoes` | calendário e publicações (simulação) |
| `/configuracoes` | plano (assinatura simulada), preferências criativas, aparência, idioma, conta |
| `/meu-plano`, `/minha-conta` | redirecionam para `/configuracoes#plano` e `/configuracoes` |

- **Arquivos estáticos:** `/painel/assets/*` saem com `Cache-Control: immutable` (nomes com hash).
- **Interface antiga:** `web/cliente/` foi removida.
- **Sem pacote compilado:** as rotas mostram uma página simples pedindo `npm run build`.
- **Modo web (`TSS_WEB=1`):** a área do cliente não é servida.

## Comandos

O Node portátil deste computador fica em `.venv/node`, ignorado pelo git; em outro computador, use Node 26.

```
cd frontend
npm ci              # instala exatamente o que está no package-lock.json
npm run dev         # http://localhost:5173/painel/ com proxy para o app em 127.0.0.1:8765
npm run typecheck   # tsc -b
npm test            # vitest (37 testes)
npm run build       # tsc -b && vite build -> ../web/painel
```

Ponta a ponta, no navegador, com o servidor falso. O Playwright fica num ambiente separado e não é dependência do
app:

```
<venv com playwright>/python tests/e2e/cliente.py <python do app> 8798     # 16 passos
<venv com playwright>/python docs/ui/capturas.py <python do app> 8811 <pasta> [raiz] [telas] [temas] [tela]   # tela: só a janela visível
```

## Tamanho do pacote (build de produção)

O código é dividido por fornecedor (`vite.config.ts`, `codeSplitting.groups`) e por página, com carga sob demanda.

| Pedaço | Tamanho | gzip |
|---|---|---|
| react | 218 kB | 67 kB |
| VideoPage (com media-chrome, só nessa página) | 199 kB | 47 kB |
| motion | 154 kB | 53 kB |
| index (shell e início) | 129 kB | 37 kB |
| radix | 123 kB | 38 kB |
| router | 100 kB | 32 kB |
| CSS | 81 kB | 14 kB |
| i18n | 56 kB | 18 kB |
| CreatePage | 32 kB | 9 kB |

Medido em 2026-12-15 (`npm run build`). Os vídeos de exemplo dos modos (`public/exemplos/`, 360×640, 75–190 KB
cada) só baixam quando o cartão aparece na tela; antes disso só o pôster JPG.

- **Primeira visita ao início:** cerca de 300 kB em gzip, mais a fonte (só o subconjunto latino é baixado).
- **Teste:** o teste da API confere que o JavaScript compilado não contém provedor, modelo, custo nem o laboratório.

## Windows e Docker

- **Docker:** o `Dockerfile` tem um estágio `node:26-slim` que roda `npm ci`, `npm test` e `npm run build`. A imagem
  final copia só `web/painel`, sem Node e sem `node_modules`.
- **Windows (`.github/workflows/windows.yml`):**
  1. `actions/setup-node` (Node 26);
  2. `npm ci`, `npm test` e `npm run build`;
  3. só depois, o empacotamento. O `desktop.py --autoteste` confere que `/criar` serve o pacote (`/painel/assets/`).
- **Uso local:** rode `npm run build` uma vez antes de abrir o app.
- **Fora do git:** `web/painel/` e `frontend/node_modules/` são ignorados; o pacote é sempre recompilado.

## Regras

- **Opções da criação:** todas chegam ao backend: `formato`, `narracao`, `voz`, `legendas`, `estilo_legenda`, `idioma`,
  `embalagem`, `nome`, `preco`, `caracteristicas`, `info`. O backend valida e recusa com mensagem; nunca ignora em
  silêncio.
  - UGC sem narração: 400.
  - Voz que não fala o idioma: recusada.
- **Clique duplo:** cria um pedido só (chave idempotente por tentativa).
- **Idioma do aplicativo ≠ idioma do vídeo:** trocar a interface não muda roteiro, narração, legendas nem texto do
  post.
- **Simulações:** pagamento, conta do TikTok, publicação e produção de demonstração são marcados como simulação na
  tela.
