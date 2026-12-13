# Revisão final: a primeira vez de alguém

Fiz esta revisão me colocando no lugar de uma pessoa que nunca usou um computador para criar uma imagem. Ela não sabe o que
é “prompt”, “modelo”, “provedor” ou “GPU”. Em cada tela respondi às quatro perguntas do pedido: **o que faço agora, quanto
custa, como volto e onde meu trabalho aparece**. É uma revisão feita por mim, **não** um teste com pessoas.

Telas na ordem em que a pessoa as encontra (capturas em `capturas/depois/` e `capturas/testes/`).

## 1. Abrir o app — Início

![Início](capturas/depois/01-primeira-abertura.png)

| Pergunta | Resposta que a tela dá |
|---|---|
| O que faço agora? | O título pergunta “O que você quer criar?” e há quatro cartões grandes: Criar uma imagem (marcado como recomendado), Fazer um vídeo, Editar um arquivo e Criar áudio. Cada um tem uma frase em palavras comuns. |
| Quanto custa? | O texto abaixo do título diz que, em imagens e vídeos, o app mostra antes onde roda e quanto custa e pede confirmação antes de cobrar. O cartão de imagem diz “Pode ser feito neste computador, sem cobrança”. O quadro “Este computador e sua conta” mostra se o modelo local está pronto. |
| Como volto? | O cabeçalho é o mesmo em todas as telas; “Início” e o logotipo trazem a pessoa de volta. |
| Onde aparece? | “Minhas criações” está no cabeçalho, sempre visível, e as últimas criações aparecem logo abaixo dos cartões. |

**O que ainda pode confundir:** “Editar um arquivo” leva a uma lista de ferramentas, não a um editor. O cartão já mostra
dois atalhos diretos (“Melhorar a nitidez de uma foto”, “Fazer a boca acompanhar a fala”), mas vale observar numa sessão real.

## 2. Criar uma imagem

![Criar uma imagem](capturas/testes/02-criar-imagem-1536x960.png)

| Pergunta | Resposta |
|---|---|
| O que faço agora? | Um exemplo já escrito, que dá para apagar e trocar. Abaixo, o formato pelo nome (Quadrado, Vertical “celular, stories”, Horizontal). Um botão grande: **Criar imagem**. |
| Quanto custa? | O resumo diz **Onde: neste computador · Custo: sem cobrança · Envio: nada sai deste computador**, e a mesma informação aparece em uma linha junto ao botão. Se a pessoa trocar para a nuvem, a tela pergunta antes (“Trocar deste computador para a nuvem?”) e mostra o preço. Se for pago, o botão abre “Esta criação é paga”, com o valor estimado e “Voltar sem criar”. |
| Como volto? | O cabeçalho continua no alto. O texto fica guardado se a pessoa sair e voltar. “Restaurar padrões” desfaz os ajustes e mantém o texto. |
| Onde aparece? | Enquanto cria: “Criando neste computador…”, o tempo decorrido real e o aviso “Você pode sair desta tela: a criação continua e aparece em Minhas criações”. Nenhuma porcentagem inventada. |

**Se o modelo local não estiver pronto:** a tela continua recomendando o computador e explica o que falta (baixar o modelo,
instalar o motor, ou instalar à mão), com o tamanho do download (“É um download único de … GB”) quando o servidor informa. O download só começa depois de
confirmar. O app **nunca** troca sozinho para um modelo pago.

**O que ainda pode confundir:** a palavra “modelo” aparece em “Trocar” (o seletor). Ali ela vem sempre junto do lugar e do
custo, e o seletor só é necessário para quem quer mudar.

## 3. A imagem fica pronta

![Imagem pronta](capturas/testes/05-pronta-1536x960.png)

| Pergunta | Resposta |
|---|---|
| O que faço agora? | Três ações com texto: **Baixar**, **Criar outra** (mantém a descrição para ajustar) e **Ver em Minhas criações**. |
| Quanto custou? | A etiqueta continua dizendo “Neste computador · sem cobrança”. |
| Como volto? | “Criar outra” devolve o foco ao campo de texto. |
| Onde aparece? | “Ver em Minhas criações” abre a imagem ampliada na biblioteca. Escape fecha e o foco volta ao cartão. |

## 4. Minhas criações

![Minhas criações](capturas/testes/07-biblioteca-1536x960.png)

| Pergunta | Resposta |
|---|---|
| O que faço agora? | Cartões com a imagem, o tipo e a descrição. Clicar abre ampliado. “Baixar” fica sempre visível, sem precisar passar o mouse. |
| Quanto custa? | Nada nesta tela cria ou cobra. “Criar de novo com esta descrição” leva para a tela de criação, onde o custo aparece antes. |
| Como volto? | O cabeçalho continua presente. Abas Criações / Arquivos enviados / Vozes, com setas do teclado. |
| Onde aparece? | Aqui. Um filtro sem resultado (ex.: Vídeos) diz que as outras criações continuam ali e oferece “Limpar filtro e busca”. Biblioteca vazia oferece “Criar a primeira imagem”. |

**Diferença entre biblioteca e arquivo no computador:** “Baixar” salva uma cópia no computador; Minhas criações é a lista
dentro do app. As duas palavras são diferentes de propósito. Só uma sessão real dirá se isso basta.

## 5. Quando a pessoa sai do caminho principal

| Situação | O que acontece |
|---|---|
| Abre **Vídeo** pelo cabeçalho | Vê o formulário antigo com a etiqueta “Pago” e a linha “Onde: na nuvem, por …  · Custo: a partir de US$ … por segundo”. Ao clicar em Gerar, abre **“Esta criação é paga”**, com o valor pela duração escolhida (ex.: “para 8 s: a partir de US$ 0,35”). O foco começa em “Voltar sem criar”. |
| Tenta algo da nuvem sem conta | A janela “Conectar sua conta de nuvem” diz que a chave fica neste computador e vai só para o provedor, e oferece “Criar neste computador, sem conta”. |
| Procura algo em Ferramentas com palavras próprias (“tirar fundo”, “ampliar foto”) | A busca encontra pelo uso, não só pelo nome técnico. Sem resultado, oferece descrever o que quer ao assistente. |
| Abre um estúdio especializado (Anúncios, Shorts…) | O cabeçalho continua igual, com “Minhas criações”. O interior ainda é o antigo, e o custo aparece do jeito de cada estúdio (`fora-do-escopo.md` §1). **Este é o ponto mais fraco que sobra para iniciantes.** |
| Abre Áudio › Traduzir | “Ainda não disponível… Nada aqui é enviado nem cobrado”, com dois caminhos que existem. |

## 6. Veredito

Para o caminho pedido (**criar a primeira imagem, entender o custo, acompanhar e reencontrar**), as quatro perguntas têm
resposta visível em cada tela, sem jargão, nas três larguras testadas e com zoom de 200 %. Imagem e vídeo pedem confirmação
antes de qualquer cobrança.

O que ainda impede dizer “qualquer iniciante consegue sem ajuda”:

1. **Não houve teste com pessoas.** O roteiro está pronto em `testes.md` §5.
2. Os estúdios especializados ainda não têm a confirmação de custo comum.
3. O interior das telas antigas continua denso e com alguns termos técnicos (“Frame inicial”, “Motion Control”, “On”).
