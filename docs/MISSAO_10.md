# Missão 10: experiência do produto, descoberta, planejamento de publicação e prontidão para o piloto

Gasto real autorizado: **R$ 0,00**. Nada de inferência paga, publicação real, pagamento real ou serviço novo.

## Registro de progresso

| Checkpoint | Estado | Commit |
|---|---|---|
| A. Investigação e plano | feito (plano aprovado) | — |
| B. Meus vídeos em duas abas | feito | `ede6b97` |
| C. Publicações = planejamento | feito | `5c1f873` |
| D. Sem carrinho, CTA contextual, compartilhar robusto | feito | `a86b73a` |
| E. Produtos em alta + importar por link | feito | (este) |
| F. Visual + G. finanças | pendente | |
| Revisão, testes, docs, push | pendente | |

Linha de base (HEAD `4ce1959`, antes de qualquer mudança): backend 488 OK, tsc OK, vitest 64/64, e2e 17/17.

## B. Meus vídeos: "Vídeos" e "Rascunhos"

- Duas abas com contagem. Cada aba mostra uma lista só; rascunho nunca aparece empilhado sobre os vídeos.
- A aba, a busca, o modo, a situação ou a etapa e a ordem ficam na URL (`?aba=rascunhos&q=&modo=&estado=&etapa=&ordem=`):
  recarregar ou voltar mantém tudo.
- A busca ignora acentos. A ordem pode ser "mais recentes", "mais antigos" ou "nome (A–Z)".
- **Rascunhos**: cartão 9:16 com a foto (ou o exemplo do modo), o nome, o modo, a etapa ("Etapa 2 de 3", com barra) e a
  data de edição. "Continuar edição" é a ação principal (o cartão inteiro). O menu de três pontos tem Continuar,
  Renomear, Duplicar e Excluir (com confirmação).
- Renomear (`PATCH /api/c/rascunhos/{id}` com `{titulo}`) muda só o nome do rascunho: o nome do produto que vai para o
  vídeo não muda, e o salvamento automático da criação não apaga o título.
- Duplicar (`POST /api/c/rascunhos/{id}/duplicar`) cria uma cópia independente ("… (cópia)", id novo). Respeita o
  limite de 50 por cliente e o dono.
- **Vídeos**: "Duplicar" agora cria um rascunho **guardado** com as mesmas escolhas e abre a criação nele
  (`/criar?rascunho=<id>`). Antes, a cópia só existia na navegação e se perdia.
- Sair da criação e guardar, indo para Meus vídeos, abre direto a aba Rascunhos.
- Nada disso usa a franquia, reserva gasto ou chama provedor (testado: `tests/test_missao10.py`, `library.test.tsx`).

## C. Publicações: um espaço de planejamento

- Um plano de publicação é uma coisa só, separada do rascunho e do vídeo: tabela `planos_publicacao` em
  `publicacao.db` (`planejamento.py`). Não precisa de conta do TikTok conectada, não mexe na franquia nem no razão.
- Dois caminhos, um modelo:
  - **A**, pela página do vídeo: "Planejar publicação" (ou o menu do cartão em Meus vídeos);
  - **B**, por Publicações: escolher um dia no calendário, "Planejar neste dia", escolher um vídeo pronto.
- O editor do plano (tela cheia no celular) tem: vídeo (só vídeos prontos, com troca), data e hora no fuso do cliente
  (o fuso aparece), "Descrição da publicação" com contador (até 2.200), hashtags (3 a 6), "Restaurar texto sugerido",
  Copiar (honesto), Salvar e Cancelar, e avisa antes de descartar alterações.
- Cada plano guarda a própria cópia do texto. A sugestão vem do roteiro do vídeo; a página do vídeo mostra só a
  sugestão, com Copiar e o atalho para planejar. Não há mais dois editores do mesmo texto.
