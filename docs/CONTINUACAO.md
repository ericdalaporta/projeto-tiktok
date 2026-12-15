# Continuação do desenvolvimento (checkpoint)

**Missão atual:** reconstrução do produto (frontend, marca, experiência e modos de criação). Branch `app-simples`.
Ponto de recuperação antes dela: `37afbff`.
- **Sistema de design e referências:** `docs/DESIGN_SYSTEM.md`.
- **Frontend:** pilha, versões, comandos, Windows e Docker em `docs/FRONTEND.md`.
- **Modos A–F, mãos, pipelines e idioma do vídeo:** `docs/POV.md`.
- **Publicação no TikTok (simulada) e o que falta:** `docs/TIKTOK_INTEGRACAO.md`.
- **Piloto e prontidão do fal:** `docs/PILOTO.md`.
- **Visão geral:** `docs/PRODUTO.md`. **Auditoria anterior:** `docs/AUDITORIA_PRE_PILOTO.md`.

**Vídeo aprovado de referência:** `data/files/d3b119ea55a84f8e933c46e6f8195a26.mp4`, sha256 `46703db4…44e3`.
Conferido nesta missão, sem alteração. Não alterar nem apagar.

**Orçamento:** R$ 0 de gasto real autorizado e R$ 0 gasto nesta missão.
- Nenhuma compra de crédito, fonte, template ou assinatura.
- Nenhuma inferência paga.
- Os créditos promocionais da Magic Hour estão preservados.

## Checklist desta missão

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

## Próximos passos (decisões do dono)

1. Autorizar (ou não) o piloto, conforme `docs/PILOTO.md`. Hoje não há `FAL_KEY` neste computador.
2. Se autorizar: conferir a chave e ler o saldo pela aba **Prontidão para publicar** (grátis) antes de qualquer
   geração.
3. Rodar o piloto por modo (POV Review, Cinematográfico, POV Unboxing) e aprovar só o que passar.
4. Decidir nome e marca definitivos (busca de anterioridade com profissional).
5. Só depois: contas reais, cobrança, hospedagem e o app do TikTok (`docs/TIKTOK_INTEGRACAO.md`).

## Como verificar

```
python -m unittest discover -s tests          # com o ffmpeg no PATH
cd frontend && npm ci && npm test && npm run build
<venv com playwright>/python tests/e2e/cliente.py <python do app> 8798   # área do cliente (React, provedores falsos)
<venv com playwright>/python tests/e2e/fluxo.py <python do app> 8797     # estúdio técnico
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
