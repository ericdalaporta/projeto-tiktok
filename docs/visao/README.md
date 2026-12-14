# Camada de visão local (gratuita, CPU)

Medições objetivas feitas no próprio computador, que somam à revisão por IA de cada cena.

- **Custo:** nenhum serviço pago. Os pesos são baixados uma vez de fontes oficiais para `DATA_DIR/modelos`, fora do git.
- **Opcional:** sem os pacotes de `requirements-visao.txt`, o app funciona exatamente como antes.
- **Comparação visual:** com o app local aberto, acesse `http://127.0.0.1:8765/api/v/visao/comparativo` (só no app local; o site devolve 404).
- **Natureza dos números:** medições técnicas. As amostras sintéticas são controladas e não provam resultado comercial.

## O que ficou e o que saiu

| Componente | Decisão | Licença (código / pesos) | Motivo medido |
|---|---|---|---|
| OpenCV | **Mantido** | Apache-2.0 | Faz alinhamento (SIFT + RANSAC), SSIM local depois de alinhar, cor Lab relativa ao cenário, nitidez relativa ao contraste e fluxo óptico DIS. É a base de todas as detecções abaixo. |
| U²-Netp (pesos do rembg) | **Mantido**, sem o pacote rembg | Apache-2.0 / Apache-2.0 | Isola só os módulos (exclui a mão). ISNet incluía dedos, levava 1,84 s contra 0,40 s e pesava 171 MB contra 4,4 MB. O pacote rembg traria scipy, scikit-image e pymatting para 15 linhas de pré-processamento. |
| Depth Anything V2 **Small** | **Mantido** como opção (desligada por padrão) | Apache-2.0 / Apache-2.0 (Base e Large são **não comerciais**) | Profundidade boa. A paralaxe só ficou aceitável com o produto como peça rígida (veja abaixo). |
| Faster-Whisper small | **Mantido** (automático quando instalado) | MIT / MIT | Melhoria perceptível na sincronia da legenda (tabela abaixo). |
| Tesseract | Instalado e medido; **não integrado** ao fluxo | Apache-2.0 | Lê texto impresso da embalagem ("Asgerd"), não lê o logotipo gravado e deu uma leitura confiante e errada ("EXD"). No Docker entra com `--build-arg VISAO=1`. |
| DINOv2-small | **Descartado** | Apache-2.0 | Nenhuma detecção única: tudo o que pegou o SSIM alinhado já pegava. Em recortes sem alinhar oscilou de 0,49 a 0,98 em casos legítimos. Custava 85 MB e cerca de 0,3 s por quadro. |
| scikit-image | **Descartado** (não instalado) | BSD-3 | SSIM e cor em Lab cabem em poucas linhas com OpenCV/numpy. O pacote traria scipy sem benefício medido. |
| Whisper base | **Descartado** | MIT | Reconheceu só 11–27% das palavras em 2 de 5 áudios. O small reconheceu 98–100%. |

**Compatibilidade com o Windows.** Este computador tem um runtime C++ antigo (msvcp140 14.29). Com ele, versões novas derrubam o processo inteiro, sem exceção que possa ser capturada:
- onnxruntime 1.22 ou mais recente;
- ctranslate2 4.9.

Por isso:
- `requirements-visao.txt` fixa as versões que funcionam no Windows: onnxruntime 1.20.1 e ctranslate2 4.5.0;
- o app testa cada um desses imports num processo à parte antes de usar (`visao.importa_sem_travar`);
- o Whisper roda sempre num processo filho.

Assim, uma falha nativa nunca derruba o servidor.

## 1. Revisão de cena: medições locais

O que é medido, nos mesmos 3 quadros que já vão para a revisão por IA (12%, 50% e 88% do clipe):

- **Alinhamento:** a foto é alinhada ao quadro por homografia (SIFT + RANSAC). Mudar de ângulo, perspectiva ou enquadramento é esperado e não conta como defeito.
- **Comparação depois de alinhar:**
  - **forma:** o trecho do produto que menos se parece com a foto (SSIM local). Só vale quando o alinhamento é confiável: pelo menos 15 pontos e 45% de acerto.
  - **cor:** ΔE de cromaticidade no produto, descontando o que mudou no cenário inteiro (luz e balanço de branco).
  - **nitidez:** relativa ao contraste, na mesma resolução efetiva da foto.
