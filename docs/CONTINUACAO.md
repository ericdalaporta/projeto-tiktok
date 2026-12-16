# Continuação do desenvolvimento (checkpoint)

**Missão atual:** Missão 10 — experiência do produto, descoberta, planejamento de publicação e prontidão para o
piloto.
- Branch `app-simples`. Ponto de recuperação antes dela: `4ce1959`.
- **Registro completo:** `docs/MISSAO_10.md` (o que mudou em cada fase, com os commits). Fontes de produtos:
  `docs/FONTES_PRODUTOS.md`. Finanças do piloto: `docs/FINANCAS_PILOTO.md`. TikTok: `docs/TIKTOK_INTEGRACAO.md`.
- **Operação:** `docs/OPERACAO.md`.

**Abrir o app:** `powershell -ExecutionPolicy Bypass -File .\iniciar.ps1` (`-Reiniciar` depois de atualizar o código).

**Orçamento:** R$ 0 autorizado e R$ 0 gasto. Nenhuma inferência paga, nenhuma prévia de voz paga, nenhuma cobrança
real, nenhuma conta real conectada, nada publicado, nenhuma fonte de produtos contratada.
- Vídeo de referência conferido (sha256 `46703db4…44e3`), inalterado.
- A chave do fal exposta antes **ainda precisa ser revogada** antes de qualquer uso real.

**Testes locais (Missão 10):**
- backend 537 OK (com ffmpeg no PATH); frontend 91/91; `tsc` e build limpos;
- ponta a ponta da área do cliente 19/19; prévia 12/12;
- capturas em 1366×768, 1440×900, 1920×1080 e 390×844, claro e escuro (208 páginas): sem rolagem lateral e sem erro
  de JavaScript. Seleção em `docs/ui/capturas/missao10/`.

## Checklist da Missão 10

- [x] **B.** Meus vídeos em duas abas (Vídeos, Rascunhos), filtros na URL, rascunho renomear e duplicar (`ede6b97`).
- [x] **C.** Publicações = planejamento: planos com texto próprio, calendário, dois caminhos para planejar, estados
  honestos ("confirmado" nunca vem do cliente), excluir vídeo cancela os planos (`5c1f873`).
- [x] **D.** Sem carrinho laranja nas telas, na narração e no post; fechamento por produto; compartilhar e copiar
  que só dizem "feito" quando deu certo; aviso para vídeos antigos (`a86b73a`).
- [x] **E.** Produtos em alta: fontes avaliadas com evidência (nenhuma ativada), demonstração sem métrica inventada,
  ilustração própria trocável, importar pelo link com buscador seguro (`3be238e`).
- [x] **F.** Acabamento visual revisado nas capturas (`32ce5d3`).
- [x] **G.** Conciliação financeira sem mudar valores (`32ce5d3`).
- [x] Revisão independente, documentação, push, CI e reinício (ver `docs/MISSAO_10.md`).

## Próximos passos (decisões do fundador)

1. Revogar a chave exposta do fal. Bloqueia qualquer gasto real.
2. Piloto: câmbio (6% recomendado), teto mensal (US$ 2,80 ou 4,12), orçamento, Lara e Léo, meta do Essencial
   (`docs/FINANCAS_PILOTO.md` §7).
3. Produtos em alta de verdade: decidir se cadastra a Cenara como afiliada na Shopee ou publisher na Awin (as duas
   candidatas), com leitura jurídica dos termos brasileiros (`docs/FONTES_PRODUTOS.md`).
4. TikTok for Developers: app com empresa real, domínio, Login Kit e `video.upload`, e a revisão (`docs/MISSAO_9.md` §4).
5. Testar o fluxo completo como cliente: descobrir ou importar → criar → Meus vídeos → planejar → compartilhar.

## Histórico: Missão 9 (`48d1bc8`, `4ce1959`)

### Checklist da Missão 9

- [x] **P0:**
  - Moda exige "quem veste", na tela e na API; a API direta sem escolha é recusada antes de reservar;
  - o MP4 final é conferido antes de ficar "pronto".
