# Sistema de design — Cenara (marca provisória)

Área do cliente em React (`frontend/`). Este documento registra as referências, a marca, os tokens e as regras. A
implementação dos tokens está em `frontend/src/styles/globals.css`; a marca em `docs/marca/` e
`frontend/src/components/brand/Logo.tsx`.

## 1. Referências inspecionadas

Só **páginas públicas**, abertas no navegador (Edge, sem login), em 1440×900, tema claro e escuro quando havia.
**Nenhum painel autenticado foi visto**: as telas internas desses produtos não foram acessadas e nada aqui afirma
como elas são. Nenhum logo, ícone, ilustração, texto ou marca foi copiado; as capturas de referência ficaram fora do
repositório.

| Referência | Endereço | O que foi aproveitado (como princípio, não como cópia) |
|---|---|---|
| Linear | https://linear.app/ | superfícies neutras em camadas, bordas finas (hairline), barra lateral compacta, tipografia contida |
| Vercel | https://vercel.com/ | contraste alto preto/branco, botão principal escuro, espaçamento generoso |
| Raycast | https://www.raycast.com/ | modo escuro de verdade (cinzas, não preto puro), brilho mínimo |
| Higgsfield | https://higgsfield.ai/ | galeria de modos com mídia em primeiro plano, cartões verticais |
| Arcads | https://www.arcads.ai/ | fluxo curto até o primeiro vídeo, CTA único |
| Creatify | https://creatify.ai/ | etapas claras do produto ao anúncio; preços explicados |
| CapCut | https://www.capcut.com/ | estilos de legenda mostrados como amostra visual |
| Pippit | https://www.pippit.ai/ | criação a partir do link/foto do produto, linguagem para vendedores |
| Apple HIG | https://developer.apple.com/design/human-interface-guidelines/ | alvos de toque, movimento reduzido, tema do sistema, hierarquia |

Conclusões aplicadas:
- **Mídia primeiro.** Os vídeos são 9:16 e aparecem como 9:16 (miniaturas, player, prévia na criação).
- **Um acento só.** Todo o resto é neutro; o acento marca a ação principal e o estado selecionado.
- **Sem os clichês de "app de IA".** Nada de gradiente roxo, brilho, partículas, faíscas (✨), robô, estatística
  inventada ou ícone emoji.
- **Uma ação principal por tela**, sempre visível (barra de ações fixa na criação).

## 2. Marca (provisória)

- **Nome:** Cenara, de *cena*. Configurável sem mexer no código: `VITE_BRAND_NAME` no build
  (`frontend/src/app/brand.ts`).
- **Busca feita:** uma busca pública não encontrou ferramenta de vídeo ou anúncio com esse nome. Os domínios
  cenara.com / .app / .ai / .com.br **já estão registrados por terceiros**.
- **Isto não é liberação de marca.** Nenhuma busca no INPI nem em outro órgão foi feita. Antes de usar
  comercialmente, é preciso uma busca de anterioridade com um profissional.
- **Alternativas consideradas:** Kadro, Vitrina, Revela (já existe uma ferramenta de imagem "Revela AI") e Montra.
- **Símbolo** (`docs/marca/simbolo.svg`): um quadro 9:16 aberto à direita (a cena) com um ponto no centro (o
  produto). Geométrico, monolinha, original.
- **Nome desenhado** (`docs/marca/nome.svg`): "cenara" em minúsculas, desenhado à mão em traço geométrico. Não usa
  fonte de terceiros.
- **Arquivos:** assinatura (`assinatura.svg`), ícone de app (`icone-app.svg`) e favicon (`frontend/public/favicon.svg`).
- **O que a marca evita:**
  - não sugere TikTok: nem nota musical, nem as cores ciano/rosa, nem o nome;
  - não usa "…AI" no nome;
  - não tem robô nem faísca.

