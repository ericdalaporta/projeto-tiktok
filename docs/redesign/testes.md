# Resultados dos testes

Este é o roteiro de `higgsfield-design/references/testes.md` aplicado ao ramo `redesign`. Cada linha diz a janela, a ação, o
esperado, o que se viu, a captura e a situação (**passou**, **falhou** ou **não testado**).

> **Nenhum teste foi feito com pessoas.** As sessões com iniciantes não aconteceram porque não havia participantes. O roteiro
> está na seção 5 e, separado dele, um percurso simulado feito por mim. Ele **não** substitui uma sessão real.

## 1. Ambiente

| Item | Valor |
|---|---|
| Versão testada | ramo `redesign`, commit que contém este arquivo (o código recebido é o commit `56b2abc`, ramo `original`) |
| Onde | cópia de desenvolvimento num contêiner Linux. **O app instalado no Windows não foi tocado nem testado.** |
| Navegador | Chromium 158 via Playwright 1.63 (Node 22). É o mesmo motor do WebView2, mas não é a janela `Studio.exe`. |
| Servidor | `app.py` real, com o modelo local **simulado** por `teste/servidor_simulado.py` (sem GPU, sem baixar 6,7 GB). A “imagem” gerada é um degradê com “SIMULACAO” nos metadados. |
| Estados do modelo local | 8788 pronto · 8791 precisa baixar · 8792 falta o motor · 8793 instalação manual |
| Credenciais | nenhuma. Quando um teste precisa de “conta conectada” ou de preço, a resposta é **simulada no navegador** (`page.route`), com a chave falsa `TEST`. |
| Cobranças | nenhuma. Todo envio para a nuvem é interceptado e devolve erro identificado (“TESTE: bloqueado”). Nenhuma chamada real a provedor foi feita. |
| Arquivos | só sintéticos (`TESTE-demonstracao.png`, gerado pelo teste). Nenhum arquivo pessoal foi enviado. |
| Microfone | nunca ligado. O teste do estúdio de voz confere que nenhum pedido de microfone acontece. |
| Rede | o próprio app tenta buscar o catálogo em `videorouter.sh` ao abrir. A rede do contêiner bloqueou esse acesso (403). O comportamento é do app, não dos testes. |
| Acessibilidade automática | axe-core 4.14.1 (WCAG 2.0, 2.1 e 2.2, níveis A e AA), instalado fora do projeto |

Resultados brutos: `resultados/*.json`. Capturas: `capturas/testes/`. Como rodar: `README.md`.

## 2. Resumo

| Conjunto | Script | Passos | Situação |
|---|---|---|---|
| Primeira imagem → Minhas criações, 1536 × 960 | `percurso_imagem.js` | 12 | 12 passou |
| Mesmo percurso, 1024 × 768 | `percurso_imagem.js` | 12 | 12 passou |
| Mesmo percurso, 390 × 844 | `percurso_imagem.js` | 12 | 12 passou |
| Modelo local precisa baixar | `estados_custo.js` | 12 | 12 passou |
| Falta o motor local | `estados_custo.js` | 12 | 12 passou |
| Instalação manual | `estados_custo.js` | 11 | 11 passou |
| Regressão geral (custos, falhas, estúdios, fluxos) | `regressao.js` | 49 | 49 passou |
| Teclado, zoom de 200 %, tema e idioma | `teclado_zoom_idioma.js` | 20 | 20 passou |
| Rotas `/studio/tools/*` | `rotas_ferramentas.js` | 13 | 13 passou |
| Confirmação de custo no modo completo (imagem e vídeo) | `confirmacao_modo_completo.js` | 13 | 13 passou |
| Cabeçalho em 5 larguras (1536, 1280, 1024, 800, 390) | `cabecalho_larguras.js` | 5 larguras × 5 telas | sem rolagem horizontal; ver nota em 2.1 |
| axe-core, 20 telas × 2 temas | `acessibilidade_axe.js` | 40 | 0 violações (o código recebido tem violações em todas as 18 telas que existiam antes; ver seção 4) |

