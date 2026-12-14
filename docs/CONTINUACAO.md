# Continuação do desenvolvimento (checkpoint)

**Missão atual:** validação com produtos reais e bases comerciais. Branch `app-simples`.

**Vídeo aprovado de referência:** `data/files/d3b119ea55a84f8e933c46e6f8195a26.mp4`, sha256 `46703db4…44e3`. Conferido no fim da sessão; não alterar nem apagar.

**Orçamento da sessão:** R$ 0. Autorizado um único experimento de até 96 créditos Magic Hour: usado, exatamente 96 (saldo 186 → 90). Nenhuma outra geração externa sem nova autorização do dono.

## Checklist

- [x] **P1 · Experimento A/B da cena 2 da memória RAM** (MiniMax H3, 4 s, 96 créditos)
  - Foi feito numa cópia do projeto: `ec542fca6723437dab248669de31232b`. O projeto aprovado `a20b1c74…` está intacto.
  - Comparação: `/api/v/visao/comparativo/ab_cena2.html`, com folha de quadros e vídeo lado a lado.
  - Resultado: a versão B não gira o módulo e mantém os contatos retos. O quadrado do logotipo ainda muda de tom, e o movimento ficou quase parado.
  - O vídeo é só para teste pessoal: o plano gratuito da Magic Hour não permite uso comercial.
- [x] **P2 · Validação em seis categorias** (fotos CC0)
  - Resultados em `docs/validacao/RESULTADOS.md`; script em `docs/validacao/categorias.py`.
  - Regras gerais novas: risco apoiado no que a foto mostra; ações sem mãos inventadas; alegações de proteção, ventilação, compatibilidade, medida, material e calor; apoio conferido por ideia; plural na categoria; queda para outro modelo gratuito (Gemini) quando o OpenRouter esgota a cota.
- [x] **P3 · Narração Gemini em todos os modos**
  - Sem provedor pago escondido: a voz direta do Google só entra com a cota gratuita declarada (`GEMINI_SEM_FATURAMENTO=1`).
  - Texto gratuito do Google (`gemini-texto`) entra como reserva dos modelos `:free`.
- [x] **P4 · Planejamento por cena**
  - Ordem das vagas de IA: o gancho primeiro, depois as demonstrações; a cena só de câmera fica por último (a foto com profundidade faz o mesmo sem custo).
  - O diálogo de custo mostra como cada cena será feita e por quê.
  - Com saldo da conta do provedor menor que o plano, o app oferece um plano menor (mantém as cenas mais importantes). Ele só vale com escolha e confirmação explícitas; nada é trocado sozinho.
- [x] **P5 · Teste de ponta a ponta no navegador** (`tests/e2e/fluxo.py`)
  - Roda o app de verdade com provedores falsos e bloqueia qualquer chamada para fora do computador.
  - Percorre os 15 passos do fluxo e 7 falhas.
  - Correções que ele revelou:
    - mensagens de cobrança agora seguem o estado real do pedido (enviado ou não);
    - um pedido já enviado é retomado sem custo novo nem nova confirmação;
    - "Trocar por arquivo" fica visível e sem custo;
    - trocar por arquivo guarda o clipe pago nas versões e não perde a tarefa enviada.
- [x] **P6 · Bases comerciais** (`docs/COMERCIAL.md`)
  - O cookie de administrador agora tem validade assinada.
  - Teto diário de créditos de demonstração.
  - Desenho mínimo, com pontos de ligação e critérios, para contas, créditos em banco, assinaturas, administração, uso e pagamentos.

## Última verificação

- 182 testes de unidade.
- Teste no navegador com provedores falsos: 22 de 22 passos.
- `verificar_controles`: 0 pontos a rever.
- `verificar_montagem`: 10,6 s, 1080×1920, 3 cenas, 2 clipes.
- `navegar.py` no projeto aprovado: ok.
- CI (Docker e Windows) verde até `20f8d48`.
- Magic Hour: 90 créditos, plano gratuito, recarga automática desligada.

## Como verificar

```
python -m unittest discover -s tests          # com o ffmpeg no PATH
python docs/auditoria/verificar_controles.py
python docs/auditoria/verificar_montagem.py FOTO VOZ ROTEIRO PASTA_NOVA --clipe C1 --clipe C2
<venv com playwright>/python tests/e2e/fluxo.py <python do app> 8799    # provedores falsos, nada sai do PC
<venv com playwright>/python docs/ui/navegar.py http://127.0.0.1:8765 <id do vídeo>   # só leitura
python docs/validacao/categorias.py relatorio  # regras atuais sobre os roteiros das seis categorias
```

## Bloqueios e decisões

- **Sem `FAL_KEY` neste computador.** Econômico e Premium ficam sem vídeo de IA. O Equilibrado usaria a Runware (paga, com confirmação). A narração Gemini existe em todos os modos.
- **Cota gratuita diária do OpenRouter esgotou durante a validação.** O app passou sozinho para o Gemini gratuito e registrou isso no consumo.
- **Wikimedia recusou o agente genérico** (pede contato no User-Agent, e dados pessoais não são enviados). As fotos vieram do Openverse (CC0).
- **Sem `gh` nem Node no computador.** O CI foi lido na API pública do GitHub. O Playwright fica num ambiente isolado, com o Edge do sistema; não é dependência do app.
- **Uma segunda geração da cena 2** (por exemplo, com um pouco mais de movimento) precisa de nova autorização do dono. Restam 90 créditos Magic Hour.
