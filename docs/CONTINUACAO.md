# Continuação do desenvolvimento (checkpoint)

**Missão atual:** transformar o app num produto simples por assinatura, com produção automática por plano e custo controlado. Branch `app-simples`. Visão geral em `docs/PRODUTO.md`; piloto em `docs/PILOTO.md`; concorrentes em `docs/MERCADO.md`.

**Vídeo aprovado de referência:** `data/files/d3b119ea55a84f8e933c46e6f8195a26.mp4`, sha256 `46703db4…44e3`. Não alterar nem apagar.

**Orçamento:** R$ 0 de gasto real autorizado. Magic Hour: 90 créditos promocionais preservados. O piloto de R$ 10–15 está preparado e travado; não é autorização de gasto.

## Checklist

- [x] **P0 · Inspeção e linha de base** (182 testes, CI verde em `5f69a63`).
- [x] **P1 · Área do cliente** (`web/cliente/`, `comercial.py`)
  - Criar vídeo, Meus vídeos, Meu plano, Minha conta; 5 passos; uma confirmação; progresso pelas etapas reais.
  - Nada técnico nas respostas, conferido por testes.
- [x] **P2 · fal.ai como provedor pago principal** (`registro.py`)
  - 8 etapas por modelo; Runware, WaveSpeed e Magic Hour ficam como alternativas, sem troca automática.
- [x] **P3 · Vozes** (`vozes.py`)
  - 12 vozes ElevenLabs com nome amigável; prévia guardada, nunca gerada ao tocar.
  - Gemini só como voz de desenvolvimento autorizada.
  - **Pendente:** as prévias reais (pagas, ≈ US$ 0,003 cada) e a validação de pronúncia.
- [x] **P4 · Modelos baratos pesquisados** (`docs/pesquisa/precos_fal.py`)
  - Preço, unidade, mínimo cobrado, durações, resolução, licença e data.
  - Retrato em `providers/fal_verificado.json` (vai junto no Docker e no instalador).
- [x] **P5 · Produção automática por plano** (`planos.py`, `comercial.montar_producao`, `planejar_cobertura`)
  - Mínimo de 10 s gerados; escolha determinística; sem troca para mais caro.
  - Falha devolve o vídeo e guarda o projeto.
- [x] **P6 · Razão financeiro** (`financeiro.py`, SQLite em `data/financeiro.db`)
  - Pagamentos simulados, franquia, reservas, gasto, pendências, saldo do provedor, teto mensal (falha fechada).
- [x] **P7 · Laboratório** (`laboratorio.py`, `web/laboratorio/`)
  - Só local: seções A–F e o piloto. O estúdio técnico antigo foi para `/laboratorio/estudio`.
- [x] **P8 · Estilos e fatos** (Automático, Demonstração, POV, Elegante, Vendedor animado)
  - Os fatos do vendedor entram como informados.
  - Benefícios lidos numa foto comum viram "inferidos" (não ditos como fato).
  - O recorte do cliente vale mais que o da IA.
- [x] **P9 · Custos e simulador** (`simulador.py`): margens, equilíbrio, sensibilidade, 100/1.000/10.000 clientes.
- [x] **P10 · Concorrentes** (`docs/MERCADO.md`).
- [x] **P11 · Piloto preparado e travado** (`piloto.py`, `docs/PILOTO.md`).
- [x] **Testes**
  - `test_financeiro`, `test_planos`, `test_vozes`, `test_area_cliente`.
  - `tests/e2e/cliente.py`: 12 passos no navegador.
  - `tests/e2e/fluxo.py` atualizado para `/laboratorio/estudio`. O cenário falso passou a ser um print de loja
    (`tipo_imagem: "print"`): com "foto", a regra do P8 tira do roteiro o benefício de 12 horas e a cena 2 encolhe.
  - `test_area_cliente.Fatos`: foto comum (benefício inferido), print de loja (benefício é fato) e dados do vendedor.

## Próximos passos (decisões do dono)

1. Autorizar (ou não) o piloto: depósito mínimo no fal, `FAL_KEY` no `.env`, teto mensal e `PILOTO_AUTORIZADO=1`.
2. Ouvir as prévias reais e aprovar vozes; avaliar os anúncios do piloto lado a lado e aprovar modelos.
3. Refazer o simulador com o custo real e a refação medida, e decidir franquia e preço.
4. Só depois disso: contas de verdade, cobrança e hospedagem (`docs/COMERCIAL.md`, seção 3).

## Como verificar

```
python -m unittest discover -s tests          # com o ffmpeg no PATH
python docs/auditoria/verificar_controles.py
<venv com playwright>/python tests/e2e/cliente.py <python do app> 8798   # área do cliente (provedores falsos)
<venv com playwright>/python tests/e2e/fluxo.py <python do app> 8799     # estúdio técnico
<venv com playwright>/python docs/ui/navegar.py http://127.0.0.1:8765 <id do vídeo>   # só leitura
python docs/pesquisa/precos_fal.py            # preços e licenças de novo (só leitura, sem chave)
```

## Bloqueios e decisões

- **Sem `FAL_KEY` neste computador.** A produção real está indisponível; a área do cliente funciona com a produção simulada (ligada no laboratório).
- **Nenhum modelo nem voz está aprovado.** Aprovar exige teste real (piloto) e prévia real.
- **Depósito mínimo do fal não publicado.** US$ 5 vem de terceiros; confirmar no painel.
- **Playwright** fica num ambiente isolado, com o Edge do sistema; não é dependência do app.

## Missões anteriores (resumo)

- Validação com produtos reais: A/B da cena 2 (96 créditos Magic Hour, saldo 90), seis categorias, narração Gemini, planejamento por cena, E2E com provedores falsos e bases comerciais (`docs/COMERCIAL.md`).