- Estados, com o nome que o cliente vê:

  | Estado | Rótulo | Como chega lá |
  |---|---|---|
  | `planejado` | Planejado | ao criar ou reagendar |
  | `pronto` | Pronto para compartilhar | **derivado**: a hora chegou. Hora passada ≠ publicado; nada é enviado |
  | `aguardando_tiktok` | Aguardando finalização no TikTok | o cliente diz "Enviei ao TikTok" |
  | `informado` | Publicação informada por você | o cliente diz "Publiquei" |
  | `confirmado` | Publicado — confirmado pelo TikTok | reservado: nenhuma rota chega aqui sem verificação real (testado) |
  | `falhou` | Falhou | o cliente diz "Não deu certo" |
  | `cancelado` | Cancelado | cancelar, ou o vídeo foi excluído |

- Idempotência por `chave` (o mesmo pedido repetido devolve o mesmo plano). Um índice único parcial impede dois planos
  ativos do mesmo vídeo no mesmo minuto; o mesmo vídeo pode ir em outra data, e um dia pode ter vários planos.
- Data e hora: o cliente escolhe no fuso dele; o servidor guarda em UTC, recusa o passado e mais de um ano à frente.
  O calendário agrupa pelo dia local do navegador (`lib/plans.ts`, testado).
- Excluir um vídeo cancela os planos ativos dele ("O vídeo foi excluído."), e a confirmação de exclusão diz quantos
  serão cancelados. A listagem também conserta órfãos de dados antigos.
- Calendário: miniatura, hora e nome de cada plano; vários por dia com "+N"; no celular, pontos e o painel do dia
  abaixo. `?mes=&dia=&plano=` na URL.
- Pessoa real no vídeo: planejar e compartilhar à mão continuam permitidos, com aviso; os caminhos automáticos
  (envio de rascunho e Direct Post, ambos simulados) continuam bloqueados (403). A Cenara não diz que impede a postagem
  manual do arquivo baixado.
- A publicação automática simulada (contas de demonstração, agendar, publicar) continua existindo, recolhida em
  "Publicação automática — simulação", com o rótulo de simulação.
- Compartilhar (parte da fase D, feita junto): "Copiado" só aparece quando a cópia funcionou; se o navegador recusar,
  surge um campo com o texto selecionado para copiar à mão. O compartilhamento do arquivo confere a resposta (HTTP,
  tipo `video/*`, tamanho), diz "link expirado" para 401/403/404/410, ignora o cancelamento, oferece "Compartilhar
  agora" quando o navegador perdeu o toque durante o download e não dispara duas vezes com clique duplo. Os passos
  lembram de conferir a conta do TikTok e de ligar o rótulo de conteúdo gerado por IA da plataforma (a linha no texto
  não substitui o rótulo).
- O cartão "Produto vinculado — Indisponível" e o passo "vincule o produto" saíram das telas do cliente.

Verificação deste checkpoint: backend 503 OK, `tsc -b` limpo, vitest 83/83, build OK, e2e cliente 18/18 (passos 11,
12 e 12b cobrem os dois caminhos, o calendário e o estado "Aguardando finalização no TikTok").

## D. Sem carrinho laranja, fechamento da narração e compartilhar honesto

- **Telas do cliente**: nenhum texto depende do carrinho da TikTok Shop, nos três idiomas (teste
  `copy.test.ts` varre todas as chaves). A única exceção é o aviso dos vídeos que já citam o carrinho.
- **Pedido do roteiro** (`criador.prompt_roteiro`, todos os modos e idiomas): sai "anúncios que vendem no TikTok Shop" e
  "tocar no carrinho"; entra o bloco FECHAMENTO. Ele pede um fechamento que combine com o produto e o formato, ou
  nenhum, descrito por caminhos (retomar o detalhe marcante, pergunta para os comentários, convite para salvar, só o
  produto em destaque), sem frase pronta. Proíbe carrinho, cesta, loja, link, bio, perfil, direct, WhatsApp e mensagem
  privada em qualquer idioma. No cinematográfico, fechamento curto ou nenhum.