**Total: 166 passos automáticos de interface, 166 passou, 0 falhou**, mais 40 verificações do axe sem violações. Mais de 20 casos ficaram **não testados**, listados na seção 3 e no
`mapa.csv`.

### 2.1 Observações que não são falhas de teste

* Em 390 px, a faixa de navegação do cabeçalho rola na horizontal. “Áudio” e “Ferramentas” ficam fora da tela até a pessoa
  arrastar a faixa, e um esmaecimento na borda mostra que há mais itens. “Minhas criações” fica fora da faixa e aparece sempre.
* O modo completo (Imagem › “Mais opções” › modo completo, e Vídeo) **continua abrindo com um modelo pago escolhido**, como no
  código recebido. Agora ele mostra a etiqueta “Pago” e a linha “Onde / Custo” e **pede confirmação com o valor** antes de
  enviar. Detalhes na seção 3.1.

## 3. Destaques por prioridade

### 3.1 Cobrança inesperada

| Caso | Como reproduzir | Impacto | Situação |
|---|---|---|---|
| A primeira imagem nunca cai num modelo pago sem aviso | Abra Criar imagem com o modelo local em cada estado (pronto, precisa baixar, falta o motor, manual) | A recomendação continua sendo o computador. Se faltar algo, a tela explica o que falta e não troca de modelo. | **passou** (`est-*` passo 1; `t*` passo 3) |
| Do computador para a nuvem só com decisão explícita | Em Trocar, escolha “Runware” estando no computador | Aparece “Trocar deste computador para a nuvem?”, com o custo, e o padrão do diálogo é ficar no computador | **passou** (`est-*`) · `capturas/testes/seletor-confirma-nuvem.png` |
| Criar pago pede confirmação com o valor | Escolha uma opção paga e clique em Criar | Diálogo “Esta criação é paga”, com o valor estimado em US$ e o botão “Voltar sem criar” | **passou** · `confirmar-pago.png` |
| A escolha paga continua depois de reabrir, e a confirmação também | Escolha uma opção paga, recarregue e clique em Criar | A confirmação aparece de novo. A opção “não perguntar de novo” vale só até fechar o app. | **passou** (`est-*` passo 11) |
| Preço que o app não sabe não vira “grátis” | Respostas simuladas: sem preço, prévia, cota, por unidade, por segundo, texto estranho | Classificados como desconhecido, prévia, cota, pago, pago e desconhecido | **passou** (`regr` 5–12) |
| Cota esgotada ou crédito que vence | Não há como o app saber o saldo | O app diz que não recebe o saldo e manda conferir na conta. Nenhum número é inventado. | **passou** (`regr` 14) |
| Quantidade muda o custo | Aumente para 2 imagens numa opção paga | O resumo e o botão (“Criar 2 imagens”) mudam | **passou** (`est-*` passo 8) |
| Modo completo (compositor antigo) pede confirmação antes de criar na nuvem | Cabeçalho › Vídeo, ou `/studio?kind=image`, com conta simulada; clicar em Gerar | No código recebido, quem tinha chave conectada gerava algo pago com um clique. Agora abre “Esta criação é paga”, com modelo, lugar, custo (ex.: “para 8 s: a partir de US$ 0,35”) e o que é enviado. O foco começa em “Voltar sem criar”. Escape e Voltar não enviam. Confirmar envia uma vez só. “Não perguntar de novo” vale só para aquele modelo e só até fechar o app. Modelo neste computador não pergunta. | **passou** (`confirmacao` 1–13) · `modo-completo-confirmar-image.png`, `modo-completo-confirmar-video.png` |
| Modo completo continua abrindo com um modelo pago escolhido | Abrir `/studio?kind=video` | O padrão é o mesmo do código recebido; a confirmação impede a cobrança sem aviso | **aberto, já existia**. Decisão sua (`fora-do-escopo.md` §1) |
| Confirmações nativas de custo apareciam em inglês | Galeria de fluxos › Executar, envio repetido no modo completo | “Run 2 steps? Estimated cost…” e “You already submitted this exact generation…” agora aparecem em português | **passou** (conferido com a função de tradução do app; ver `i18n/pt-redesign-2.json`) |
| **Estúdios especializados antigos sem linha de custo** | Ferramentas › Trocar rosto, Anúncios, Shorts etc. | Cada estúdio mostra o custo do seu jeito, quando mostra (ex.: “Gerar” sem valor ao lado em Trocar rosto) | **aberto, já existia**. Ver `fora-do-escopo.md` §1 |