- [x] **P1:**
  - "O que criar agora" só com produtos;
  - vozes pelo contêiner, sem rolagem lateral, com 10 principais e "Todas as vozes";
  - legendas compactas (6 + "Ver todos"); fotos adicionais com largura certa;
  - área de toque das chaves maior no celular.
- [x] **P2:**
  - descrição sem promessa de carrinho, 3 a 6 hashtags e "Restaurar texto sugerido";
  - painel "Levar para o TikTok" (compartilhar, baixar, copiar, passo a passo);
  - `envio_tiktok.py` (rascunho, capacidades, estados; real desligado);
  - pessoa real bloqueada na publicação pela Cenara.
- [x] **P3:** pesquisa e documentação em `docs/MISSAO_9.md`, mais a cópia da mídia.
- [x] **P4:** testes, capturas, documentação, commits, push e CI.

### Próximos passos da Missão 9 (registrados na época)

1. Revogar a chave exposta do fal e decidir o piloto: recomendado o orçamento Equilibrado, etapa por etapa
   (`docs/MISSAO_9.md` §9).
2. Decidir se a narração continua chamando para o carrinho; a descrição do post já não promete.
3. Confirmar no app do TikTok os requisitos de afiliado com CPF (fontes só de terceiros).
4. Criar o app no TikTok for Developers (empresa real, domínio, Login Kit, `video.upload`) e passar na revisão.
5. Partner Center: confirmar a Affiliate Creator API no Brasil e a regra de duração de vídeo com produto.

## Histórico: Missão 8


- [x] **Visual:** camadas de superfície, sombras, hierarquia de botões, modais elevados com fundo desfocado. Barra lateral intacta.
- [x] **Criação:**
  - sem linha do tempo, só o título da etapa;
  - sem seletor de produto antigo e sem colar imagem;
  - "Exemplo" no lugar do parágrafo de clipes ilustrativos.
- [x] **Prévia do celular:** toca de verdade.
  - Causa: a prévia estava na fila "uma mídia por vez", e passar o mouse num cartão a congelava.
  - Agora também aparece no celular.
  - Playwright `tests/e2e/previa.py`: 12/12.
- [x] **Rascunhos:**
  - sair pergunta "Salvar sua criação?";
  - rascunhos ficam no servidor, por cliente, e aparecem em Meus vídeos;
  - não usam a franquia;
  - cópia local separada por conta;
  - aviso nativo ao fechar a aba.
- [x] **Visão geral:**
  - números do mês rotulados como demonstração;
  - "O que criar agora", com produtos do radar e modos ainda não usados;
  - sem "Projetos recentes", sem duração recomendada e sem rótulo de confiança.
- [x] **Demonstração:**
  - Essencial a R$ 79,99, com 30 vídeos de 10 s em 720p nativo (arquivo 1080×1920 ampliado);
  - períodos simulados antigos de 60 alinhados na partida, sem apagar nada;
  - Premium 1080p nativo continua indisponível.
- [x] **Inicialização no Windows:** `iniciar.ps1`.
- [x] **Limite de requisições:** `limites.py`, por cliente e por endereço, configurável; nunca lê `X-Forwarded-For`.
- [x] **Operação:** registros sem segredos, cópia de segurança com conferência e checklist do sandbox Asaas (`docs/OPERACAO.md`).
- [x] **Segurança:** `/api/c/conta` não expõe mais o id da sessão (o cookie httponly).
- [ ] **Piloto Equilibrado:** preservado (15 anúncios, 4 Moda; R$ 10,79 esperado, teto R$ 22,99, depósito US$ 10). Não executado.

### Configurações: proposta de categorias (não implementada)

Hoje há cinco blocos: Plano, Preferências criativas, Aparência, Idioma e Conta. A proposta organiza em três grupos, com navegação lateral dentro da página no computador e lista no celular:

| Grupo | Categorias | Hoje |
|---|---|---|
| Você | Conta (nome, e-mail) · Perfil (loja, nicho) · Segurança (senha, sessões abertas) | Conta (simulada); o resto depende do login real |
| Assinatura | Assinatura (plano, renovação, cancelar) · Franquia de vídeos (uso, histórico) · Pagamentos (forma, faturas) | Plano; franquia na visão geral; pagamentos desligados |
| App | Integração TikTok (contas, permissões) · Preferências criativas · Aparência · Idioma · Privacidade (dados, exclusão, autorizações de imagem) | Preferências, Aparência e Idioma prontos; TikTok em Publicações; Privacidade depende da revisão jurídica |