- **Sem chamada pronta**: `direcao.IDIOMAS` não tem mais a frase do carrinho, e `direcao.CHAMADA` saiu. As hashtags
  fixas deixaram de incluir `#tiktokshop` (ficam `#achadinhos`, `#tiktokfinds`, `#hallazgos`; a Moda também).
- **Conferência** (`direcao.chamada_proibida`): um detector só, em pt, en e es, que pega a forma de chamada ("toque no
  carrinho", "carrinho laranja", "link na bio", "DM me", "agrégalo al carrito", "No carrinho" sozinho). Produto que é
  carrinho ou cesta ("carrinho de bebê", "cesta de palha", "shopping cart") não conta. O achado é o tipo `chamada`,
  grave, e nenhum dado do produto o torna aceitável.
- **Correção local** (sem nova chamada paga): a frase da chamada **sai** e nada entra no lugar. O texto na tela com
  chamada é apagado. Se a cena ficaria sem fala, fica o nome do produto.
- **Descrição do post**: o mesmo detector, mais qualquer "link" (a descrição do TikTok não tem link clicável).
  "Carrinho de bebê dobrável." continua no texto.
- **Roteiro simulado** (demonstração local): o fim agora é uma pergunta para os comentários, sem carrinho.
- **Vídeos que já existem não são refeitos.** Se a fala ou o texto na tela convida para carrinho, link ou mensagem, o
  painel de compartilhar avisa que, sem produto vinculado no TikTok, o convite fica sem destino, e que a Cenara não
  escreve mais essa chamada. Não sugere refazer nem cobra nada. O mesmo aviso aparece para o texto que o próprio
  cliente digitou na Moda.
- O e2e prova a correção de ponta a ponta: o roteiro da IA falsa termina em "Confira no carrinho deste vídeo." e
  "No carrinho"; o vídeo pronto não tem "carrinho" na página nem o aviso.

Verificação: backend 511 OK, `tsc -b` limpo, vitest 87/87, build OK, e2e cliente 18/18.

## E. Produtos em alta e importar pelo link

**Fontes de dados** (`docs/FONTES_PRODUTOS.md`, com links das fontes oficiais): TikTok Shop Affiliate API, TikTok
Research API, Shopee Afiliados, Mercado Livre, Amazon PA-API/Creators API, Awin, Lomadee, FastMoss/Kalodata, raspagem
e dados do próprio cliente. Nenhuma fonte gratuita, com direito de exibir a foto e sem conta, credencial ou contrato do
fundador, pode ser ligada hoje. **Nenhuma foi ativada.** As decisões do fundador estão no fim do documento.

**Demonstração honesta** (`radar.py`):
- Saíram da API e das telas as métricas inventadas (comissão, avaliação, índice de vendas, tendência) e as ordens que
  dependiam delas. Ficam: nome, categoria, preço marcado "preço de exemplo", fonte "Demonstração" e atualização
  "dados de exemplo".
- Cada produto tem uma **ilustração desenhada pelo próprio código** (PNG 720×960, Python puro, sem dependência e sem
  direito de terceiro), com o selo "Ilustração". Não há foto de loja copiada.
- Cliente real (não simulado) não vê a demonstração: a página explica o motivo e oferece o link ou a foto.

**Passar o produto para a criação** (`POST /api/c/radar/{id}/foto`, `features/radar/start.ts`):
- "Criar vídeo" copia a ilustração para os envios do cliente (mesmo armazenamento, dono registrado, limite "envio",
  conferida por `criador.conferir_midia`) e abre a criação com nome, preço, categoria, descrição, modo sugerido e foto.
- A foto é um envio comum: dá para trocar ou remover. A criação avisa "Foto de demonstração — troque pela foto real do
  seu produto". Se a cópia falhar, a criação abre sem foto, com aviso.
- O rascunho guarda `origem`, `origem_nome` e `foto_demo` (`rascunhos.TEXTOS`); esses campos não vão para o pedido.

**Importar pelo link** (`POST /api/c/importar`, `importar.py` + `buscador.py`, só biblioteca padrão):
- Lê **uma** página pedida pelo cliente: JSON-LD `Product`/`ProductGroup` (inclusive em `@graph`, `mainEntity` e
  `itemListElement`), OpenGraph/`product:price` e `<title>`. Um link direto para a foto também serve.
- Respeita o `robots.txt` (agente "CenaraImport"). Link do TikTok ou da TikTok Shop é recusado com explicação, sem
  promessa de extração e sem navegador automatizado.
- Só preenche campos editáveis. O texto é tratado como **dado não confiável**: entidades decodificadas, tags, URLs,
  caracteres de controle e bidi removidos, frases que tentam comandar a IA removidas (`direcao.sem_instrucoes`), tamanho
  limitado. No roteiro ele entra como o texto que o cliente digita: entre os marcadores `<<<DADOS DO PRODUTO>>>`.
- A foto passa pela mesma conferência do envio (tipo pelos bytes, decodificação com ffprobe/ffmpeg, dimensões) e
  entra nos envios do cliente. Foto quebrada vira aviso, sem registro de envio.
- Limite próprio "importar" em `limites.py`. Não reserva gasto, não usa a franquia, não chama provedor.

**Segurança do buscador** (`buscador.py`):
- https na porta 443, sem usuário/senha na URL, sem IP literal, sem espaço ou caractere de controle, até 2048
  caracteres, host IDNA, domínios internos (`.local`, `.internal`, `.lan`, …) recusados.
- Todo IP resolvido precisa ser público: recusa loopback, privado, link-local (inclui 169.254.169.254), multicast,
  reservado, não especificado, `::ffff:127.0.0.1`, Teredo, 6to4 e NAT64 com IPv4 interno.
- **IP fixado**: cada host é resolvido uma vez por sessão e a conexão vai para esse IP, com SNI e certificado
  conferidos contra o nome (`ssl` padrão, `CERT_REQUIRED`). Isso fecha o DNS rebinding.
- Redirecionamentos manuais (até 3), cada salto conferido de novo. Prazo total de 15 s conferido a cada bloco.
- Limite de tamanho lido aos poucos (página 1,5 MB, foto 10 MB), limite separado para bytes comprimidos e
  descomprimidos (bomba gzip), só `identity`, `gzip` e `deflate`.
- Sem cookies, sem cabeçalho de autorização, User-Agent próprio. Nenhuma credencial da aplicação sai.
- Os testes trocam o transporte e um guarda falha se algum socket real for aberto.

**Telas** (`RadarPage.tsx`, `Discover.tsx`, `CreatePage.tsx`): o título é "Produtos em alta". Cartões 9:16 com a
ilustração, nome, preço de exemplo, categoria, "Fonte: Demonstração · dados de exemplo" e "Criar vídeo"; busca,
categorias e ordem (nome, menor e maior preço); cartão "Importar pelo link" no topo, com erro legível. O início mostra
três sugestões com foto e um atalho para importar.

**Testes**: `tests/test_missao10.py` (buscador: URLs recusadas, endereços, rebinding, IP fixado com SNI,
redirecionamentos, tamanho, bomba gzip, tipo, prazo, certificado, robots, sem cookies; metadados maliciosos;
importar de ponta a ponta com isolamento e razão intacto; radar sem métricas, ilustração, foto trocável, cliente real),
`tests/test_descoberta.py` atualizado ao contrato novo, `discover.test.tsx` (6), `unit.test.ts` e o passo 12c do e2e
(sem métrica, ilustração carregada, link do TikTok e endereço interno recusados sem rede, foto de demonstração na
criação, nenhum pedido gerado).

Verificação: backend 532 OK, `tsc -b` limpo, vitest 89/89, build OK, e2e cliente 19/19. Vídeo de referência intacto.
