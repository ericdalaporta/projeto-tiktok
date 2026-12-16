# Missão 10: experiência do produto, descoberta, planejamento de publicação e prontidão para o piloto

Gasto real autorizado: **R$ 0,00**. Nada de inferência paga, publicação real, pagamento real ou serviço novo.

## Registro de progresso

| Checkpoint | Estado | Commit |
|---|---|---|
| A. Investigação e plano | feito (plano aprovado) | — |
| B. Meus vídeos em duas abas | feito | (este) |
| C. Publicações = planejamento | pendente | |
| D. Sem carrinho, CTA contextual, compartilhar robusto | pendente | |
| E. Produtos em alta + importar por link | pendente | |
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
