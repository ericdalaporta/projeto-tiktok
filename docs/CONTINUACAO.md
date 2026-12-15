# Continuação do desenvolvimento (checkpoint)

**Missão atual:** auditoria pré-piloto, antes de qualquer investimento: defeitos, qualidade, experiência, dinheiro, segurança e desempenho. Branch `app-simples`.
- Relatório completo, notas e decisão GO/NO-GO: `docs/AUDITORIA_PRE_PILOTO.md`.
- Visão geral: `docs/PRODUTO.md`.
- Piloto (agora com rubrica e critérios de aceite): `docs/PILOTO.md`.
- Legado retirado: `docs/LEGADO.md`.
- Concorrentes: `docs/MERCADO.md`.

**Próximo marco:** validação audiovisual real (o piloto), **não** mais software.

**Vídeo aprovado de referência:** `data/files/d3b119ea55a84f8e933c46e6f8195a26.mp4`, sha256 `46703db4…44e3`. Conferido nesta missão. Não alterar nem apagar.

**Orçamento:** R$ 0 de gasto real autorizado e R$ 0 gasto nesta auditoria. Magic Hour: 90 créditos promocionais preservados. O piloto (≈ US$ 0,58 por rodada, US$ 2 de depósito sugerido) está preparado e travado; não é autorização de gasto.

## Checklist desta missão

- [x] **Dinheiro (P0):**
  - autorização de gasto virou reserva atômica (cenas em paralelo não passam pela mesma folga);
  - a imagem paga da cena passa pela autorização;
  - os anúncios do piloto na fila contam como "em produção".
- [x] **Portão de defeito fatal:**
  - clipe preto, de uma cor só, parado, incompleto ou ilegível não é entregue;
  - uma cena refeita por pedido, reservada no orçamento;
  - calibrado em clipes sintéticos e nos 10 vídeos reais guardados, sem falso positivo.
- [x] **Planos:** a resolução virou regra; o cliente lê "cenas de IA criadas em 480p e ampliadas" (nada de Full HD); Wan 2.2 Turbo saiu do Premium (pedido impossível, aposentadoria em 04/01/2027).
- [x] **Dados não confiáveis:** ordens escritas no print ou na descrição saem antes do roteiro e não apoiam alegações.
- [x] **Pedidos aos modelos:**
  - validação offline contra o esquema (Mischief, LongCat, Wan, Hailuo);
  - LongCat com a duração exata;
  - reescrita do provedor desligada;
  - identidade do produto em inglês;
  - exemplos em `docs/validacao/EXEMPLOS_PROMPTS.md`.
- [x] **Voz:** `fala.py` diz valores, unidades e porcentagens por extenso; roteiro e legenda não mudam.
- [x] **Categorias:** sondagem com 36 produtos reais; capinha e eletrodomésticos corrigidos.
- [x] **Celular:**
  - menu em quatro abas e alvos de 44 px;
  - capturas antes/depois em 4 tamanhos (`docs/ui/capturas.py`, `docs/auditoria/capturas/`).
- [x] **Desempenho medido:** ≈80 MB, servidor pronto em ≈2 s, 50–70 req/s nas rotas do cliente; gargalos e arquitetura mínima por escala.
- [x] **Validação:**
  - 291 testes de unidade;
  - área do cliente 14/14;
  - estúdio 22/22;
  - `verificar_controles` com 0 pontos;
  - hash do vídeo aprovado conferido.
- [ ] **Aberto (antes de hospedar):** `keep()` só com https público, varredura de pedidos presos e autenticação real.
- [ ] **Aberto (medir no piloto):** pronúncia real, duração final (até +2,5 s) e fidelidade de cada modelo.

## Próximos passos (decisões do dono)

1. Autorizar (ou não) o piloto. A sequência está em `docs/PILOTO.md`, seção "O que o dono faz":
   - conta fal sem recarga automática;
   - depósito de US$ 2;
   - `FAL_KEY` no `.env`;
   - teto mensal de US$ 1,20;
   - `PILOTO_AUTORIZADO=1`.
2. Gerar e ouvir as 4 prévias reais; aprovar as vozes naturais.
3. Rodar o piloto, avaliar lado a lado e aprovar só o que passou.
4. Simular com o medido e só então decidir franquia e preço.
5. Só depois: contas de verdade, cobrança e hospedagem (`docs/COMERCIAL.md`, seção 3).

## Como verificar

```
python -m unittest discover -s tests          # com o ffmpeg no PATH
python docs/auditoria/verificar_controles.py
<venv com playwright>/python tests/e2e/cliente.py <python do app> 8798   # área do cliente (provedores falsos)
<venv com playwright>/python tests/e2e/fluxo.py <python do app> 8797     # estúdio técnico
<venv com playwright>/python docs/ui/capturas.py <python do app> 8811 <pasta>   # capturas em 4 tamanhos
python docs/pesquisa/precos_fal.py            # preços e licenças de novo (só leitura, sem chave)
```

## Bloqueios

- **Sem `FAL_KEY` neste computador.** A produção real está indisponível; a área do cliente funciona com a produção simulada (ligada no laboratório).
- **Nenhum modelo nem voz está aprovado.** Aprovar exige teste real (piloto) e prévia real.
- **Mínimo de recarga da conta** só se confirma no painel do fal.
- **Playwright** fica num ambiente isolado, com o Edge do sistema; não é dependência do app.

## Missões anteriores (resumo)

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
