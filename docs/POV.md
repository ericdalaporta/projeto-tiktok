# Modos de criação (A–F), POV e idioma do vídeo

O cliente escolhe um dos seis modos na primeira etapa de "Criar vídeo".
- **Definição:** `direcao.FORMATOS`.
- **Roteiro:** `criador._bloco_formato`.
- **Pedido de vídeo:** `criador.prompt_video`.
- **Mãos:** `direcao.MAOS_ENTRAM` e `direcao.SEM_MAOS_FORMATO`.
- **Preparação:** `comercial.montar_producao`.
- **Testes:** `tests/test_modos.py` (17) e `tests/test_pov.py`.

> **Nada aqui foi validado com vídeo real.** A produção usada nos testes e nas capturas é a SIMULADA (a foto em
> movimento, marcada "SIMULAÇÃO"). As diferenças entre os modos estão no roteiro, no pedido ao modelo de vídeo e nas
> regras. Se o resultado real ficou bom, só o piloto pago dirá (`docs/PILOTO.md`), e ele não foi autorizado.

## Os seis modos

| | Modo (chave) | Mãos | Roteiro | Câmera / pedido ao modelo | Preparação de imagem | Narração |
|---|---|---|---|---|---|---|
| A | **POV Unboxing** (`pov_unboxing`) | as do espectador, em primeira pessoa, entrando pela borda | abrir → revelar → detalhe → destaque; pode abrir a caixa, nunca despejar | tomada em primeira pessoa, mesmas mãos em todas as cenas | quadro POV (pipeline B) quando o plano tem o modelo de imagem pronto; a foto da embalagem entra como referência | opcional |
| B | **POV Review** (`pov_review`) | primeira pessoa | sequência de inspeção: pegar, aproximar um detalhe, mostrar acabamento e tamanho na mão; fala comenta o que se vê, sem fingir uso | primeira pessoa, aproximação lenta | quadro POV (B) quando disponível | opcional |
| C | **UGC Review** (`ugc_review`) | primeira pessoa, "a um braço de distância" | gancho em até 2 s, tom de conversa; **sem rosto, sem depoimento inventado** | celular na mão, estilo criador | quadro POV (B) quando disponível | **obrigatória** (sem narração → recusa 400) |
| D | **Cinematográfico** (`cinematico`) | **nenhuma**, nunca | revelação → macro → material → destaque | luz de estúdio, contorno (*rim light*), *dolly* lento ou macro controlado | nenhuma (sem custo de imagem) | opcional |
| E | **Demonstração** (`demonstracao`) | vistas de lado, a 45°, entrando pela borda | uma função por cena, **só as que o vendedor informou**; sem funções, não demonstra nada e avisa | tomada estável de lado, à altura da mesa | nenhuma | opcional |
| F | **Automático** (`auto`) | conforme o modo escolhido | — | — | — | opcional |

### Automático (F)

`direcao.formato_efetivo` escolhe um modo real e explica a escolha em uma frase, sem nome de modelo:
- **Cinematográfico** quando o produto é vestido ou tem risco alto para mãos (líquido, transparente, conectores):
  "Escolhemos Cinematográfico: este produto fica mais fiel sem mãos."
- **POV Unboxing** quando há foto da embalagem.
- **POV Review** nos demais casos.

### Cinematográfico (D) e custo

- O Cinematográfico **não escolhe um modelo de vídeo mais caro**.
- Usa o mesmo modelo de vídeo do plano.
- Não gera quadro preparado, por isso custa **menos** que os modos POV com quadro.

### Nomes antigos

Continuam aceitos (`direcao.LEGADO_FORMATO`):
- `pov_demonstracao` → `pov_review`;
- `vitrine` → `cinematico`.

## Política de mãos

- **POV (A, B, C):** as mãos são de propósito e são as do espectador.
  - Mesmas mãos em todas as cenas: adultas, unhas curtas, sem anel nem relógio, punho cinza-claro (`direcao.MAOS_POV`).
  - **Nunca** rosto, corpo ou outra pessoa.
  - A regra "mãos que surgem do nada" não derruba o POV: as mãos entram pela borda inferior.
  - Se a foto já tem mão, nada muda.
- **Demonstração (E):** mãos de lado, entrando pela borda.
- **Cinematográfico (D):** o pedido nunca menciona mãos; só a câmera se move.
- **Produto de risco alto:** em POV, as mãos seguram sem girar.

## Pipelines

