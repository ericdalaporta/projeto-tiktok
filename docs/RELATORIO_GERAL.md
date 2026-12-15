# Relatório geral — Cenara (refinamento de produto e prontidão comercial)

**Data:** 15/12/2026 · **Branch:** `app-simples` · **Base:** `73753d3` · **Gasto real nesta missão: R$ 0,00**

Este relatório é autocontido: descreve o que existe, o que foi medido, o que é só estimativa e o que falta. Onde não
houve medição real, está escrito **NÃO VALIDADO**. Nenhum número de qualidade de vídeo vem de geração paga: nenhuma foi
feita.

---

## 1. Resumo executivo

- **O produto está pronto para um piloto fechado, não para clientes pagantes.** A área do cliente (React) foi refeita
  no padrão visual pedido: monocromática, criação em três etapas com rascunho persistente, seis modos com exemplos
  licenciados e rotulados, 23 vozes com filtros, 15 estilos de legenda que o FFmpeg grava de verdade, biblioteca com
  menu de ações, configurações com plano e preferências.
- **Nada de qualidade de vídeo foi validado.** Nenhum modelo de vídeo e nenhuma voz foram testados com geração real;
  todos os vídeos vistos nas telas são simulados ou de banco de imagens rotulado.
- **Planos:** o **Pro** fica perto da meta (R$ 1,11–1,29 contra R$ 1,14); o **Essencial** fica acima (R$ 0,78–0,90
  contra R$ 0,75); o **Premium** não fecha (R$ 6,27 contra R$ 2,00) e está "em validação", não assinável.
- **Piloto redesenhado e travado:** US$ 2,22 previstos (teto US$ 2,78 ≈ R$ 15,55), exige recarga mínima de US$ 10 que
  o fundador relatou. **Não executado.**
- **Credencial:** `FAL_KEY` **não está** no `.env`; a chave do fal exposta numa conversa anterior deve ser **revogada e
  trocada** antes de qualquer piloto.
- **Testes:** 373 testes de backend, 37 de frontend e 16 passos de ponta a ponta passam; capturas em 5 tamanhos ×
  claro/escuro sem rolagem lateral nem elementos sem nome.

---

## 2. Situação de cada requisito

Legenda: **IV** = implementado e validado (teste automático ou medição) · **IN** = implementado, não validado
empiricamente (sem geração real ou sem usuário real) · **P** = parcial · **S** = simulado · **B** = bloqueado ·
**N** = não implementado · **D** = descartado com justificativa.

