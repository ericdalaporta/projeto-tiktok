# Piloto pago (preparado, travado, não autorizado)

O piloto responde se os modelos baratos servem para anúncios de verdade. Está pronto no laboratório (seção Piloto, `piloto.py`), mas **não foi executado**: o gasto autorizado é R$ 0.

## Perguntas que ele responde

1. Qual modelo econômico dá movimento natural?
2. Qual preserva melhor o produto (formato, conectores, logotipo, mãos)?
3. O vídeo barato é aceitável para vender?
4. Qual voz ElevenLabs soa mais natural em português do Brasil?
5. Quanto custa de verdade um anúncio utilizável (com refação)?
6. Dá para oferecer 60 anúncios por R$ 59,90?
7. Que configuração serve aos planos maiores?

## O que ele gera

- **Anúncios:** um anúncio terminado de 15 s (10 s gerados) por modelo, com a mesma foto, a mesma voz e o mesmo roteiro. Os modelos são LongCat 480p, LongCat 720p, Mischief 1 (720p) e Hailuo 02 Fast.
- **Folga:** uma cena refeita por anúncio.
- **Vozes:** quatro prévias de voz (Júlia, Gui, Sara, Bruno) com a frase padrão.
- **Comparação:** feita no laboratório, lado a lado, com as notas do dono. Os anúncios são terminados, não clipes soltos.

## Custo previsto

| Item | US$ |
|---|---|
| Anúncio LongCat 480p + 1 cena refeita | 0,124 |
| Anúncio LongCat 720p + 1 cena refeita | 0,236 |
| Anúncio Mischief 1 720p + 1 cena refeita | 0,212 |
| Anúncio Hailuo 02 Fast + 1 cena refeita | 0,420 |
| 4 prévias de voz (Eleven v4 Turbo) | 0,013 |
| **Total** | **1,004** |
| **Com 25% de folga** | **1,255 ≈ R$ 7,02** (cotação 5,40 + IOF 3,5%) |

Os valores exatos estão no laboratório (vêm de `piloto.estimativa()`). O piloto em si cabe na faixa de R$ 10–15.

**Investimento real mínimo:** o depósito mínimo do fal. Ele não é publicado; fontes de terceiros falam em US$ 5 (≈ R$ 28 com IOF). Confirme no painel de cobrança antes de depositar. O que sobrar do depósito fica na conta para a produção.

## Travas (todas precisam abrir)

1. `FAL_KEY` no servidor (no `.env`, nunca no código).
2. Saldo lido da conta fal (consulta gratuita no laboratório) maior que o orçamento do piloto.
3. Teto mensal de gasto real (laboratório) maior ou igual ao orçamento do piloto.
4. `PILOTO_AUTORIZADO=1` no ambiente do servidor: uma decisão do dono, fora da página.
5. O dono digita o valor do orçamento na confirmação.

Cada anúncio do piloto passa pelo mesmo caminho dos clientes:
- reserva e autorização antes de cada chamada;
- gasto registrado por chamada;
- pendência enquanto o provedor não responde.

## Sequência

1. Criar a conta fal e uma chave de inferência, sem cartão salvo e sem recarga automática.
2. Depositar o mínimo que o painel pedir e pôr `FAL_KEY` no `.env`.
3. No laboratório: ler o saldo e rodar `docs/pesquisa/precos_fal.py` de novo.
4. Escolher uma foto real e comercialmente utilizável (por exemplo, o módulo de memória do anúncio aprovado).
5. Teto mensal = orçamento do piloto e `PILOTO_AUTORIZADO=1`.
6. Gerar as 4 prévias de voz, ouvir e aprovar as naturais.
7. Executar o piloto.
8. Avaliar lado a lado e registrar as notas.
9. Comparar o custo real (razão) com a estimativa.
10. Aprovar só o que passou, refazer o simulador com o custo real e a refação medida, e só então pensar em vender.