| Pipeline | Quando | O que faz | Custo extra |
|---|---|---|---|
| **A** | POV sem modelo de quadro pronto ou aprovado | o modelo de vídeo cria as mãos direto da foto; o cliente vê o aviso "podem sair menos naturais" | nenhum |
| **B** | POV com modelo de quadro aprovado (plano: `fal-ai/flux-2/flash/edit`) | uma imagem por cena de IA com as mãos já no lugar; referências: produto (+ embalagem) e, a partir da cena 2, o quadro da cena 1 | ~US$ 0,010 por quadro com 1 referência, ~US$ 0,020 com 3 (US$ 0,005/MP) |
| **C** | pedido explícito de encadeamento | como B, mas cada cena parte do último quadro da anterior | igual a B |

- **Custo do quadro:** entra na **autorização financeira**. É reservado no razão antes da chamada
  (`financeiro`, reserva atômica) e aparece como etapa `quadro` no pedido.
- **Sem orçamento:** a imagem não é pedida.
- **Recusa do provedor:** libera a reserva.
- **Alternativa de preço fixo:** Seedream 5 Flash Edit (US$ 0,027 por imagem).
- **Estado:** nenhum dos dois foi testado de verdade e nenhum está aprovado.
- **Por plano (2026-12-15):** Essencial e Pro **não têm modelo de quadro** (`quadro_pov_modelo: ""`): com 3 quadros
  por anúncio o custo passa do teto (US$ 0,20 / 0,30). Nesses planos o POV usa o pipeline A, com o aviso honesto ao
  cliente; **o POV nunca vira, em silêncio, um vídeo só de câmera**. O POV Unboxing sem foto da embalagem é recusado
  nesses planos, com o motivo, em vez de inventar uma embalagem. O piloto testa o pipeline B
  (`planos.QUADRO_POV_PADRAO`) para medir se as mãos melhoram o bastante para justificar o custo.
- **Foto de referência:** quando o cliente envia uma foto extra de referência, ela entra como referência adicional do
  quadro POV (pipeline B) e da descrição do produto; não é usada como primeiro quadro.

## Narração, legendas e o que não roda

- **Narração desligada:**
  - nenhuma chamada de voz (ElevenLabs ou outra);
  - nenhum reconhecimento de fala (Whisper);
  - as cenas somam a duração do plano;
  - o teste troca `narrar` e `tempos_da_narracao` por funções que falham se chamadas.
- **Legendas desligadas:** nenhuma trilha de legenda é queimada (`srt` vazio).
- **Legendas independentes da narração:** sem narração, as legendas mostram o texto do roteiro no tempo das cenas.
- **Estilo das legendas:** 15 estilos em ASS/libass (fonte Poppins, OFL): Destaque amarelo, Dinâmico, Minimalista,
  Caixa preta, Palavra-chave, Palavra por palavra, Karaokê, Revelação, Editorial, Cinemático, Contorno, Texto central,
  Marca-texto, Clássico e Impacto. A prévia na tela usa a mesma fonte e as mesmas cores do arquivo ASS.
  - escolhido na criação;
  - trocar depois refaz só a montagem e não usa vídeo do plano.
- **Defeito fatal no controle de qualidade:**
  - a cena é refeita uma vez, dentro do orçamento;
  - se o vídeo não sai, **a franquia não é consumida** (o vídeo volta ao plano).

## Idioma do vídeo

O idioma do vídeo (padrão pt-BR) é separado do idioma do aplicativo (`direcao.IDIOMAS`). Ele define:
- **Roteiro:** um bloco de idioma no pedido de texto.
- **Narração:** o código de idioma vai ao pedido de voz (`ias.pedido_voz`).
- **Legendas:** o reconhecimento de fala usa a língua do vídeo.
- **Texto do post:**
  - chamada para o carrinho: "Confira no carrinho deste vídeo." / "Check it out in this video's cart." / "Míralo en
    el carrito de este video.";
  - linha de IA: "Vídeo criado com IA." / "Video made with AI." / "Video creado con IA.";
  - hashtags fixas por idioma.
- **Correções:** a correção do roteiro reconhece chamadas fora do carrinho e alegações proibidas também em inglês e
  espanhol (26 padrões).
- **Número por extenso:** só em português (`fala.preparar`).
- **Vozes:** só as que falam o idioma aparecem; uma voz incompatível é recusada pelo backend.
- **Limitação:** a pronúncia em inglês e espanhol **não foi validada** (nenhuma prévia real paga foi gerada). O
  cliente vê esse aviso no resumo, e a prévia que toca é em português.

## Limitações honestas

- A qualidade real de cada modo é desconhecida até o piloto.
- O UGC Review sem rosto depende de o modelo respeitar "no face"; o portão de qualidade não detecta rosto.
- A Demonstração não inventa funções. Sem características informadas, o vídeo mostra o produto sem demonstrar uso.
- O vídeo é sempre vertical 9:16. As opções de proporção, ambiente, som de fundo e recorte manual saíram da
  interface, e o enquadramento é automático. O backend ainda aceita `ambiente`/`audio` de chamadas antigas.