| # | Requisito | Situação | Evidência / observação |
|---|---|---|---|
| 1 | Visual monocromático Apple/Linear, sem laranja | IV | `globals.css`; capturas; teste `Paleta` procura as cores antigas no app e no laboratório |
| 2 | Tema claro/escuro grafite/sistema | IV | Configurações → Aparência; E2E passo 14 |
| 3 | Sem créditos de IA, provedor, modelo ou custo para o cliente | IV | teste da API e varredura do JS compilado (palavras proibidas, incl. mischief/runware/pruna) |
| 4 | Navegação Visão geral / Criar / Meus vídeos / Publicações / Configurações | IV | `AppShell.tsx`; vitest shell |
| 5 | Painel compacto do plano na barra lateral | IV | "23 de 30"; vitest |
| 6 | Sem item "Planos" no menu; plano em Configurações | IV | redirecionamentos `/meu-plano`, `/minha-conta`; E2E passo 13 |
| 7 | Criação em 3 etapas com painel de prévia/resumo | IV | `CreatePage.tsx`; vitest create (8) |
| 8 | Rascunho persiste entre etapas e ao recarregar | IV | `draft.ts`; E2E passo 4 |
| 9 | Nenhum modo pré-selecionado | IV | E2E passo 3 |
| 10 | Nenhuma prévia de vídeo pronto antes de existir | IV | painel mostra exemplo rotulado ou a foto |
| 11 | Sem seletor de proporção/resolução/ambiente/música/modelo/recorte | IV | ausentes da UI; teste |
| 12 | Seis modos com mídia licenciada rotulada | IV | `docs/MIDIA_EXEMPLOS.md` (licença conferida item a item) |
| 13 | Carregamento sob demanda, mudo, um por vez, toque | IV | `ModeGallery`, `playExclusive`; vitest |
| 14 | Foto do produto obrigatória; embalagem/referência/nome/detalhes opcionais | IV | backend recusa sem foto; vitest |
| 15 | Arrastar, colar, trocar; sem recorte | IV | `UploadZone` |
| 16 | Importar produto por link do TikTok Shop | D | sem API pública para terceiros; raspagem violaria termos (ver seção 8) |
| 17 | 30–50 vozes | P | **23 reais** (21 ElevenLabs + 2 dev); não inventamos entradas |
| 18 | Busca, filtros, categorias, favoritas, recentes, forma de onda, uma por vez | IV | `VoiceLibrary`; vitest |
| 19 | Prévias de teste nunca apresentadas como reais | IV | selo "Prévia de teste" |
| 20 | Narração desligada = nenhuma chamada de voz | IV | teste troca as funções por falhas |
| 21 | ~15 estilos de legenda com prévia, em FFmpeg | IV | 15 estilos ASS; teste de montagem; prévia com a mesma fonte |
| 22 | Legendas independentes da narração | IV | sem narração, a frase da cena vai à tela |
| 23 | Meus vídeos: grade, busca, um filtro, menu de três pontos | IV | vitest video |
| 24 | Vídeo que falhou nunca toca | IV | vitest |
| 25 | Rascunhos, duplicar sem inferência | IV | rota `duplicar`; teste backend |
| 26 | Preferências criativas | IV | Configurações; teste backend |
| 27 | Histórico de versões | IN | lista de versões na página do vídeo; versões reais só com regravação |
| 28 | Notificações | IV | sino + avisos Sonner nas transições |
| 29 | Biblioteca de produtos | IV | produtos salvos na etapa 1 |
| 30 | Avaliação/feedback (sem dizer que treina) | IV | estrelas + problemas; laboratório agrega por modo/modelo |
| 31 | Lote (vários produtos) | N | investigado: exige fila por cliente e reserva múltipla; adiado |
| 32 | Inteligência criativa | P | regras por modo, alertas de risco do produto e "Automático" explicam a escolha; sem aprendizado com dados reais |
| 33 | Edição não destrutiva | P | texto do post e estilo de legenda remontam sem gastar; regravar falas usa 1 vídeo |
| 34 | Planos Essencial/Pro/Premium com preços e franquias | IV | `planos.py`; testes |
| 35 | Metas de custo por anúncio | IN | simulador determinístico; Essencial e Premium **fora** da meta |
| 36 | Premium "pendente de validação" se inviável | IV | desabilitado na UI; backend recusa |
| 37 | Exportação 1080×1920; nunca chamar 720p ampliado de 1080p nativo; sem 480p | IV | `registro.nativo`; textos revisados |
| 38 | Simulador determinístico 3 cenários | IV | `simulador.proposta()`; laboratório |
| 39 | fal principal, Runware complementar, preços conferidos | IV | `registro.py`, `providers/runware_verificado.json` |
| 40 | Nenhum modelo não validado em produção de cliente | IV | produção real exige "testado" + "aprovado" (8 etapas) |
| 41 | POV nunca vira só câmera em silêncio | IV | pipeline A com aviso; recusa com motivo |
| 42 | Portões de qualidade: determinístico × incerto | IV | `FATAL` bloqueia; `ALERTA` só registra |
| 43 | Pesquisa de realce (Real-ESRGAN etc.) medida em vídeo autorizado | P | 4 variantes FFmpeg medidas; IA de realce só documentada (seção 4) |
| 44 | TikTok: fundações, elegibilidade Brasil, calendário, postagem real desligada | P / S | calendário IV; publicação **simulada**; Brasil pesquisado |
| 45 | Prontidão de provedores (estados separados) | IV | laboratório: 6 estados por provedor |
| 46 | Piloto redesenhado com orçamento itemizado | IN | `piloto.py`; não executado (B: gasto R$ 0) |
| 47 | Marca: Cenara provisória + 3 propostas SVG + verificação pública | IV | `docs/marca/propostas/` |
| 48 | Capturas desktop/celular, claro/escuro | IV | `docs/ui/capturas/missao6/` |
| 49 | Testes Windows e Docker | IV | local (Windows) e CI do commit `7a220a3`: Docker e Windows com sucesso |
| 50 | Pagamentos, checkout, Pix, deploy público | D | proibidos nesta missão |