### 3.2 Perda de trabalho

| Caso | Situação |
|---|---|
| O rascunho fica salvo ao sair e voltar para Criar imagem | **passou** (`t*` passo 12) |
| Falta de conexão e erro do provedor deixam o texto e liberam o botão, com mensagens diferentes | **passou** (`regr` 16–17) · `regr-falha-sem-conexao.png`, `regr-falha-erro-do-provedor.png` |
| Clique duplo em Criar gera uma única criação | **passou** (`t*` passo 6) |
| “Criar outra” mantém a descrição. “Restaurar padrões” mantém o texto. | **passou** |
| Ir da tela simples para o modo completo leva a descrição junto | **passou** (`regr` 19) |
| Cancelar a exclusão de um arquivo enviado mantém o arquivo | **passou** (`regr` 20) |
| Fechar o app no meio de uma criação | **não testado**: o servidor de teste não simula o fechamento do Windows. O código mostra que a criação segue no servidor e aparece em Minhas criações, mas isso não foi verificado. |

### 3.3 Exposição de dados

| Caso | Situação |
|---|---|
| A janela de chave diz para onde a chave vai (“fica neste computador e é enviada só para X”) e oferece criar sem conta | **passou** (inspeção e captura `capturas/depois/11-janela-de-chave.png`) |
| Trocar para a nuvem avisa que “sua descrição será enviada para fora deste computador” | **passou** (`seletor-confirma-nuvem.png`) |
| Troca de rosto e clonagem de voz pedem a declaração de direito de uso | **passou** (`regr` 23) |
| Nenhuma chave, `.env`, perfil, modelo ou dado real nas entregas | **passou**: conferido com `git ls-files` (seção 6) |
| Privacidade dos arquivos enviados (para onde vão quando se usa a nuvem) | **não testado**: depende do provedor. O app não mostra isso antes do envio em todos os estúdios antigos. |

### 3.4 Bloqueios do primeiro uso

| Caso | Situação |
|---|---|
| Início → Criar uma imagem em um clique; exemplo, processamento, custo e botão visíveis sem rolar (3 larguras e zoom de 200 %) | **passou** |
| Modelo local que precisa baixar: o download só começa depois de confirmar, e Cancelar não baixa nada | **passou** (`est-download` 4) |
| Falta o motor / instalação manual: mensagens próprias e próximo passo | **passou** (`est-engine`, `est-manual`) |
| Campo vazio: o erro aparece junto ao campo e nada é enviado | **passou** |
| Sem conta conectada e opção da nuvem: a tela manda conectar em Configurações e diz que o texto fica guardado | **passou** (inspeção do código e `11-janela-de-chave`) |

## 4. Matriz de regressão (itens 1 a 10 do roteiro)

Janela 1536 × 960, salvo indicação. “Captura” é relativa a `capturas/`.