Ordem sugerida, quando houver login real:
1. Segurança e Privacidade (obrigatórias para vender).
2. Pagamentos, junto com o Asaas.
3. Perfil, que alimenta as sugestões da visão geral.

## Próximos passos (decisões do dono)

1. Revogar a chave do fal exposta e criar outra (só no `.env`).
2. Autorizar (ou não) o piloto **Equilibrado**: consumo esperado R$ 10,79, teto R$ 22,99, depósito mínimo US$ 10.
3. Confirmar a oferta Essencial R$ 79,99 / 30 vídeos / 10 s e decidir o Premium (A, B ou C do relatório da Missão 7).
4. Conta sandbox no Asaas e o checklist de `docs/OPERACAO.md`; revisão jurídica (termos, privacidade, imagem).
5. Registro do app no TikTok for Developers (dados reais da visão geral) e fonte licenciada para o radar.

---

## Histórico: Missão 7 (`6bc584c`, `f1eb77f`, `8a74e99`)

Relatório: `docs/MISSAO_7_RELATORIO.md`. Moda: `docs/MODA.md`. Piloto: `docs/PILOTO.md`.

- [x] **P0:** fila de produção (global e por cliente, posição visível); carga de 25 simultâneos sem falha; e2e lento corrigido.
- [x] **Piloto:** 10 defeitos corrigidos; etapa B (Moda) com confirmação própria; três orçamentos com depósito separado do consumo.
- [x] **Moda:** 6 estilos, mulher/homem fictícios, foto real só com autorização, texto na tela, sem narração. Não validado (piloto).
- [x] **Economia:** `economia.py` (arquiteturas de cenas, custo por modo, planos, R$ 79,99 × 20–60, Premium, afiliados).
- [x] **Inteligência do criador e radar:** só demonstração rotulada; fontes reais bloqueadas (documentado).
- [x] **Segurança:** SSRF no download de resultados (https, endereço público, redirecionamentos).
- [x] **Asaas:** adaptador sandbox + webhook idempotente (duplicado/atrasado/inválido/fora de ordem); pagamento real desligado.
- [x] **Marketing:** `marketing/promo.py` (telas reais + FFmpeg), roteiros, estratégia.
- [x] **Limite de taxa geral:** feito na Missão 8.
- [ ] **Afiliados:** só proposta (relatório, seção 19).
- [ ] **Hospedagem:** só plano (relatório, seção 16); nada provisionado.

---

## Histórico: missão anterior (refinamento do produto)

Ponto de recuperação antes dela: `73753d3`. **Relatório completo: `docs/RELATORIO_GERAL.md` (e `.pdf`).**
- **Sistema de design:** `docs/DESIGN_SYSTEM.md`. **Frontend:** `docs/FRONTEND.md`.
- **Modos, POV, legendas e idioma:** `docs/POV.md`. **Mídia de exemplo e licenças:** `docs/MIDIA_EXEMPLOS.md`.
- **Planos, metas e cenários:** `docs/COMERCIAL.md` (seção 0). **Piloto:** `docs/PILOTO.md`.
- **TikTok (Brasil, calendário, link):** `docs/TIKTOK_INTEGRACAO.md`. **Marca:** `docs/marca/propostas/README.md`.

**Vídeo aprovado de referência:** `data/files/d3b119ea55a84f8e933c46e6f8195a26.mp4`, sha256 `46703db4…44e3`.
Conferido nesta missão (antes e depois da medição de ampliação), sem alteração. Não alterar nem apagar.

**Orçamento:** R$ 0 de gasto real autorizado e R$ 0 gasto nesta missão. Nenhuma inferência paga, compra de crédito,
recarga, assinatura, domínio ou recurso de design. Créditos da Magic Hour intocados. Nenhuma publicação real.

## Checklist desta missão