---

## 3. Visual e experiência: antes e depois

**Antes** (missão 5, `docs/ui/capturas/missao5/`): acento laranja, quatro etapas, ilustrações SVG no lugar de vídeo,
plano no menu, cartões de modo altos. **Depois** (`docs/ui/capturas/missao6/`): grafite, três etapas, painel lateral,
exemplos reais rotulados, plano em Configurações.

| Antes (missão 5) | Depois (missão 6) |
|---|---|
| ![](ui/capturas/missao5/criar-1-modos_1440x900_light.jpg) | ![](ui/capturas/missao6/criar-1-produto-modo_1440x900_light.jpg) |
| ![](ui/capturas/missao5/inicio_1440x900_light.jpg) | ![](ui/capturas/missao6/inicio_1440x900_light.jpg) |
| ![](ui/capturas/missao5/meus-videos_1920x1080_light.jpg) | ![](ui/capturas/missao6/meus-videos_1920x1080_light.jpg) |

Personalização (escuro) e celular:

![Personalização, escuro](ui/capturas/missao6/criar-2-personalizacao_1920x1080_dark.jpg)

| Celular — produto e modo | Celular — vídeo pronto | Celular — configurações (escuro) |
|---|---|---|
| ![](ui/capturas/missao6/criar-1-produto-modo_390x844_light.jpg) | ![](ui/capturas/missao6/anuncio-pronto_390x844_light.jpg) | ![](ui/capturas/missao6/configuracoes_390x844_dark.jpg) |

Laboratório (proposta dos planos):

![Laboratório — simulador](ui/capturas/missao6/lab-comercial_1440x900.jpg)

**Verificação automática das capturas** (`docs/ui/capturas.py`, 5 tamanhos × 2 temas, 14 telas do cliente + 10 abas do
laboratório): nenhuma rolagem lateral, nenhum controle sem nome, nenhuma imagem sem `alt`, nenhum campo sem rótulo.
Alvos de toque abaixo de 40 px restantes: só o link "pular para o conteúdo" (invisível até o foco) e o `<select>`
oculto do Radix; os interruptores medem 32×18 no desenho, com área de toque ampliada a 40 px por pseudo-elemento.

---

## 4. Arquitetura e dependências

![Arquitetura](relatorio/arquitetura.svg)

![Fluxo de criação](relatorio/fluxo_criacao.svg)

![Controle financeiro](relatorio/portao_financeiro.svg)

**Frontend em uso** (`frontend/package.json`, versões exatas): react/react-dom 19.3.1, react-router 8.5.4,
@tanstack/react-query 5.108.7, radix-ui 1.8.4, tailwind 4.3.5, motion 15.0.2, lucide-react 1.91.0, i18next 27.2.12 +
react-i18next 18.0.3, @fontsource-variable/inter 5.3.2, **sonner 2.0.8** (novo, MIT), **media-chrome 4.19.5** (novo,
MIT), class-variance-authority, clsx, tailwind-merge, tw-animate-css.

**Avaliadas e não adotadas:** Embla/Swiper, wavesurfer.js, react-dropzone, Lottie, date-fns/dayjs (o que fazem já é
coberto por CSS, Web Audio ou `Intl` em poucas linhas).

**Candidata a remoção:** `motion` (53 KB gzip) é usada em só 3 arquivos; dá para trocar por transições CSS.

**Backend:** FastAPI, uvicorn, httpx, python-multipart, numpy, opencv-python-headless, faster-whisper (+ ctranslate2,
onnxruntime). FFmpeg + libass para a montagem. Nada novo nesta missão.

**Tamanho do pacote:** primeira visita ≈ 300 KB gzip; a página do vídeo (com o player) é um pedaço separado de 47 KB.

---

## 5. Avaliação dos provedores e modelos

Preços públicos conferidos em 14–15/12/2026 (fal: API pública de preços; Runware: JSON de esquema da documentação,
`providers/runware_verificado.json`). **Nenhum modelo foi testado de verdade; nenhum está aprovado.**