- **Movimento:** fluxo óptico DIS em todos os quadros. Aponta saltos bruscos, cortes e cintilação.
- **Perda de alinhamento:** acontece quando o produto deixa de corresponder à foto, pelos motivos abaixo. Vira "não confere" ou "não verificável": é incerteza, não condenação.
  - o produto virou demais;
  - foi encoberto;
  - mudou de forma.

**Não há nota única.** A cena guarda os sinais e as medidas. A combinação com a revisão por IA diz se as duas concordam:

| Revisão por IA | Medição local | Resultado |
|---|---|---|
| Aprovou | Sem sinais | `concordam` |
| Aprovou | Algum sinal objetivo | `divergem`. A tela pede para assistir à cena antes de usar. |
| Reprovou | Sem sinais e com alinhamento | `divergem`. Pode ser alarme falso da IA. |
| Qualquer | Só "não confere" ou "não verificável" | `incerto` |
| Indisponível | Qualquer | `so_local` |

Nada é refeito sozinho, e nenhuma geração é disparada pela revisão.

### Amostras sintéticas (`docs/visao/bancada.py`)

**Bases:**
- 3 produtos desenhados (garrafa, caixa, caneca): conjunto de **calibração**, onde os limiares foram escolhidos;
- 2 fotos reais já existentes (RAM na mão e embalagem): conjunto de **teste**, nunca usado para calibrar.

**Casos aplicados a cada base:**
- 5 mudanças **legítimas**:
  - perspectiva de 16°;
  - luz 30% mais escura e mais quente;
  - fundo trocado;
  - panorâmica;
  - tremor de mão.
- 7 **defeitos**:
  - borrão;
  - deformação localizada;
  - mudança de cor;
  - letreiro embaralhado;
  - salto brusco;
  - peça apagada;
  - objeto (dedo) surgindo.

Os clipes têm 480×854, 24 fps, H.264, como os da Magic Hour.

| Conjunto | Defeitos detectados | Tipo certo | Falsos positivos |
|---|---|---|---|
| Calibração | 20/21 | 20/21 | 0/15 |
| Teste (fotos reais) | 14/14 | 13/14 | 1/10 |

- **Falso positivo do teste:** a embalagem é de plástico **transparente**. Trocar o fundo muda o que se vê através dela.
- **Erros de tipo e defeitos perdidos:**
  - O borrão forte na RAM apareceu como "não confere": ficou tão borrado que nem alinhou.
  - A troca de texto na garrafa não foi detectada: o rótulo concentra os pontos e o alinhamento enfraqueceu.

**Tempo:** cerca de 0,8 s por clipe de 3 s. Nos 3 clipes reais, 4,3 s no total, incluindo 1,0 s para preparar a foto, que é reaproveitada entre as cenas. Pico de memória: 453 MB.

### Casos reais conhecidos (vídeo aprovado a20b1c74, mesma foto)

| Cena | Revisão por IA (Gemma :free) | Medição local | Resultado |
|---|---|---|---|
| 1 | 8/10, problemas leves | Nada fora do normal | concordam |
| 2 (borda dos contatos deformada) | 8/10, "leve distorção nos contatos" | Aos 88%, o produto deixa de corresponder à foto. Nesse quadro aparece a fileira de contatos em "pente". | incerto: confira |
| 3 (dedo inesperado) | 8/10, aprovado | Forma no trecho de baixo à direita (SSIM local 0,22), onde está o dedo sobre o módulo | divergem: confira |

**O que isso indica:** com a mesma nota 8/10 da IA nas três cenas, a medição separou a cena limpa das duas cenas com defeito real. São só 3 clipes de um único produto. Isso não estima taxa de acerto em produção.

**Redução possível de regerações:** a medição não evita gastar a primeira geração. O que ela pode evitar é aprovar uma cena ruim, ou refazer uma boa por um alarme falso da IA. Medir quantas regerações isso poupa exige uso real com mais produtos.

## 2. Leitura de texto (Tesseract 5.4, UB Mannheim)

Implementado em `visao.ler_textos` e `visao.confere_marca`:

- **Preparação:** recorta pela segmentação, aumenta o contraste (CLAHE), amplia até cerca de 1400 px, lê nas 4 rotações e com as cores invertidas.
- **Confiança:**
  - só aceita palavras com confiança de pelo menos 75;
  - entre 30 e 75, a palavra fica em "duvidosos";
  - sem leitura firme, o estado é "inconclusivo".