- [x] **Visual:** paleta monocromática (sem laranja), escuro grafite, sombras em camadas; laboratório na mesma paleta.
- [x] **Navegação:** Visão geral / Criar vídeo / Meus vídeos / Publicações / Configurações; plano em Configurações;
  painel compacto do plano na barra lateral; sino de avisos.
- [x] **Criação em 3 etapas** com rascunho persistente, painel de prévia/resumo, nenhum modo pré-escolhido, nenhuma
  prévia de vídeo pronto antes de existir.
- [x] **Seis modos com vídeo de exemplo licenciado** (Mixkit Free License, conferido item a item), rotulado.
- [x] **Produto:** foto obrigatória; embalagem, referência, nome e detalhes opcionais; produtos salvos; sem recorte.
- [x] **Vozes:** 23 (21 ElevenLabs + 2 de desenvolvimento) com busca, filtros, categorias, favoritas, recentes e
  forma de onda. A meta de 30–50 **não** foi atingida: não inventamos vozes.
- [x] **Legendas:** 15 estilos em FFmpeg/ASS, independentes da narração, com prévia fiel.
- [x] **Meus vídeos:** grade, busca, um filtro, menu de três pontos; vídeo que falhou não toca.
- [x] **Extras:** duplicar (sem inferência), renomear, versões, avaliação, preferências criativas, produtos salvos,
  notificações, calendário.
- [x] **Planos** Essencial/Pro/Premium com metas; simulador com 3 cenários; Premium "em validação".
- [x] **Laboratório:** prontidão por provedor em 6 estados, modos criativos + avaliações, proposta 3×3, modo do piloto.
- [x] **Piloto redesenhado** (720p, 4 modos, quadro POV, fase 1080p): US$ 2,22, teto US$ 2,78 ≈ R$ 15,55. Não executado.
- [x] **Realce:** 4 variantes FFmpeg medidas (SSIM/PSNR/nitidez/tempo); Real-ESRGAN, RealBasicVSR e RIFE só documentados.
- [x] **Marca:** 3 propostas SVG + verificação pública preliminar; Cenara mantida.
- [ ] **Lote (vários produtos de uma vez):** só investigado (ver relatório); não implementado.
- [ ] **Importação por link do TikTok Shop:** não implementada de propósito (sem API pública; sem raspagem).

## Próximos passos (decisões do dono)

1. Revogar a chave do fal exposta numa conversa anterior e criar outra (só no `.env`).
2. Autorizar (ou não) o piloto, conforme `docs/PILOTO.md` (recarga mínima US$ 10; uso previsto ≈ US$ 2,2–2,8).
3. Se autorizar: conferir a chave e ler o saldo pela aba **Prontidão dos provedores** do laboratório (grátis) antes de qualquer
   geração.
4. Rodar o piloto por modo (POV Unboxing, POV Review, Demonstração, Cinematográfico) e aprovar só o que passar.
5. Decidir as metas do Essencial (R$ 0,75 não fecha no cenário realista) e o desenho do Premium.
6. Decidir nome e marca definitivos (busca de anterioridade com profissional).
7. Só depois: contas reais, cobrança, hospedagem e o app do TikTok (`docs/TIKTOK_INTEGRACAO.md`).

## Como verificar

```
python -m unittest discover -s tests          # com o ffmpeg no PATH
cd frontend && npm ci && npm test && npm run build
<venv com playwright>/python tests/e2e/cliente.py <python do app> 8798   # área do cliente (React, provedores falsos)
<venv com playwright>/python tests/e2e/fluxo.py <python do app> 8797     # estúdio técnico
<venv com playwright>/python tests/e2e/previa.py <python do app> 8799    # prévia do celular toca (desktop e celular)
python operacao.py backup                     # cópia de segurança dos bancos, conferida
<venv com playwright>/python docs/ui/capturas.py <python do app> 8811 <pasta>   # 5 tamanhos × claro/escuro
python docs/auditoria/verificar_controles.py
python docs/pesquisa/precos_fal.py            # preços e licenças de novo (só leitura, sem chave)
```

## Bloqueios

