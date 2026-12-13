# Redesign do Open Higgsfield — entrega

Ramo `redesign` sobre o código recebido (ramo `original`, commit `56b2abc`). **O aplicativo instalado no Windows não foi
modificado.** O trabalho foi feito numa cópia de desenvolvimento, sem credenciais, sem modelos, sem gastar créditos e sem
ligar o microfone.

## O que há aqui

| Entrega pedida | Onde |
|---|---|
| Aplicativo navegável (funcional, não protótipo) | o próprio projeto neste ramo: `web/ui/` (telas novas) e as telas antigas adaptadas |
| Mapa de navegação anterior e novo | [`mapa-navegacao.md`](mapa-navegacao.md) e, linha a linha (213 capturas do PDF), [`mapa.csv`](mapa.csv) |
| Biblioteca de componentes com estados | [`componentes.html`](componentes.html) (abre direto do disco) |
| Comparações visuais com a página do PDF | [`comparacao.html`](comparacao.html) · imagens em `capturas/antes/` e `capturas/depois/` |
| Resultado dos testes do roteiro | [`testes.md`](testes.md) · dados brutos em `resultados/` · capturas em `capturas/testes/` |
| O que ficou de fora e por quê | [`fora-do-escopo.md`](fora-do-escopo.md) |
| Revisão como primeira vez de alguém | [`revisao-primeiro-uso.md`](revisao-primeiro-uso.md) |
| Roteiro para sessões com iniciantes | [`testes.md` §5](testes.md#5-sessões-com-iniciantes). **As sessões não foram realizadas.** |

## O que mudou no código

| Arquivo | O quê |
|---|---|
| `web/ui/oh.css`, `web/ui/oh-ui.js` | design system (tokens claro/escuro, botões, campos, etiquetas de custo, diálogos), cabeçalho comum, regras de custo |
| `web/ui/home.js`, `create-image.js`, `library.js`, `tools.js`, `catalog.js`, `pages.css` + `web/pages/{home,create-image,library,tools}.html` | Início, Criar uma imagem, Minhas criações, Ferramentas |
| `web/ui/legacy.css` | aplica a identidade nova às telas antigas sem mexer na lógica delas |
| `web/chrome.js` | monta o cabeçalho novo nas telas antigas; janela de chave reescrita |
| `web/js/composer.js` | linha Onde/Custo e **confirmação antes de criar na nuvem** no modo completo de imagem e vídeo |
| `web/js/boot.js` | o modo completo aceita `host=` (mantém o lugar exato, ex.: neste computador) e recebe a descrição vinda da tela simples |
| `web/js/shared.js`, `web/index.html`, `web/pages/*.html` | acessibilidade (nomes, textos alternativos, teclado), aviso de Traduzir, links do novo CSS |
| `web/js/i18n.js`, `web/js/i18n-pt.js` | traduções que faltavam (Shorts, confirmações de custo, janela de chave) e correção de “VídeoRouter” |
| `web/js/apps-data.js` | descrição do fluxo “Vídeo de viagem” corrigida (duas imagens, não três) |
| `app.py` | rotas `/studio` (Início), `/studio/create/image`, `/studio/library`, `/studio/tools`. `/studio` com parâmetros continua abrindo o compositor antigo. |

Nenhuma rota, função ou fluxo foi removido. Os endereços antigos continuam válidos.

## Como abrir

Precisa de Python 3.10 ou mais novo, com as dependências de `requirements.txt`.

```bash
pip install -r requirements.txt
```

**Com o servidor de teste** (modelo local simulado, sem GPU e sem baixar nada):

```bash
DATA_DIR=/tmp/oh-teste SIM_LOCAL=ready python docs/redesign/teste/servidor_simulado.py
```

Abra `http://127.0.0.1:8788/studio`. `SIM_LOCAL` aceita `ready`, `download`, `downloading`, `engine` e `manual`; `PORT` muda a
porta. A “imagem” criada é um degradê sintético marcado “SIMULACAO”. Não use este servidor para criar algo de verdade.

**Com o app de verdade**, numa cópia de teste: rode `app.py` do jeito de sempre e abra `/studio`. Para experimentar na
janela do Windows sem tocar na instalação em uso, aponte uma cópia separada do `Studio.exe` para esta pasta. Não substitua a
instalação atual antes de você decidir.

## Como rodar os testes

Precisa de Node 18+ com Playwright (`npm i -g playwright` e `npx playwright install chromium`, se ainda não tiver). Suba os
servidores de teste em portas separadas, um por estado do modelo local:

```bash
DATA_DIR=/tmp/oh-pronto PORT=8788 SIM_LOCAL=ready python docs/redesign/teste/servidor_simulado.py
```

```bash
DATA_DIR=/tmp/oh-baixar PORT=8791 SIM_LOCAL=download python docs/redesign/teste/servidor_simulado.py
```

```bash
DATA_DIR=/tmp/oh-motor PORT=8792 SIM_LOCAL=engine python docs/redesign/teste/servidor_simulado.py
```

```bash
DATA_DIR=/tmp/oh-manual PORT=8793 SIM_LOCAL=manual python docs/redesign/teste/servidor_simulado.py
```

Depois, de dentro de `docs/redesign`:

```bash
node teste/percurso_imagem.js capturas/testes 1536 960
```

```bash
BASE=http://127.0.0.1:8791 ESTADO=download node teste/estados_custo.js capturas/testes
```

```bash
node teste/regressao.js capturas/testes
```

Os demais seguem o mesmo padrão: `teclado_zoom_idioma.js`, `rotas_ferramentas.js`, `confirmacao_modo_completo.js`,
`cabecalho_larguras.js`. Para a acessibilidade automática, instale o axe-core **fora do projeto** e aponte para ele:

```bash
AXE=/caminho/para/node_modules/axe-core/axe.min.js node teste/acessibilidade_axe.js resultados/axe.json
```

Cada script imprime um JSON com “passou”/“falhou” por passo. Nenhum script envia algo para a nuvem: os envios são
interceptados e respondidos com erro identificado como TESTE.

## Como voltar à versão anterior

O código recebido está intacto no ramo `original`.

```bash
git checkout original
```

Para comparar tudo o que mudou:

```bash
git diff original redesign --stat
```

Para desfazer só uma parte, por exemplo voltar o compositor antigo ao que era:

```bash
git checkout original -- web/js/composer.js
```

Como o app instalado não foi tocado, não há nada a desfazer nele.

## Garantias desta entrega

* Nenhum arquivo `.env`, chave, perfil, modelo de IA, DLL ou dado do usuário está no repositório nem nas capturas
  (verificação em `testes.md` §6).
* Nenhum crédito foi gasto. Nenhum material foi publicado. O microfone não foi ligado. Nenhum plugin foi instalado no projeto.
* Todas as respostas de conta, preço e falha usadas nos testes são simuladas e identificadas no próprio script.
