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
- **Três propostas desenhadas (2026-12-15):** Cenara, Auvra e Vitrena, com verificação pública preliminar de
  domínios e nomes parecidos, em `docs/marca/propostas/README.md`. Nenhuma foi liberada juridicamente.
- **Símbolo** (`docs/marca/simbolo.svg`): um quadro 9:16 aberto à direita (a cena) com um ponto no centro (o
  produto). Geométrico, monolinha, original.
- **Nome desenhado** (`docs/marca/nome.svg`): "cenara" em minúsculas, desenhado à mão em traço geométrico. Não usa
  fonte de terceiros.
- **Arquivos:** assinatura (`assinatura.svg`), ícone de app (`icone-app.svg`) e favicon (`frontend/public/favicon.svg`).
- **O que a marca evita:**
  - não sugere TikTok: nem nota musical, nem as cores ciano/rosa, nem o nome;
  - não usa "…AI" no nome;
  - não tem robô nem faísca.

## 3. Tokens (refinamento de 2026-12-15: monocromático, sem laranja)

A referência visual desta rodada é a captura do dono (barra lateral clara, botões pretos, cartões de modo compactos,
painel de prévia à direita, três etapas). O acento laranja ("brasa") saiu: o produto é grafite e branco, com um azul
acinzentado discreto (`--tint`) só para seleção e progresso.

| Token | Claro | Escuro (grafite) | Uso |
|---|---|---|---|
| `--background` | `#F5F6F8` | `#111214` | fundo da página |
| `--surface` | `#FFFFFF` | `#17191C` | cartões |
| `--surface-2` / `-3` | `#EEF0F3` / `#E6E9ED` | `#1E2024` / `#272A2F` | camadas, trilhos, campos |
| `--foreground` | `#15171B` | `#ECEEF1` | texto |
| `--muted-foreground` | `#676D78` | `#9AA0AA` | texto secundário |
| `--border` | `#E2E5EA` | equivalente claro | bordas finas |
| `--primary` (ação principal) | `#202226` (texto branco) | `#ECEEF1` (texto grafite) | botão principal, item selecionado |
| `--tint` / `--tint-soft` | `#879AB5` / `#E9EDF3` | `#8FA2BD` a 14% | seleção de cartão, barra de franquia, avisos neutros |
| `--brand*` | mapeado para o grafite | idem | mantido só por compatibilidade; nenhum laranja |
| estados | success / warning / danger + `-soft` | idem | só onde o estado importa (falhou, em produção) |

- **Sombras em camadas:** `shadow-xs` (1 px + 2 px difusa) em cartões, `shadow-md` em menus e diálogos; sem brilho
  colorido, sem neon, sem gradiente.
- **Tipografia:** Inter Variable (OFL, servida pelo app). As amostras de legenda usam **Poppins** (OFL), a mesma
  fonte que o FFmpeg/libass grava no vídeo (`web/app/fontes/`, `@font-face "Poppins Legenda"`): a prévia mostra a
  legenda que sai de verdade.
- **Movimento:** 120 / 200 / 320 ms; `prefers-reduced-motion` desliga animação, legendas animadas e vídeos de exemplo
  em reprodução automática.

## 4. Temas

- **Claro, Escuro e Sistema** (Configurações → Aparência), guardados em `localStorage["cenara.tema"]`.
- **Sem flash:** um script curto em `frontend/index.html` aplica a classe `dark` antes de o React carregar.
- **Escuro grafite** (`#111214`), não preto puro; as notificações (Sonner) seguem o tema.

## 5. Componentes

- **Base:** shadcn/ui sobre Radix (`radix-ui`), copiado para `src/components/ui/`.
- **Bibliotecas novas desta rodada (só duas, ambas MIT):**
  - `sonner` 2.0.8: avisos curtos (vídeo pronto, vídeo falhou, preferências salvas);
  - `media-chrome` 4.19.5: o player do vídeo pronto (barra de controles acessível, tema por variáveis CSS).
  Carregado só na página do vídeo (pedaço separado, ~48 KB gzip).
- **Avaliadas e não adotadas:** Embla/Swiper (a galeria cabe em grade CSS), wavesurfer.js (a forma de onda das vozes
  sai de 60 linhas com Web Audio), react-dropzone (o `UploadZone` já trata arrastar, colar e escolher), Lottie
  (os exemplos são vídeo real licenciado), date-fns/dayjs (o calendário usa `Intl`).
- **Do produto:**
  - `ModeGallery` / `ModeCard` / `ModeExample`: seis modos com vídeo de exemplo licenciado (Mixkit), pôster leve,
    vídeo carregado só quando o cartão aparece, mudo, toca no passar do mouse ou no foco, **um por vez**; no toque,
    toca o cartão selecionado. Selo "Exemplo ilustrativo" sempre visível. Nenhum modo vem pré-selecionado.
  - `UploadZone`: arrastar, colar ou escolher; troca sem recorte; marca de obrigatório.
  - `VoiceLibrary`: busca, gênero, favoritas, recentes, categorias, forma de onda, uma prévia por vez, selo
    "prévia de teste" quando o áudio não é a voz real.
  - `CaptionGallery` + `CaptionSample`: 15 estilos animados, com as cores e o contorno do ASS usado no FFmpeg.
  - `PhoneFrame`, `Stepper` (3 etapas), `SidePanel` (prévia e resumo à direita no computador).
  - `AdThumb` + `AdMenu` (menu de três pontos só com as ações que valem para o estado), `VideoPlayer`,
    `RatingForm`, `Calendar` (publicações), `Notifications` (sino + avisos).
- **Ícones:** Lucide, com `aria-hidden`, sempre ao lado de texto ou dentro de um botão com `aria-label`.

## 6. Layout e navegação

- **Computador:** barra lateral de 240 px com **Visão geral, Criar vídeo, Meus vídeos, Publicações, Configurações**;
  abaixo, o painel compacto do plano (nome, "23 de 30 vídeos", barra, renovação) que leva a Configurações → Plano;
  sino de avisos no topo da barra.
- **Celular:** barra superior com a marca e o sino; barra inferior com as 5 abas ("Ajustes" no lugar de
  "Configurações" para caber em 360 px).
- **Criação:** três etapas (Produto e modo → Personalização → Revisar e gerar), com o rascunho salvo no navegador a
  cada mudança (sobrevive a recarregar); painel à direita (≥1024 px) com o exemplo do modo ou a foto enviada, rotulado,
  e o resumo. **Nunca** aparece um "vídeo pronto" antes de existir um.
- **Plano** não é mais um item do menu: fica em Configurações (`/configuracoes#plano`); `/meu-plano` e
  `/minha-conta` redirecionam.
- **Toque:** em `pointer: coarse`, botões, rádios, gatilhos e ícones de menu têm pelo menos 40 px.
- **Aviso de demonstração:** faixa neutra enquanto a produção for simulada.

## 7. Escrita

- Português do Brasil como fonte; inglês e espanhol completos (`src/i18n/locales/`).
- Frases curtas, voz ativa, sem jargão técnico.
- **O cliente nunca vê:** nome de provedor, nome de modelo, custo, saldo, "crédito" nem o laboratório. O teste de
  ponta a ponta e o teste da API conferem isso.
- **Simulação sempre dita:** "Simulado", "Publicada (simulação)", "Assinar (simulado)".