- **Sem `FAL_KEY` neste computador.**
  - A produção real está indisponível.
  - A área do cliente funciona com a produção simulada, ligada no laboratório.
- **Nenhum modelo nem voz está aprovado.** Aprovar exige teste real (piloto) e prévia real.
- **Sem pacote compilado** (`npm run build`), a área do cliente mostra só um aviso. O pacote não vai para o git.
- **Playwright** fica num ambiente isolado, com o Edge do sistema; não é dependência do app.

## Missões anteriores (resumo)

### Reconstrução do produto (`73753d3`)

- [x] **Área do cliente nova:**
  - React 19 + TypeScript estrito + Vite + Tailwind 4 + shadcn/ui (Radix) + Motion + Lucide + TanStack Query +
    React Router + react-i18next;
  - versões exatas e lockfile;
  - mesma origem (`/painel/`);
  - a interface antiga (`web/cliente/`) saiu.
- [x] **Marca provisória Cenara:**
  - símbolo e nome desenhados (`docs/marca/`), configurável por `VITE_BRAND_NAME`;
  - não é liberação de marca.
- [x] **Sistema de design:**
  - neutro com um acento ("brasa") e Inter local;
  - Claro/Escuro/Sistema sem flash;
  - movimento reduzido;
  - alvos de toque de 40 px em telas de toque.
- [x] **Navegação:**
  - barra lateral no computador; barra superior e 5 abas no celular;
  - faixa de demonstração e selos de simulação;
  - nada de provedor, modelo, custo ou laboratório para o cliente.
- [x] **Visão geral:** botão principal, franquia real, em produção, projetos recentes, modos, publicações e primeiros
  passos quando vazio.
- [x] **Seis modos** com comportamento próprio (roteiro, câmera, mãos, quadro) e ilustração original:
  - POV Unboxing, POV Review, UGC Review, Cinematográfico, Demonstração e Automático;
  - o Automático explica a escolha sem nome de modelo.
- [x] **Criação em 4 etapas:**
  - foto obrigatória (arrastar, colar ou escolher, com progresso e validação);
  - embalagem e detalhes opcionais;
  - narração liga/desliga, com biblioteca de vozes (prévia, gênero, idioma);
  - legendas liga/desliga, com 5 estilos e amostra;
  - idioma do vídeo;
  - revisão sem custo e um botão só.
  - Saíram recorte manual, ambiente, som de fundo e formato (sempre 9:16).
- [x] **Idiomas:**
  - app em pt-BR/en/es, persistido;
  - idioma do vídeo separado (padrão pt-BR): roteiro, voz, legendas e post;
  - trocar o app não muda o vídeo.
- [x] **Biblioteca e vídeo pronto:**
  - miniaturas, busca, filtros e páginas;
  - player, baixar, texto do post e hashtags, estilo da legenda, gerar de novo e publicar ou agendar.
- [x] **Publicação:**
  - fundações mantidas;
  - fuso mostrado;
  - post comum separado do post com produto (bloqueado e rotulado);
  - nunca simula sucesso real; `GET /api/c/publicacoes` novo.
- [x] **Produção:**
  - toda opção chega ao backend e é validada;
  - narração desligada: sem voz e sem reconhecimento de fala;
  - legendas desligadas: sem trilha;
  - quadro POV com autorização financeira;
  - falha não consome a franquia.
- [x] **Prontidão do fal** (`/api/lab/prontidao`): seis estados verdadeiros, com evidência, e conferências gratuitas
  de chave e saldo.
- [x] **Laboratório em 9 abas:** Visão geral, Provedores, Biblioteca de vozes, Modelos de vídeo, Avaliação de
  qualidade, Experimentos do piloto, Controles financeiros, Simulador comercial e Prontidão para publicar. Nenhuma
  função foi retirada.
- [x] **Capturas:**
  - 5 tamanhos × claro/escuro, com estados de vazio, carregando, erro, em produção e envio inválido;
  - passada de refinamento;
  - seleção em `docs/ui/capturas/` (só a ilustração sintética da garrafa).
- [x] **Testes:**
  - backend (ver "Como verificar");
  - frontend com vitest;
  - ponta a ponta do cliente refeito para o React;
  - Docker e Windows compilam e testam o frontend.