| Modelo | Provedor | Nativo | Preço | US$/s | Plano | Estado |
|---|---|---|---|---|---|---|
| LongCat Video Distilled 720p | fal | 720p | US$ 0,01/s (30 qps) | 0,0100 | Essencial, Pro | preço conferido; não testado |
| Mischief 1 (720p) | fal | 720p | US$ 0,01/s | 0,0100 | Essencial, Pro | preço conferido; não testado |
| LTX 2.3 Fast (1080p) | fal | 1080p | US$ 0,06/s | 0,0600 | Premium (candidato) | não testado |
| Pruna P-Video (1080p) | Runware | 1080p | US$ 0,04/s | 0,0400 | Premium (candidato) | não testado; exige conta Runware com compra |
| Wan 2.6 Flash (1080p, sem áudio) | Runware | 1080p | US$ 0,0375/s | 0,0375 | Premium (candidato) | não testado |
| Pruna P-Video (1080p rascunho) | Runware | **não nativo** | US$ 0,01/s | 0,0100 | — | prévia em resolução menor: **não** pode ser vendido como 1080p |
| Hailuo 2.3 Fast (1080p) | Runware | 1080p | US$ 0,055/s | 0,0550 | — | caro para a meta |
| Pruna P-Video (720p) | Runware | 720p | US$ 0,02/s | 0,0200 | — | o dobro do LongCat 720p |
| LongCat 480p / Mischief 480p | fal | 480p | US$ 0,005/s | 0,0050 | — | 480p saiu dos planos |
| Wan 2.2 Turbo, Hailuo 02 Fast, LTX 2.3 Distilled, Wan 2.6 Flash 720p, Kling 2.5/4.0, MiniMax H3 | fal | 480–720p | 0,017–0,094/s | — | — | mais caros que o par escolhido |

**Quadro POV:** FLUX.2 Flash Edit (fal, US$ 0,005/MP ≈ US$ 0,02 por quadro com 3 referências) e Seedream 5 Flash Edit
(US$ 0,027/imagem). **Voz:** ElevenLabs pelo fal (Eleven v4 Turbo no Essencial/Pro, Eleven v4 no Premium).
**Texto:** só modelos gratuitos (OpenRouter `:free`, Gemini na cota gratuita).

**Prontidão (laboratório, 6 estados):**

| Provedor | Implementado | Configurado | Autenticado | Com saldo | Testado | Aprovado |
|---|---|---|---|---|---|---|
| fal.ai | sim | **não** (`FAL_KEY` ausente) | não | não | não | não |
| Runware | sim (cliente HTTP) | sim (chave no `.env`) | não verificado nesta missão | não (só bônus; vídeo exige compra) | não | não |

---

## 6. Lógica criativa (os pedidos de verdade)

O roteiro é pedido a um modelo de texto gratuito com um bloco de regras por modo (`criador._bloco_formato`). Trechos
literais:

- **POV (comum):** "Primeira pessoa: quem assiste é quem segura. Só as mãos e os antebraços aparecem, vistos dos olhos
  de quem filma. Nenhum rosto, nenhum apresentador… Ninguém diz que comprou, recebeu, que 'acabou de chegar' ou que já
  usa: a fala descreve o que se vê agora."
- **POV Unboxing sem foto da embalagem:** "uma caixa de papelão simples e lisa, SEM marca, texto ou logotipo; nunca
  invente a embalagem oficial, brindes ou acessórios."
- **UGC Review:** "Nenhum rosto nem apresentador na tela: a mão de quem grava segura o produto perto da lente… Sem
  depoimento."
- **Cinematográfico:** "Nenhuma mão nem pessoa. O produto fica onde está; a câmera se move devagar e com controle."
- **Demonstração:** "Cada cena demonstra UMA função que está nos dados… nenhuma função fora dos dados."

O pedido ao modelo de vídeo (`criador.prompt_video`) termina com regras físicas, por exemplo: *"Hands look natural:
five fingers each, realistic knuckles and nails, a stable grip that matches the product's size and weight; fingers
never pass through the product or the package. One continuous handheld take…, no cuts, nothing appears or
disappears."* e *"No on-screen text, captions, watermark or added logos; nobody speaks."*