**Medição real nesta máquina.** Cada leitura levou 5–10 s, com 8 passadas.

| Imagem | Resultado |
|---|---|
| Embalagem (texto impresso) | "Asgerd", confiança 85. Confirma a marca (semelhança 0,83). |
| Foto na mão (logotipo gravado, estilizado e de cabeça para baixo) | Inconclusivo. Só candidatos duvidosos ("ASS", "BaD"...). |
| Recorte vertical nítido do logotipo | **"EXD" com confiança 83: leitura firme e errada** |
| Quadro-base 720p | Inconclusivo |
| 9 quadros dos 3 clipes Magic Hour (480p) | Todos inconclusivos. Candidatos duvidosos como "ASebsv" e "ASGsy". |

**Conclusão:** para o logotipo gravado da Asgard, o Tesseract não resolve o problema da Gemma ("A66A"/"ASGRAV"). Ele lê bem texto impresso de embalagem, mas também produz leitura confiante e errada.

**Decisões:**
- `confere_marca` só **confirma** a marca, nunca afirma que ela mudou: `confere` vale True ou None.
- O OCR **não foi ligado** à revisão nem à análise. Um benefício concreto só apareceu em texto impresso, com uma única amostra. Fica disponível para quando houver mais produtos com embalagem impressa para medir.

## 3. Legenda: tempo de cada palavra (Faster-Whisper small)

**Verdade conhecida:** a voz pt-BR do Windows (SAPI) informa o instante exato de cada palavra que sintetiza. Foram usados 3 roteiros (RAM de 15 s, sérum, caneca), com 111 palavras no total. Os roteiros "aprovado" e "tênis" foram descartados porque o SAPI lê números e siglas como várias palavras. Script: `docs/visao/legendas.py`.

| Método | Mediana | p90 | Média | Palavras com erro ≤ 150 ms |
|---|---|---|---|---|
| Atual (proporção de letras dentro das pausas) | 226 ms | 506 ms | 273 ms | 35/111 |
| **Whisper small** | **47 ms** | **142 ms** | **69 ms** | **102/111** |

**Narrações reais do Gemini (sem verdade conhecida):**
- **Narração de ~15 s:** 98% das palavras reconhecidas. Mediana de 115 ms de diferença para o método atual.
- **Narração aprovada de 10,1 s:** 100% reconhecidas. Palavras dentro de um silêncio detectado, que é erro certo: 3 no método atual e 1 com o Whisper.

**Como entra no app:**
- **Quando roda:** na montagem, uma vez por narração. O resultado fica guardado; leva cerca de 8–11 s e o processo filho chega a 732 MB.
- **Texto da legenda:** é sempre o do roteiro. Só o tempo vem do reconhecimento.
- **Reserva:** abaixo de 85% de palavras reconhecidas, ou em qualquer falha, volta o método de sempre.
- **Vídeo aprovado:** a legenda já montada não muda. A nova sincronia só vale numa nova montagem.

**Para desligar:** `VISAO_LEGENDAS=0`.

## 4. Foto em movimento com profundidade (Depth Anything V2 Small)

- **Primeira versão:** profundidade por pixel. **Entortava a borda reta dos contatos dourados**, justamente o defeito que a revisão procura.
- **Versão final:** o produto (máscara U²-Netp, com uma margem) anda como uma **peça rígida**, com uma profundidade só. Só o entorno (mão e fundo) se desloca em relação a ele. Nos recortes ampliados, as bordas dos módulos e dos contatos ficaram retas.
- **Custo:** 6–8 s para 3,5 s de vídeo em 1080×1920, contra 1,3 s do zoom. Pico de 672 MB.
- **Status:** opção **desligada por padrão** em Configurações ("Cenas de foto com profundidade"). Com ela desligada, a assinatura da montagem não muda e vídeos antigos não ficam "desatualizados". A escolha é estética e fica com o dono, depois de comparar na página.
- **Limites:**
  - cenas com vários objetos soltos em profundidades diferentes podem esticar o fundo;
  - produtos transparentes mostram o fundo deslocando por dentro.

## 5. Versões anteriores das cenas

