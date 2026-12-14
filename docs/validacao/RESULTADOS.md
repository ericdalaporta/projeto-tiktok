# Validação em seis categorias (dez/2026)

Fluxo real do app: envio da foto → leitura do produto → roteiro de 15 s no modo Gratuito.
- Modelos de texto gratuitos: OpenRouter `:free` e, quando a cota diária deles acabou, a cota gratuita da API do Google.
- Nenhum vídeo, imagem ou narração externa foi gerado. Custo: R$ 0.
- Fotos CC0, com a origem registrada em `categorias.py` (`CASOS`). Nem as fotos nem os projetos entram no repositório (ficam em `data/`).

Para reproduzir:
- `python docs/validacao/categorias.py criar <pasta das fotos>` cria os projetos (usa cota gratuita).
- `python docs/validacao/categorias.py relatorio` junta tudo e aplica as regras atuais aos roteiros guardados (sem chamada externa).

## Primeira rodada: o que estava errado

| Problema | Onde |
|---|---|
| Risco "alto" em todos os produtos: a lista típica da categoria contava como se estivesse na foto. Um frasco de vidro recebia "conectores". | todas |
| Narração curta: 29 a 32 palavras, quando a meta é 36 a 49. | 3 de 5 |
| Mãos inventadas para produtos apoiados, pendurados ou vestidos. | caneca, moletom, tênis |
| "IN ENGLISH:" copiado para o movimento da cena. | 2 roteiros |
| Ir ao fogo e aguentar calor (caneca) não era apontado. | utensílios |
| Frasco conta-gotas classificado como "geral". | cosméticos |
| O limite do modelo gratuito acabou o fluxo, com mensagem clara e sem cobrança. | acessórios |

## Correções (regras gerais, nenhuma específica de um produto)

**Risco visual**
- Conta só o que está na descrição, os riscos que a IA aponta junto com a parte visível que os justifica, e as medições locais.
- A lista da categoria vale só quando não há descrição nenhuma.

**Como o produto aparece na foto**
- A leitura informa `apresentacao`: na mão, vestido, pendurado, apoiado ou isolado.
- Sem mão na foto, uma ação com mãos (pegar, girar, apontar para um ícone) vira movimento só de câmera. Isso vale também no pedido ao modelo de vídeo.

**Alegações apontadas como graves**
- benefício não informado: protege, ventila, amortece, aplicação precisa;
- compatibilidade: "usar no computador/celular";
- medida: "bom comprimento";
- material que não está nos dados: cerâmica, couro, inox…;
- uso com calor ou alimento: "bebida quente", "vai ao fogo", "livre de BPA"…

**Apoio de cada alegação nos dados**
- Agora é por ideia: "proteção contra luz" nos dados apoia "protege", mas não "aplicação bem precisa".
- Antes, qualquer palavra do mesmo grupo bastava.

**Outras**
- Categoria: plural reconhecido ("fones"); conta-gotas, pipeta, loção e tônico contam como cosméticos.
- Rótulos "IN ENGLISH:" são removidos.
- Modelo gratuito saturado (429): passa para outro gratuito, de qualquer provedor com chave, e nunca para um pago.
- O projeto agora registra o modelo que respondeu de fato.

## Segunda rodada (mesmas fotos, código novo)

| Categoria | Categoria lida | Risco (motivos) | Foto | Palavras | Alegações sem apoio (regras atuais) |
|---|---|---|---|---|---|
| Eletrônicos (fone com fio) | eletrônicos* | médio (conector, fio) | apoiado | 44 | "usar no computador", "bom comprimento" |
| Cosméticos (frasco âmbar) | cosméticos | alto (rótulo, vidro, reflexo) | isolado | 44 | "aplicação bem precisa" |
| Roupas (moletom) | roupas | alto (estampa, texto, cordões) | pendurado | 42 | — |
| Calçados (tênis) | calçados | alto (logo, no pé, tecido) | vestido | 44 | "ventila" |
| Utensílios (caneca) | utensílios | baixo | apoiado | 45 | "bebida quente" |
| Acessórios (relógio) | acessórios | alto (mecanismo, mostrador, reflexo) | isolado | 41 | — |

\* Na hora da geração, a leitura foi "geral"; com a correção do plural, passa a "eletrônicos".

## O que continua aberto

- **Ações já guardadas:** o tênis tem na cena 3 "aponta para o ícone do carrinho". Roteiros novos já trocam essa ação. Nos antigos, a troca acontece no pedido ao modelo de vídeo, como confirmado no prompt da cena 3 ("only the camera moves"), mas o texto guardado continua o mesmo.
- **Inferências da IA:** a leitura da foto ainda pode trazer como "característica" algo que ela deduziu, como "vidro âmbar para proteção contra luz". O app trata isso como dado do produto. Separar o que foi visto do que foi deduzido é o próximo passo.
- **Modelo registrado nos roteiros desta rodada:** ainda aparece o primeiro modelo da lista, porque eles foram gerados antes da correção. O registro de gastos mostra quem respondeu.
- **Abrangência:** são seis fotos, uma por categoria. Isso não mede a taxa de acerto; para medir, falta um conjunto maior com respostas esperadas.