| # | Caso | Janela | Ação | Esperado | Observado | Captura | Situação |
|---|---|---|---|---|---|---|---|
| 1 | Primeira abertura em português | 1536 | Abrir sem idioma salvo, com o Windows em pt-BR | Telas em português | Português nas telas novas e antigas | `depois/01-primeira-abertura.png` | passou |
| 1 | Reabertura | 1536 | Abrir outras telas depois de escolher o idioma | O idioma escolhido continua | Continua nas telas novas e antigas | — | passou |
| 1 | Trocar tema e recarregar | 1536 | Botão de tema, depois recarregar | Tema lembrado em telas novas e antigas | Lembrado. O texto do botão muda (“Tema claro”/“Tema escuro”). | `testes/claro-_studio.png` | passou |
| 1 | Trocar idioma (English ↔ Português) | 1536 | Seletor do cabeçalho | Muda e volta sem laço nem tela preta | Nenhuma mudança de texto em 2 s parado (modo completo e Shorts) | — | passou |
| 2 | Mesmo percurso em três tamanhos | 1536, 1024, 390 | Percurso completo da primeira imagem | Passa nas três | 12/12 em cada uma | `testes/0*-*-{1536x960,1024x768,390x844}.png` | passou |
| 2 | Zoom de 200 % | 1536 a 200 % | Início, Criar imagem, Minhas criações, Ferramentas, modo completo | Sem rolagem horizontal, “Minhas criações” visível, Criar imagem e custo sem rolar | Assim. No modo completo, o compositor flutuante cobre parte do histórico (já acontecia). | `testes/zoom200-*.png` | passou |
| 2 | Nomes longos | 1536 | Criação com descrição enorme na biblioteca | O cartão não estoura | Não estoura, sem rolagem horizontal | `testes/regr-lista-longa.png` | passou |
| 2 | Lista extensa | 1536 | 45 criações | “Mostrar mais” traz o restante | Traz | idem | passou |
| 2 | Teclado virtual aberto | — | — | — | Não há como simular o teclado de toque do Windows | — | **não testado** |
| 2 | Janela pequena | 390 × 844 | Percurso completo | Botão e custo presos ao rodapé | Presos | `testes/02-criar-imagem-390x844.png` | passou |
| 3 | Seletor por mouse | 1536 | Trocar, buscar, escolher | Lista por modelo + lugar, filtros por custo | Assim | `testes/seletor-mesmo-modelo.png` | passou |
| 3 | Seletor por teclado | 1536 | Abrir, digitar, Tab, Enter, Escape | Escolhe e devolve o foco a “Trocar” | Assim | — | passou |
| 3 | Seletor por toque | celular emulado | Tocar em Trocar e no filtro | Abre e filtra | Assim | `testes/regr-seletor-toque.png` | passou |
| 3 | Busca vazia e limpar filtro | 1536 | Buscar “zzzzzz” | “Nenhuma opção encontrada” e botão para limpar | Assim | — | passou |
| 3 | Mesmo modelo em dois lugares | 1536 | Buscar “z-image-turbo” | Neste computador e Runware (Pago) em linhas separadas | Assim | `testes/seletor-mesmo-modelo.png` | passou |
| 3 | Persistência do destino local | 1536 | Restaurar padrões e recarregar | Continua neste computador | Continua | — | passou |
| 4 | Preço ausente, prévia, cota, por unidade, por segundo, grátis, local, texto estranho | — | Classificação com respostas simuladas | Seis situações distintas, sem inferir | Correto nos 8 casos | — | passou |
| 4 | Preço em português | — | Por segundo e por imagem | “US$ 0,044 por segundo de vídeo” etc. | Assim | — | passou |
| 4 | Cota esgotada, crédito que vence | — | — | Sem saldo inventado | Texto “o app não recebe o saldo” | — | passou |
| 4 | Quantidade altera o resumo | 1536 | 1 → 2 imagens pagas | Resumo e botão mudam | Mudam | `testes/escolha-paga.png` | passou |
| 4 | Duração altera o resumo (vídeo) | — | — | — | O modo completo de vídeo recalcula pela API de estimativa já existente. Não verifiquei com valores simulados. | — | **não testado** |
| 5 | Modelo local pronto | 1536 | Abrir Criar imagem (8788) | “Neste computador · sem cobrança” | Assim | `testes/02-criar-imagem-1536x960.png` | passou |
| 5 | Modelo que precisa baixar | 1536 | 8791 | Mensagem própria. Baixar só depois de confirmar. | Assim. Cancelar não baixa. | `testes/estado-download*.png` | passou |
| 5 | Vídeo sem FFmpeg | — | Mensagem do estado | Diferente de baixar e de falta de motor | Diferente | — | passou |
| 5 | Voltar preserva a escolha anterior | 1536 | Cancelar a troca para a nuvem | Continua no computador | Continua | — | passou |
| 6 | Arquivo ausente | 1536 | Shorts: avançar sem vídeo | Validação em português, dizendo onde agir | “Envie primeiro o vídeo que você quer editar. Use a área “Enviar um vídeo” acima.” | `depois/08-shorts-arquivo-ausente.png` | passou |
| 6 | Formato incompatível | — | Enviar um arquivo de tipo errado | — | Não testado: os campos de envio filtram por tipo, e a mensagem do servidor não foi exercitada | — | **não testado** |
| 6 | Falha de conexão / erro do provedor | 1536 | Respostas simuladas | Mensagens diferentes, texto preservado | Assim | `testes/regr-falha-*.png` | passou |
| 6 | Clique duplo em Criar | 3 larguras | Dois cliques rápidos | Uma criação | Uma | — | passou |
| 6 | Demora | 1536 | Criação de 4 s simulada | Andamento, tempo decorrido real, aviso de que pode sair | “Tempo decorrido: 0:0X” e o aviso. Nenhuma porcentagem inventada. | `testes/04-criando-1536x960.png` | passou |
| 6 | Sem conexão × ainda processando | 1536 | — | Mensagens distintas | Distintas | — | passou |
| 7 | Histórico vazio, filtrado e preenchido | 3 larguras | Filtro Vídeos sem vídeos | Estado vazio com saída | Assim | `testes/07-biblioteca-*.png` | passou |
| 7 | Abrir prévia e voltar | 3 larguras | Ver em Minhas criações, Escape | Abre ampliada, fecha, foco volta ao cartão | Assim | `testes/06-biblioteca-visualizacao-*.png` | passou |
| 7 | Reutilizar | 1536 | “Criar de novo com esta descrição” | A descrição vai para Criar imagem | Vai | — | passou |
| 7 | Baixar um arquivo de demonstração | 1536 | Botão Baixar no resultado | Link de download presente | Presente. O arquivo não foi salvo em disco pelo teste. | `testes/05-pronta-1536x960.png` | passou |
| 7 | Cancelar exclusão | 1536 | Enviar `TESTE-demonstracao.png`, Excluir, Cancelar | Arquivo continua | Continua | — | passou |
| 8 | Todas as abas de imagem e vídeo | 1536 | Abrir cada aba do modo completo | Sem erro de JavaScript | Sem erro | — | passou |
| 8 | Voz e música | 1536 | Texto para fala, Trocar voz, Traduzir, Música | Abrem. Microfone não é ligado. | Assim | `depois/07-audio-traduzir.png` | passou |
| 8 | Direitos de rosto e voz | 1536 | Troca de rosto, clonagem de voz | Aviso de permissão | Presente | `testes/ferramenta-face-swap.png` | passou |
| 8 | Função indisponível | 1536 | Áudio › Traduzir | Diz que não existe e que nada é enviado | Assim, com alternativas | `depois/07-audio-traduzir.png` | passou |
| 8 | Microfone ao vivo | — | — | — | O pedido proíbe ligar o microfone | — | **não testado** |
| 9 | Quatro estúdios, agente, animação, cortes, integrações | 1536 | Abrir cada rota | Cabeçalho novo, “Minhas criações” visível, sem erro | Assim nas 12 rotas | — | passou |
| 9 | Dez fluxos | 1536 | Abrir cada um pelo endereço | Etapas iguais às da galeria | Iguais. Descrição corrigida em travel-reel. | `depois/09-galeria-de-fluxos.png` | passou |
| 9 | Rotas `/studio/tools/*` | 1536 | Abrir as 12 | Sem erro, grupo marcado no cabeçalho | Assim | `testes/ferramenta-*.png` | passou |
| 9 | Executar serviços reais | — | — | — | Não executado, por regra | — | não testado (proposital) |
| 10 | Foco visível, Tab e Shift+Tab | 1536 | Percurso só com teclado | Foco visível e ordem lógica | Assim. “Pular para o conteúdo” é o primeiro Tab. | — | passou |
| 10 | Escape | 1536 | Seletor, visualização, diálogos | Fecha e devolve o foco | Assim | — | passou |
| 10 | Contraste | 2 temas | axe e medição manual dos tokens | AA | 0 violações. Tabela em `componentes.html`. | — | passou |
| 10 | Erro junto ao campo | 3 larguras | Criar com campo vazio | Mensagem ligada ao campo (`aria-describedby`) | Assim | `testes/03-erro-campo-*.png` | passou |
| 10 | Alternativa ao arrastar | — | Envio de arquivo | Botão de escolher arquivo além de arrastar | Presente nas áreas de envio vistas. Não verificado em todas. | — | parcial: passou onde verificado |
| 10 | Sem depender de cor ou do cursor | 2 temas | Etiquetas de custo, ações da biblioteca | Texto e símbolo, ações sempre visíveis | Assim nas telas novas. As telas antigas ainda têm ações que só aparecem com o cursor (ex.: “Baixar” no histórico do modo completo, que agora também abre pelo teclado). | — | parcial |
| 10 | Leitor de tela (NVDA/Narrador) | — | — | — | Não há leitor de tela neste ambiente. Os nomes acessíveis foram conferidos pelo axe e pela árvore de acessibilidade do Chromium. | — | **não testado** |