## 3. Tokens

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `--background` | `#f7f7f5` | `#0c0c0e` | fundo da página |
| `--surface` | `#ffffff` | `#141417` | cartões |
| `--surface-2` / `-3` | `#f2f2ef` / `#ebebe7` | `#1b1b1f` / `#232328` | camadas, trilhos, campos |
| `--foreground` | `#121214` | `#f2f2f0` | texto |
| `--muted-foreground` | `#63636b` | `#a1a1aa` | texto secundário |
| `--subtle-foreground` | `#74747c` | `#898992` | legenda, metadado |
| `--border` / `--border-strong` | `rgb(18 18 20/.09)` / `/.16` | equivalentes claros | bordas finas |
| `--brand` (acento "brasa") | `#c4410f` (texto branco 5,11:1) | `#ff6a33` (texto `#1a0a03`, 6,76:1) | ação principal, seleção |
| `--brand-ink` | `#b23b0d` | — | texto no acento suave |
| botão principal | quase preto | quase branco | ação neutra (Continuar, Salvar) |
| estados | success / info / warning / danger + versões `-soft` | idem | selos de estado |

- **Tipografia:** Inter Variable, servida pelo próprio app (`@fontsource-variable/inter`, licença OFL), sem
  Google Fonts e sem chamada externa. Números tabulares (`.tabular`) em contadores e datas.
- **Raio:** base de 0,75rem; cartões em `rounded-2xl`, controles em `rounded-md`/`lg`, selos em `rounded-full`.
- **Sombras:** `shadow-xs` e `shadow-sm`; nada de brilho colorido.
- **Movimento:** 120 / 200 / 320 ms com curva `cubic-bezier(.2,.8,.2,1)`, via Motion.
  - `MotionConfig reducedMotion="user"`.
  - `prefers-reduced-motion` zera animações e transições no CSS.
  - As ilustrações dos modos ficam paradas.
- **Utilitários:** `.glass` (barra móvel translúcida), `.hairline`, `.tabular`, `.scrollbar-none`, `.touch-link`.

## 4. Temas

- **Claro, Escuro e Sistema**, guardados em `localStorage["cenara.tema"]`.
- **Sem flash:** um script curto em `frontend/index.html` aplica a classe `dark` antes de o React carregar.
- **Sistema** acompanha `prefers-color-scheme` ao vivo.

## 5. Componentes

- **Base:** shadcn/ui oficial (CLI `shadcn@4.24.1`), copiado para `src/components/ui/`, sobre Radix (`radix-ui`):
  - button, dialog, dropdown-menu, select, switch, tabs, tooltip, sheet;
  - input, textarea, badge, skeleton, separator, radio-group, label, progress, scroll-area, popover, toggle,
    toggle-group.
- **Do produto:**
  - `ModeArt`: ilustração SVG animada e original de cada modo;
  - `ModeCard` e `ModeGallery`;
  - `UploadZone`: arrastar, colar ou escolher, com progresso e validação;
  - `VoiceLibrary`: prévia, filtro por gênero e idioma;
  - `CaptionSample`: amostra realista de cada estilo de legenda;
  - `PhoneFrame` e `CreationPreview`;
  - `AdThumb` e `StatusBadge`;
  - `PublishPanel` e `PublicationRow`;
  - `States`: carregando, erro, vazio, cabeçalho.
- **Ícones:** Lucide, com `aria-hidden`, sempre ao lado de texto ou dentro de um botão com `aria-label`.

## 6. Layout e navegação

- **Computador:**
  - barra lateral de 240 px: Visão geral, Criar vídeo, Meus vídeos, Publicações, Meu plano;
  - abaixo, o cartão da franquia;
  - no rodapé, Conta, idioma e tema.
- **Celular:**
  - barra superior translúcida com a marca, a franquia, o idioma, o tema e a conta;
  - barra inferior com as 5 abas, respeitando a área segura.
- **Aviso de demonstração:** a faixa superior aparece sempre que a produção é simulada. A publicação simulada tem
  selo próprio ("Simulado").
- **Toque:** em telas de toque (`pointer: coarse`), botões, gatilhos, abas e links compactos têm pelo menos 40 px.
- **Pulo para o conteúdo:** link `#conteudo`. Foco visível com anel de 3 px.

## 7. Escrita

- Português do Brasil como fonte; inglês e espanhol completos (`src/i18n/locales/`).
- Frases curtas, voz ativa, sem jargão técnico.
- **O cliente nunca vê:** nome de provedor, nome de modelo, custo, saldo, "crédito" nem o laboratório. O teste de
  ponta a ponta e o teste da API conferem isso.
- **Simulação sempre dita:** "Simulado", "Publicada (simulação)", "Assinar (simulado)".
