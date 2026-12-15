# Mídia de exemplo dos modos de criação

Os cartões dos sete modos (Criar vídeo → etapa 1, e a Visão geral) mostram um vídeo curto **de banco de imagens**,
com o selo **"Exemplo ilustrativo"** sempre visível. **Nenhum deles foi feito pelo produto** e nenhum é apresentado
como resultado do produto. Servem só para mostrar o *tipo* de cena de cada modo até o piloto real produzir exemplos
próprios (com produto e autorização de uso).

## Origem e licença (conferidas uma a uma em 2026-12-15)

Todos vêm do **Mixkit** (Envato), sob a **Mixkit Free License** (stock video): uso comercial e não comercial
permitido, sem atribuição obrigatória; não é permitido redistribuir os arquivos soltos como banco de imagens nem
usá-los em marca registrada. Itens marcados no Mixkit como **Restricted License** foram descartados (46336, 45160 e
20766 estavam entre os candidatos e saíram por isso; na Moda, o 49382 — mulher posando diante do espelho — também
saiu por ser Restricted License).

| Modo | Arquivo | Item Mixkit | Página |
|---|---|---|---|
| Automático | `frontend/public/exemplos/auto.mp4` | 50524 — garrafa de refrigerante retrô sendo aberta | https://mixkit.co/free-stock-video/a-glass-bottle-of-soda-being-opened-with-a-retro-50524/ |
| POV Unboxing | `pov_unboxing.mp4` | 51649 — caixinha de joia preta abrindo | https://mixkit.co/free-stock-video/a-small-black-jewelry-container-opens-revealing-a-beautiful-engament-51649/ |
| POV Review | `pov_review.mp4` | 382 — pessoa abrindo um batom rosa | https://mixkit.co/free-stock-video/a-person-opens-a-pink-lipstick-382/ |
| UGC Review | `ugc_review.mp4` | 39909 — mulher pegando um pote pequeno de maquiagem | https://mixkit.co/free-stock-video/woman-taking-a-small-jar-with-makeup-39909/ |
| Demonstração | `demonstracao.mp4` | 99899 — rapaz coloca fones de ouvido | https://mixkit.co/free-stock-video/a-young-man-fits-his-sleek-modern-headphones-and-starts-99899/ |
| Cinematográfico | `cinematico.mp4` | 44070 — relógio elegante em close | https://mixkit.co/free-stock-video/close-up-view-of-a-elegant-watch-44070/ |
| Moda | `moda.mp4` | 805 — mulher mostrando um vestido curto estampado num provador (conferido em 2026-12-15, Missão 7) | https://mixkit.co/free-stock-video/woman-modeling-a-short-black-dress-805/ |

Licença: https://mixkit.co/license/#videoFree

## O que foi alterado

- recorte central para 9:16 e redução para 360×640, 30 qps;
- corte de 4,5 a 5 s; **sem áudio**; H.264 com `+faststart` (75–190 KB por vídeo);
- Moda: do segundo 1 ao 6 do original 1280×720, recorte central 9:16 (150 KB, pôster 25 KB). O vídeo mostra uma
  pessoa real de banco de imagens, **não** a pessoa fictícia que a Moda cria; o selo "Exemplo ilustrativo" e a nota
  da galeria continuam valendo;
- pôster JPG do primeiro segundo (9–18 KB), mostrado antes de o vídeo carregar.

Nenhum logotipo de terceiros foi acrescentado e nenhuma demonstração de concorrente foi baixada.

## Comportamento na tela

- de início só o pôster JPG (`loading="lazy"`); o vídeo (`preload="none"`) só é baixado na primeira vez que o
  cartão vai tocar;
- mudo, toca no passar do mouse ou no foco do teclado; **um por vez** (`playExclusive` pausa o anterior);
- no toque (celular), toca o cartão selecionado;
- com `prefers-reduced-motion`, nada toca sozinho (no celular e no painel de prévia); no computador, só toca no
  passar do mouse, que é um gesto da pessoa.

## Para trocar por exemplos próprios

Depois do piloto, os exemplos devem vir de anúncios gerados pelo próprio produto, com foto de produto que o dono
possa usar comercialmente. Basta substituir os arquivos com o mesmo nome (`<modo>.mp4` e `<modo>.jpg`) e trocar o
selo para "Feito com a Cenara" só quando o vídeo for de fato gerado por ela.