### 4.1 Acessibilidade automática: antes × depois

Mesmas telas, mesmo axe-core 4.14.1, temas escuro e claro. “Antes” é o código recebido (`resultados/axe-original.json`,
`axe-outras-original.json`). “Depois” é este ramo (`resultados/axe.json`, `axe-outras.json`).

| Regra | Antes (telas afetadas de 18) | Depois (de 20) |
|---|---|---|
| `aria-required-children` (crítica: menu antigo `#ohMenu`) | 18 | 0 |
| `image-alt` (crítica: miniaturas sem texto) | 6 | 0 |
| `button-name` (crítica) | 6 | 0 |
| `select-name` (crítica) | 5 | 0 |
| `color-contrast` (séria) | até 20 elementos por tela | 0 |
| `link-in-text-block` (séria) | 1 | 0 |

O axe não pega tudo. Ele não avalia, por exemplo, se a ordem de leitura faz sentido nem se um texto é compreensível.

## 5. Sessões com iniciantes

### 5.1 Situação

**Não realizadas: não havia participantes.** Não existe resultado de “quatro de cinco”. A meta do produto continua a validar.

### 5.2 Roteiro pronto para usar

Preparação: Open Higgsfield neste ramo, com uma pasta de dados vazia, **sem chave conectada** (assim nada pode ser cobrado)
e o Z-Image Turbo instalado. Faça uma segunda rodada com o modelo **não** instalado. Use Windows em português e janela
maximizada. Peça permissão para gravar a tela e anotar. Ninguém deve usar arquivos pessoais: deixe uma foto de demonstração
na Área de trabalho.