O quadro POV (`criador.prompt_quadro_pov`): *"Image 1 is the exact product… Keep the product identical to image 1:
same shape, proportions, colors, materials, logo and printed text; never redraw it."*

**Portões de qualidade:** o **defeito fatal** (determinístico, FFmpeg) recusa clipe preto, liso, congelado ou curto e
refaz uma vez dentro do orçamento; os **alertas incertos** (cintilação, desfoque) nunca bloqueiam — vão para a revisão
no laboratório. **Eficácia real: NÃO VALIDADA** (limiares calibrados só em clipes sintéticos e nos poucos reais
guardados).

**Realce local (medido nesta missão, sem gasto):** o anúncio aprovado (1080×1920, lido sem alterar; sha256 conferido
antes e depois) e um padrão sintético foram reduzidos a 720×1280 e ampliados de volta com quatro filtros FFmpeg
(`docs/pesquisa/realce_ffmpeg_2026-12-15.json`):

| Variante | SSIM (anúncio) | PSNR dB | Nitidez (Laplaciano; ref. 188,8) | Tempo (10,6 s de vídeo) |
|---|---|---|---|---|
| bicúbica (atual) | 0,9444 | 28,21 | 67,4 | 14,6 s |
| lanczos | 0,9442 | 28,21 | 72,5 | 14,1 s |
| lanczos + unsharp | 0,9404 | 28,04 | 118,5 | 17,3 s |
| hqdn3d + lanczos + unsharp | 0,9430 | 28,07 | 116,5 | 17,9 s |

Leitura: lanczos ≈ bicúbica na fidelidade; o *unsharp* deixa a imagem mais nítida a olho (Laplaciano +75%) com perda
pequena de SSIM e aumento da diferença entre quadros (pode realçar ruído). **A montagem não foi alterada**: escolher
exige comparação a olho num anúncio real gerado em 720p (está no piloto). Real-ESRGAN (BSD-3), RealBasicVSR (licença a conferir no repositório antes de usar)
e RIFE (MIT) **não foram instalados** (pesados, exigem GPU para tempo aceitável); ficam como opção depois do piloto.

---

## 7. Viabilidade financeira

Cenários (simulador determinístico; preços de tabela; **nenhum custo medido**):

| Plano | Preço | Vídeos | Meta | Otimista | Realista | Pessimista | Margem de IA (franquia cheia) |
|---|---|---|---|---|---|---|---|
| Essencial | R$ 59,90 | 30 | R$ 0,75 | R$ 0,78 | R$ 0,90 | R$ 2,25 | 61% / 55% / −13% |
| Pro | R$ 99,90 | 40 | R$ 1,14 | **R$ 1,11** | R$ 1,29 | R$ 2,89 | 56% / 48% / −16% |
| Premium | R$ 199,90 | 60 | R$ 2,00 | R$ 6,27 | R$ 7,34 | R$ 13,27 | −88% / −120% / −298% |

Premissas: otimista = refação 15%, R$ 5,20/US$; realista = refação 30%, R$ 5,40; pessimista = refação 60%, R$ 5,90,
+25% no provedor, quadro POV em todas as cenas. Sensibilidade completa em `docs/COMERCIAL.md` (seção 0).

Conclusões: o Essencial só cumpre R$ 0,75 com refação ≤ 10% e câmbio de R$ 5,20; o Pro cumpre no otimista e fica
3–13% acima no realista; o Premium como desenhado (60 vídeos de 20 s em 1080p nativo) dá prejuízo em qualquer
cenário — está **"em validação"** e não é assinável.

---

## 8. TikTok

- **Publicação:** só **simulação** (conectar, agendar, cancelar, publicar — E2E passo 12). Publicação real desligada.
- **Brasil:** a Content Posting API não restringe por país, mas cliente **não auditado só publica em conta privada**
  (`SELF_ONLY`) e no máximo 5 usuários/24 h; é preciso revisão do app, escopo `video.publish` e auditoria. Vender no
  TikTok Shop Brasil: fontes divergem (maioria: só CNPJ). Detalhes e fontes em `docs/TIKTOK_INTEGRACAO.md`.
- **Calendário:** novo, mensal, com as publicações (simuladas) do banco local.
- **Importação por link:** não implementada de propósito (sem API pública para terceiros; raspagem proibida).

