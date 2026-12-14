# Continuação do desenvolvimento (checkpoint)

Base da sessão: `eb2cdcf` (app-simples). Vídeo aprovado de referência:
`data/files/d3b119ea55a84f8e933c46e6f8195a26.mp4` (sha256 `46703db4…44e3`, conferido depois de cada demonstração;
não alterar nem apagar). Orçamento externo da sessão: R$ 0. Magic Hour: cerca de 186 créditos, não usados.

## Checklist

- [x] P0 estado do repositório e linha de base (72 testes, controles e montagem verificados)
- [x] P1 direção criativa (`direcao.py`): 13 categorias, entendimento verificado × inferido, 10 estruturas de gancho,
      conferência determinística do roteiro (números sem apoio, alegações, gancho genérico/longo, repetição,
      duração) e correção automática segura (nunca mexe no gancho)
- [x] P2 risco visual do produto → câmeras permitidas, ações evitadas e instruções de preservação no prompt;
      foto em pé (EXIF), avaliação da foto (nitidez, luz, tamanho), animação local automática
      (zoom / profundidade / plano de detalhe da própria foto), sempre com volta ao zoom comprovado
- [x] P3 veredito em quatro conclusões, correção concreta por problema, versões com "Usar esta versão" grátis,
      refazer com correções só depois de mostrar o custo
- [x] P4 edição local sem custo: 5 estilos de legenda (o padrão continua idêntico), volumes, animação, gancho,
      textos, duração, "usar a foto nesta cena", montagem local (`POST /montar`), montagens anteriores guardadas
- [x] P5 seis passos (Produto, Roteiro, Narração, Cenas, Ajustes, Publicar), progresso real por cena, erros em
      português (`erros.py`), produção interrompida explicada, sem conexão explicada
- [x] P7 custos: créditos da conta do provedor aparecem em toda estimativa (antes o modo Gratuito dizia
      "sem custo" e usaria ~288 créditos Magic Hour num vídeo de 15 s); cada linha do diálogo diz de onde sai o
      custo; estimado × informado continua no relatório de créditos; profundidade/recorte guardados por foto
- [x] P8 montagem local idempotente (nada mudou → não refaz), no máximo 2 montagens ao mesmo tempo
      (`MAX_MONTAGENS_SIMULTANEAS`), limpeza de temporários antigos do app ao iniciar, configuração gravada de
      forma atômica (os projetos já eram)
- [x] Demonstrações locais comparativas (`docs/demos/comparar.py`)
- [x] Regressão: 128 testes, `verificar_controles` (0 pontos a rever), `verificar_montagem` (10,6 s, 1080×1920)

## Demonstrações (locais, sem custo)

Com o app aberto em `http://127.0.0.1:8765`: `/api/v/visao/comparativo/demos.html`. Gere de novo com
`python docs/demos/comparar.py a20b1c741ce7412dabdfa9999390ed4e` (cria cópias "[Demonstração · …]" do projeto aprovado; apaga só as cópias anteriores).

- A: vídeo aprovado original (inalterado)
- B: montagem atual do app (animação automática)
- C: alternativa fiel: cena 2 com a foto real em plano de detalhe + legenda com palavra-chave
- D: só o estilo de legenda "moderna dinâmica"

Nenhuma delas tem vídeo de IA novo: todas reaproveitam os clipes já pagos e a mesma narração.

## Bloqueios e decisões

- Sem `FAL_KEY` neste computador: os modos Econômico, Equilibrado e Premium ficam sem narração; o modo Gratuito
  (Gemini TTS + Magic Hour, licença só para uso pessoal) é o que funciona aqui.
- Não há `gh` nem Node no computador. Os resultados do CI foram lidos na API pública do GitHub. O teste de
  interface usa o pacote Playwright (Python, Apache-2.0) num ambiente isolado de desenvolvimento, com o Edge do
  sistema; não é dependência do app.
- Rejeitados antes e não repetidos: DINOv2, scikit-image, ISNet, Whisper Base, Tesseract para logotipo estilizado.
- PySceneDetect, RapidFuzz e rastreamento do OpenCV não foram adotados nem medidos nesta sessão: a detecção de
  corte/salto atual e o `difflib` já atendem os casos existentes. Avaliar só diante de um caso concreto que falhe.

## Próximo experimento (preparado, NÃO executado; precisa de autorização do dono)

Objetivo: saber se a correção "forma" (rotação mínima, bordas e contatos retos) elimina a deformação da cena 2 da
memória RAM.

1. Abrir o projeto aprovado (`a20b1c741ce7412dabdfa9999390ed4e`), cena 2 → "Por quê" → marcar só
   "Reduzir a rotação e manter as bordas originais visíveis" → "Refazer com estas correções".
2. O diálogo deve mostrar cerca de 96 créditos Magic Hour (MiniMax H3, 4 s × 24) e R$ 0,00 no app. Só confirmar
   com autorização explícita; o saldo (~186) cobre uma tentativa.
3. O clipe atual continua guardado como versão anterior; voltar para ele é grátis.
4. Comparar na tela de versões: veredito, sinais locais (forma, salto, cor) e a folha de quadros.
5. Alternativa sem custo já disponível: "Usar a foto do produto nesta cena" (demonstração C).

## Como verificar

```
python -m unittest discover -s tests          # com o ffmpeg no PATH
python docs/auditoria/verificar_controles.py
python docs/auditoria/verificar_montagem.py FOTO VOZ ROTEIRO PASTA_NOVA --clipe C1 --clipe C2
<venv com playwright>/python docs/ui/navegar.py http://127.0.0.1:8765 <id do vídeo>   # só leitura
```