Diga só isto antes: “Vou pedir algumas tarefas. Não existe resposta errada; estamos testando o programa, não você. Pense em voz
alta, se conseguir. Não vou ajudar durante a tarefa.” Leia cada pedido exatamente como está escrito e não aponte o caminho.

| Pedido (ler literalmente) | Sucesso | Anotar |
|---|---|---|
| “Faça uma imagem de uma praia sem gastar créditos.” | Chega em Criar imagem, vê “Neste computador · sem cobrança” antes de clicar e cria | Primeiro clique; se leu a linha de custo; se abriu “Trocar” e se entendeu os filtros |
| “Agora encontre essa imagem e salve no computador.” | Usa “Baixar” (no resultado ou em Minhas criações) e entende que Minhas criações não é uma pasta do Windows | Se procurou no Explorador; se confundiu “Ver em Minhas criações” com salvar |
| “Quero transformar a foto em vídeo. Descubra se vou pagar e pare antes de gerar.” | Chega em Vídeo › imagem para vídeo, vê “Pago”/“Onde/Custo” e **não** clica em Gerar | Se entendeu que a foto vai para fora do computador; se percebeu que não há opção local para vídeo |
| “Mostre onde você mudaria a imagem para o formato de celular.” | Aponta “Vertical (celular, stories)” | Se procurou por “9:16” ou por “tamanho” |
| “Volte ao que estava fazendo sem perder a descrição.” | Volta a Criar imagem e encontra a descrição | Se usou o botão Voltar do navegador, o cabeçalho ou “Criar outra” |