---

## 9. Testes

| Conjunto | Comando | Resultado |
|---|---|---|
| Backend (unittest) | `export PATH="$PWD/.venv/tss-auditoria-746d8dd:$PATH"; .venv/Scripts/python.exe -m unittest discover -s tests` | **373 testes, OK** (281 s) |
| Frontend (tipos) | `cd frontend && npx tsc -b` | sem erros |
| Frontend (vitest) | `cd frontend && npx vitest run` | **37 de 37** (4 arquivos) |
| Build | `cd frontend && npm run build` | OK (→ `web/painel`) |
| Ponta a ponta | `<venv playwright>/python tests/e2e/cliente.py .venv/Scripts/python.exe 8798` | **16 de 16**; nenhuma requisição para fora do computador. Uma execução simultânea à suíte do backend teve 10 de 16: a produção simulada falhou sob a máquina sobrecarregada (passos 9–13 e 15 dependem dela); repetida sozinha, 16 de 16 |
| Capturas + acessibilidade | `<venv playwright>/python docs/ui/capturas.py .venv/Scripts/python.exe 8791 <pasta> . 1920x1080,1440x900,1366x768,390x844,360x800 light,dark tela` | 14 telas × 10 combinações + 10 abas do laboratório |
| Docker | `.github/workflows/docker.yml` (CI) | **sucesso** no commit `7a220a3` (não há Docker neste computador) |
| Windows | `.github/workflows/windows.yml` (CI) + execução local acima | local OK; **sucesso** na CI do commit `7a220a3` |

Testes ajustados nesta missão (expectativas antigas, não enfraquecidas): modo obrigatório, 23 vozes com categorias,
voz neutra, piloto novo, POV sem quadro no Essencial (com teste que liga o quadro e confere a reserva), avaliação em
`estrelas`, rota `/configuracoes`.

---

## 10. Dívida técnica (da mais grave para a menor)

1. **Nenhum modelo de vídeo nem voz validado com geração real** — o produto não tem evidência de qualidade.
2. **Chave do fal exposta** numa conversa anterior — revogar antes de qualquer uso.
3. **Premium economicamente inviável** como desenhado.
4. **Essencial acima da meta** de custo no cenário realista.
5. **Sem contas reais, autenticação e pagamentos** (sessão anônima + cliente simulado).
6. **`criador.py` com 3.548 linhas** — difícil de manter; dividir em roteiro / cenas / montagem / QC.
7. **Vozes:** 23 (meta 30–50) e nenhuma prévia real gerada (as prévias tocadas são de teste, rotuladas).
8. **Exemplos dos modos são de banco de imagens** — trocar por anúncios próprios depois do piloto.
9. **Rascunho, favoritas e recentes só no navegador** (`localStorage`) — não sincronizam entre aparelhos.
10. **`motion` pesa 53 KB gzip** para pouco uso.
11. **Lote não implementado.**
12. **Docker só testado na CI** (não há Docker neste computador).
13. **Produção simulada sensível a máquina sobrecarregada:** com a suíte do backend rodando ao mesmo tempo, um
    pedido simulado falhou no teste de ponta a ponta. Investigar o limite de tempo da montagem antes do piloto.

---

## 11. Plano exato do piloto (não executado)

1. Revogar a chave exposta; criar nova chave só com inferência; colocar `FAL_KEY` no `.env`.
2. Recarga mínima informada pelo fundador: **US$ 10 (≈ R$ 55,89)**; sem cartão salvo, sem recarga automática.
3. Laboratório → Prontidão dos provedores: "Conferir chave" e "Ler saldo" (gratuitos).
4. Teto mensal de gasto real = US$ 2,80; `PILOTO_AUTORIZADO=1`.
5. Foto real de produto **com embalagem**, de uso comercial liberado.
6. 8 prévias de voz (US$ 0,026) → ouvir → aprovar só as naturais.
7. **Fase 1 (US$ 1,66):** 4 modos × 2 modelos 720p (LongCat, Mischief), 10 s; 3 narrações; 2 quadros POV.
8. Avaliar com a rubrica de `docs/PILOTO.md`; medir custo real no razão; "Simular com o medido".
9. **Fase 2 (US$ 0,56, só se um 720p passar):** 1 clipe LTX 2.3 Fast 1080p (fal) e 1 Pruna 1080p (Runware — exige
   compra separada de US$ 5 na Runware; sem ela, só o LTX, US$ 0,36).