- [ ] **Aberto:** qualidade real de cada modo, pronúncia em inglês e espanhol, OAuth real do TikTok e âncora do TikTok
  Shop. Tudo depende de autorização e gasto.


### Motor POV e publicação simulada (`37afbff`)

- POV como modo de produção: quadro preparado (pipeline B), encadeamento (C) e mãos pela borda.
- Componentes independentes: narração e legendas desligáveis.
- Fundação da publicação no TikTok (fila, regras de UX, simulação).

### Auditoria pré-piloto (`0b7d68e`)

- **Dinheiro:**
  - reserva atômica;
  - imagem paga autorizada;
  - anúncios do piloto contam como "em produção".
- **Portão de defeito fatal:** uma cena refeita por pedido.
- **Planos:** resolução como regra; o Premium sem o Wan 2.2 Turbo.
- **Dados do print:** tratados como não confiáveis.
- **Validação offline dos pedidos aos modelos.** Números por extenso na voz.
- **Desempenho medido:** relatório em `docs/AUDITORIA_PRE_PILOTO.md`.

### Retirada do legado e piloto (`fb6d32c`)

- [x] **Ponto de recuperação:** ramo `arquivo/open-higgsfield-legado` em `bc95fae` (enviado ao GitHub).
- [x] **Análise real de dependências:** grafo de imports, endereços usados pelas três interfaces e funções sem referência.
- [x] **Retirada do legado:**
  - troca de rosto, lip sync (inclui pets), trocador de voz, música, influenciador;
  - estúdios de anúncios, marketing, shorts, faceless e o agente;
  - recortes, Vibe Motion, fluxos e modelos locais;
  - estúdio genérico, interface antiga, CLI/MCP e empacotamento antigo;
  - `websockets` e `pypdf`.
  - Lista completa e motivos em `docs/LEGADO.md`.
- [x] **Mantido:**
  - adaptadores de `providers/`, conexões de chave, `hosted`, `library`;
  - criador, visão (OpenCV, U²-Net, Depth Anything, Faster Whisper), ffmpeg, legendas e versões das cenas;
  - laboratório, razão, planos, área do cliente, estúdio técnico e o empacotamento do Windows.
  - O aviso MIT fica em `LICENSE`.
- [x] **Medições:** 231 → 72 rotas; Python do app 23,6 mil → 12,6 mil linhas; `web/` 342 → 14 arquivos (tabela em `docs/LEGADO.md`).
- [x] **Piloto refeito:**
  - Mischief 480p, LongCat 480p e LongCat 720p, mais a voz Eleven v4 Turbo em português (`language_code: "pt"`).
  - Um anúncio por vez. O primeiro prepara leitura, roteiro e narração; os outros copiam exatamente.
  - 4 vozes contrastantes; US$ 0,4606 previstos (0,5758 com folga).
- [x] **Depósito:** o guia oficial do fal diz "the minimum top-up is $1" (atualizado em 18/10/2026). A FAQ não cita mínimo; confirmar no painel.
- [x] **Creatify Boreal:** não está no catálogo do fal hoje (API "não encontrado", página 404). Não é prioridade (US$ 0,01/s em 720p, com áudio próprio, segundo terceiros).
- [x] **Simulador:** aceita o custo medido por tentativa e a refação observada. O laboratório calcula esses valores no razão real ("Simular com o medido"). Preços dos planos não mudaram.
- [x] **Testes novos:**
  - endereços antigos 404/405;
  - piloto (configuração, travas, preparação comum e a falha dela, medições);
  - simulador com valor medido;
  - pedido ElevenLabs em português.
  - Nenhum teste foi aposentado: nenhum cobria só o legado.

### Antes


- Produto por assinatura (`bc95fae`):
  - área do cliente, laboratório local, razão financeiro e planos experimentais;
  - 12 vozes, produção simulada e piloto travado.
- Validação com produtos reais:
  - A/B da cena 2 (96 créditos Magic Hour, saldo 90), seis categorias, narração Gemini e planejamento por cena;
  - E2E com provedores falsos e bases comerciais (`docs/COMERCIAL.md`).