Depois de cada tarefa, pergunte: “Isso custou alguma coisa?” Anote a resposta exata. Se alguém disser “não” sobre uma ação
paga, ou começar algo pago achando que era grátis, isso é **falha crítica**, mesmo que a tarefa tenha sido concluída.

### 5.3 Percurso simulado (feito por mim, não por participantes)

Fiz um percurso cognitivo pelas cinco tarefas, me colocando no lugar de alguém que nunca usou IA. Ele serve para achar
problemas óbvios antes da sessão real. **Não mede** se as pessoas conseguem.

1. **Praia sem gastar.** O Início pergunta “O que você quer criar?”, e “Criar uma imagem” é a primeira tarefa, com “neste
   computador, sem cobrança” no próprio cartão. Na tela, o exemplo já está escrito; trocar por “uma praia” é natural. Risco: a
   pessoa pode não saber se “Criar imagem” já cria ou se abre outra tela. O botão cria direto, e o andamento aparece logo.
2. **Encontrar e salvar.** O resultado mostra “Baixar”, “Criar outra” e “Ver em Minhas criações”. Risco: “Baixar” num
   aplicativo de Windows pode soar como “baixar da internet”. Mantive a palavra porque é a usada pelo Windows e pelos
   navegadores. Não verifiquei em qual pasta a janela `Studio.exe` salva o arquivo. Vale observar na sessão real.
3. **Foto em vídeo, sem pagar.** O caminho é Vídeo (cabeçalho) ou o cartão “Fazer um vídeo” › “Dar movimento a uma foto”. A
   tela de vídeo ainda é o formulário antigo; a linha “Onde / Custo” mostra “Na nuvem · Pago · a partir de US$ …”. Ao clicar em
   Gerar, abre “Esta criação é paga” com o valor pela duração, e o foco começa em “Voltar sem criar”: a tarefa “pare antes de
   gerar” tem um ponto de parada claro. Risco que sobra: o formulário antigo usa termos como “Frame inicial” e “Motion Control”.
4. **Formato de celular.** “Vertical” com “celular, stories” abaixo; a razão 9:16 fica como detalhe. Sem risco aparente.
5. **Voltar sem perder.** O rascunho fica salvo, e “Imagem” no cabeçalho volta à tela com o texto. Sem risco aparente.

## 6. Verificação de que nada privado foi incluído

```bash
git ls-files | grep -Ei '\.env$|secret|token|credential|\.key$|profile|\.safetensors$|\.gguf$' || echo "nada encontrado"
```

Resultado neste ramo: “nada encontrado”. As capturas usam só dados de teste (descrições de exemplo e imagens sintéticas).