10. Comparar a ampliação local (seção 6) a olho no anúncio 720p real.
11. Ao final: `PILOTO_AUTORIZADO` vazio, teto 0.

**Total previsto US$ 2,2248; teto com 25% de folga US$ 2,7809 ≈ R$ 15,55** (cotação 5,40 + IOF 3,5%).

---

## 12. Notas (0–10)

| Dimensão | Nota | Base |
|---|---|---|
| Interface visual | 8 | autoavaliação contra a referência + capturas; **sem teste com usuários** |
| Usabilidade | NÃO VALIDADO | nenhum usuário real testou |
| Acessibilidade técnica | 7 | verificações automáticas; sem leitor de tela real |
| Qualidade do vídeo gerado | NÃO VALIDADO | nenhuma geração paga |
| Fidelidade do produto | NÃO VALIDADO | idem |
| Naturalidade das vozes | NÃO VALIDADO | nenhuma prévia real |
| Controles financeiros | 8 | reserva atômica, autorização por chamada, testes |
| Viabilidade Essencial / Pro / Premium | 5 / 6 / 2 | simulador, sem custo medido |
| Segurança de credenciais | 6 | chaves só no `.env`; chave exposta ainda não revogada |
| Prontidão de publicação TikTok | 2 | só simulação; sem app auditado |
| Testes automatizados | 8 | 373 + 37 + 16 |
| Documentação | 8 | este relatório + docs por área |
| Prontidão para cliente pagante | 2 | sem qualidade validada, pagamentos ou contas |

---

## 13. Próximos passos

1. Revogar a chave exposta e decidir o piloto (seção 11).
2. Piloto fase 1 → aprovar (ou não) LongCat/Mischief por modo; medir refação e custo real.
3. Rever metas do Essencial e desenho do Premium com números medidos.
4. Gerar e aprovar prévias reais de voz; ampliar a biblioteca só com vozes reais.
5. Trocar os exemplos de banco por anúncios próprios.
6. Teste de usabilidade com 3–5 vendedores reais.
7. Contas reais (login), depois pagamento (fora desta missão), depois app TikTok auditado.
8. Dividir `criador.py`; avaliar remover `motion`.

---

## 14. Como reproduzir

Variáveis de ambiente (só nomes; valores ficam no `.env`, ignorado pelo git): `FAL_KEY`, `RUNWARE_API_KEY`,
`RUNWARE_BONUS_USD`, `RUNWARE_SEM_RECARGA`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `WAVESPEED_API_KEY`,
`MAGIC_HOUR_API_KEY`, `PILOTO_AUTORIZADO`, `MAX_CENAS_SIMULTANEAS`, `ADMIN_TOKEN`, `TSS_WEB`, `VITE_BRAND_NAME`.

```
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
.venv/Scripts/python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
# área do cliente: http://127.0.0.1:8765/   laboratório: http://127.0.0.1:8765/laboratorio
```

Diagramas: `python docs/relatorio/diagramas.py docs/relatorio`. Marca: `python docs/marca/propostas/gerar.py
docs/marca/propostas`. Realce: `python docs/pesquisa/realce_medir.py <ref.mp4> <sintetico.mp4> <pasta>`.

---

## 15. Decisões GO / NO-GO

| Decisão | Veredito | Condição |
|---|---|---|
| Refinamento do frontend | **GO** | concluído; seguir com teste de usuários |
| Piloto pago | **GO condicional** | só depois de revogar a chave exposta, criar `FAL_KEY` nova e o fundador autorizar a recarga de US$ 10 (uso ≈ R$ 15,55) |
| Planos | **NO-GO para venda** | Essencial/Pro só em teste fechado até o piloto medir custo; Premium em validação |
| Pagamentos reais | **NO-GO** | fora do escopo; exige contas, termos e provedor de pagamento |
| Lançamento público | **NO-GO** | sem qualidade validada, contas, termos e app TikTok auditado |
| Clientes pagantes | **NO-GO** | idem |
