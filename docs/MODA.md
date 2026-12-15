# Modo Moda

Vídeo 9:16 de uma **pessoa adulta fictícia** vestindo a peça do cliente, com movimento gerado de verdade (não é
apresentação de fotos nem zoom em foto). Sem narração. Código: `moda.py`; tela: `FashionOptions.tsx`;
custos: `economia.moda_economia()`; piloto: etapa B (`piloto.estimativa_moda()`).

## O que o cliente escolhe

| Campo | Opções | Observação |
|---|---|---|
| Foto da peça | obrigatória | a mesma regra de envio dos outros modos (tipo, tamanho e dono conferidos) |
| Outra foto da peça | opcional | entra como segunda referência do quadro |
| Quem veste | Mulher · Homem | pessoa **fictícia**, criada para cada vídeo; nada de personagem persistente |
| Foto de uma pessoa | opcional | só com a declaração de autorização (`moda-pessoa-v1`), guardada no projeto com data e versão |
| Estilo | Selfie no espelho · Gravando com o celular · Pose natural · Apresentação da peça · Lookbook · Caimento em movimento | um movimento por estilo (`moda.ESTILOS`) |
| Texto na tela | até 90 caracteres | gravado localmente (FFmpeg/libass), nos 15 estilos de legenda; sem texto, sem legenda |

Não existe narração, voz, reconhecimento de fala, troca de rosto, treino de LoRA nem personagem salvo.

## Pipelines avaliadas

| Pipeline | Como funciona | Situação |
|---|---|---|
| A — vídeo direto da foto da peça | a foto da peça (sem pessoa) vira vídeo | **descartada**: o modelo precisa inventar a pessoa no primeiro quadro e a peça deforma |
| **B — quadro de referência + 1 tomada** | FLUX.2 Flash Edit gera a pessoa fictícia vestindo a peça na cena do estilo; 1 tomada contínua 720p nativa (10 s Essencial, 15 s Pro) | **implementada** (a mais simples com movimento real; ≈ R$ 0,84 em 10 s) |
| C — prova virtual + quadro + tomada | FASHN v1.6 (US$ 0,075) veste a peça antes do quadro | **documentada**, não ligada: +R$ 0,50/vídeo; só vale se o piloto B deformar a peça |
| Modelos abertos (CatVTON, IDM-VTON, catvton-flux) | — | **proibidos** para uso comercial (CC BY-NC-SA / FLUX.1 dev) |

## Custos (gerados por `docs/relatorio/tabelas_missao7.py`)

| Duração | Resolução | Pipeline | Total US$ | Total R$ | Com entrega |
|---|---|---|---|---|---|
| 10 s | 720p | B | US$ 0,1472 | R$ 0,84 | R$ 0,87 |
| 10 s | 720p | C | US$ 0,2335 | R$ 1,34 | R$ 1,37 |
| 15 s | 720p | B | US$ 0,2122 | R$ 1,21 | R$ 1,24 |
| 15 s | 720p | C | US$ 0,2985 | R$ 1,71 | R$ 1,74 |
| 20 s | 1080p (LTX 2.3 Fast) | B | US$ 1,5772 | R$ 9,03 | R$ 9,06 |
| 20 s | 720p | B | US$ 0,2772 | R$ 1,59 | R$ 1,62 |

Inclui 30% de refação esperada e 15% de falha do quadro. Câmbio R$ 5,40 + 6% (IOF/spread).

## Riscos e regras

- **Rótulo de IA**: o TikTok exige rótulo em conteúdo realista gerado por IA; a publicação marca `is_aigc`.
- **LGPD/ANPD**: imagem de pessoa real é dado pessoal (biometria pode ser sensível). Por isso a pessoa fictícia é o
  padrão e a foto real só entra com autorização declarada. O texto da autorização **precisa de revisão jurídica**.
- **Fidelidade da peça**: cor, estampa e forma precisam sobreviver ao quadro e à tomada — é a principal pergunta da
  etapa B do piloto (rubrica em `docs/PILOTO.md`). Sem piloto, a Moda **não está aprovada** para clientes.
- O vídeo de exemplo na galeria (`frontend/public/exemplos/moda.mp4`) é do Mixkit (licença gratuita conferida) e é
  rotulado **ilustrativo**: não foi gerado pelo Cenara.
