# Propostas de marca (provisórias)

**Cenara continua sendo o nome provisório.** As três propostas abaixo são desenhos monocromáticos (traço único, sem laranja, sem brilho de "IA", sem nota musical nem cores ciano/vermelho que lembrem o TikTok) para o dono comparar. Nada foi comprado, registrado ou reservado.

![Prancha](prancha.png)

| # | Nome | Ideia do símbolo | Arquivos |
|---|------|------------------|----------|
| 1 | **Cenara** (atual) | quadro vertical 9:16 aberto à direita (um "c" de cena) com o produto no centro | `1-cenara-assinatura.svg`, `1-cenara-icone.svg` |
| 2 | **Auvra** | quadro vertical com um sol nascendo na base: o produto "acende" na cena | `2-auvra-assinatura.svg`, `2-auvra-icone.svg` |
| 3 | **Vitrena** | uma vitrine vertical: a prateleira e o produto em destaque | `3-vitrena-assinatura.svg`, `3-vitrena-icone.svg` |

Os SVGs saem de `gerar.py` (letras desenhadas com as mesmas primitivas do logotipo atual: círculo, arco e reta; nenhuma fonte paga). Para gerar de novo: `python docs/marca/propostas/gerar.py docs/marca/propostas`.

## Verificação pública preliminar (2026-12-15)

Só consultas públicas e gratuitas: RDAP dos registros (Verisign para .com, Registro.br para .com.br, Google Registry para .app, Identity Digital para .ai) e uma busca na web pelo nome. Um domínio "registrado" pode estar parado ou à venda; "livre" significa apenas que o RDAP respondeu 404 naquele dia. **Isto não é busca de anterioridade nem parecer de marca**: antes de adotar qualquer nome é preciso pesquisar no INPI (classes 9, 35, 41 e 42) e, se for usar fora do Brasil, no USPTO/EUIPO, de preferência com um advogado de propriedade intelectual.

| Nome | .com | .com.br | .app | .ai | Busca na web |
|------|------|---------|------|-----|--------------|
| Cenara | registrado | registrado | registrado | registrado | nada igual encontrado; nomes parecidos: Cenareo (sinalização digital), Cennario (condomínios) |
| Auvra | registrado | **livre** | registrado | registrado | nada igual encontrado; parecido: AUVA (loja de cosméticos) |
| Vitrena | registrado | **livre** | **livre** | — | nada igual encontrado; parecidos: Vatrenas (B2B), Vitrea (casa inteligente), Vitrine Retail |
| Veyra | registrado | registrado | registrado | registrado | não aprofundado (todos os domínios ocupados) |
| Movra | registrado | registrado | registrado | registrado | não aprofundado (todos os domínios ocupados) |

Outros nomes consultados e descartados por terem .com e .com.br ocupados: Clipora, Cenaro, Quadra, Tomara, Nuvra, Lumera, Revelo, Ancora, Vendiva. Moveta, Fotoreel e Produra têm .com.br livre, mas soam genéricos ou parecidos com marcas existentes.

## Recomendação

Manter **Cenara** enquanto o produto estiver em teste fechado (o nome já está no aplicativo e a troca é uma linha em `frontend/src/app/brand.ts`). Se o .com.br for decisivo, **Vitrena** é a opção com mais domínios livres e o significado mais claro para quem vende (vitrine). Nenhuma das três foi validada juridicamente.