Ao refazer uma cena, o clipe anterior e o parecer dele ficam guardados, até 3 por cena. São só os endereços, e a limpeza do site respeita esses arquivos.

Na tela de ajuste, a seção "Versões anteriores desta cena" permite:
- assistir a cada versão;
- clicar em "Usar esta versão", que troca de volta **sem gerar e sem cobrar**. A rota é `POST /api/v/videos/{id}/cenas/{cena}/restaurar`.

## 6. Proteções de gasto

- **Saldo da Magic Hour:** se a consulta falhar, a geração é **recusada** (503 "Nada foi enviado nem cobrado"). Antes, a geração seguia e deixava a Magic Hour recusar. Há um teste novo, `tests/test_visao.py::SaldoExterno`.
- **Nenhuma chamada paga nesta etapa:** sem gerações de vídeo ou imagem e sem OpenRouter ou Gemini. Saldo Magic Hour conferido: **186 créditos**, sem mudança.

## 7. Experimento A/B da cena 2 (preparado, **não executado**)

**Objetivo:** comparar o clipe atual da cena 2 do vídeo aprovado com uma nova geração.

| Item | Valor |
|---|---|
| Vídeo | `a20b1c741ce7412dabdfa9999390ed4e` |
| Cena | 2, id `928aad9682` |
| Clipe atual (A) | `4e544bc4…` |
| Nova geração (B) | Motor criativo atual: prompt por família, câmera e continuidade |
| Avaliação de B | Revisão nova: IA + medição local |
| Custo confirmado pelo plano do app | 1 cena × 4 s × 24 = **96 créditos Magic Hour**, US$ 0 |
| Saldo depois | 186 → 90 |

O app pede confirmação antes de enviar.

**Passos, quando autorizado:**
1. Abra o vídeo e, na cena 2, clique em "Refazer esta cena". Confira os 96 créditos e confirme.
2. O app confere o saldo; se não conseguir, recusa. Então gera B e revisa B automaticamente.
3. Compare B com A em "Versões anteriores desta cena". Use os mesmos 3 quadros, a nota da IA, os sinais locais e o resultado (`concordam`, `divergem` ou `incerto`).
4. Se B não for melhor, use "Usar esta versão" em A, sem custo.

**Sugestão antes de gastar:** o movimento atual da cena 2 pede para girar os módulos "para mostrar a fileira de contatos". Foi exatamente aí que a borda deformou. Um movimento que mantenha a face com o logotipo voltada para a câmera tende a arriscar menos.

## Como reproduzir

```
pip install -r requirements-visao.txt
python docs/visao/bancada.py                 # amostras sintéticas e medição (data/visao-bancada)
python docs/visao/legendas.py --modelo small # legendas: SAPI (verdade) e narrações reais
python docs/visao/pagina.py                  # página de comparação
python -m unittest discover -s tests
```

**Variáveis:**

| Variável | Efeito |
|---|---|
| `VISAO_DESLIGADA=1` | Desliga tudo. |
| `VISAO_BAIXAR=0` | Não baixa pesos. |
| `VISAO_LEGENDAS=0` | Legenda pelo método antigo. |
| `VISAO_PARALELO` | Operações pesadas simultâneas (padrão 1). |
| `VISAO_MODELOS` | Pasta dos pesos. |

## Limitações

- **Amostras sintéticas:** são simplificações. Defeitos reais de IA são mais sutis e variados; por exemplo, uma letra trocada ("Asgard" → "A66A") em 480p provavelmente não altera o SSIM o bastante.
- **Produto e clipes reais:** um só produto real, com 2 fotos, e 3 clipes reais. Os limiares podem precisar de ajuste com mais categorias: tecido, vidro, líquidos, produtos sem textura.
- **Alinhamento:** depende de textura no produto. Produtos lisos e de cor única alinham mal e caem em "não verificável".
- **Embalagens transparentes:** geram falso positivo quando o fundo muda.
- **Tesseract:** não lê logotipos gravados ou estilizados e pode errar com confiança alta. Só serve para confirmar, nunca para acusar.
- **Verdade das legendas:** a voz do Windows não é a do Gemini. A melhoria medida é de sincronia; não substitui ouvir o vídeo.
- **CPU:** tudo roda em CPU. Na primeira vez, o download dos pesos leva cerca de 560 MB (Whisper small 464 MB, profundidade 95 MB, segmentação 4,4 MB).
