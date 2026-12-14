# Projeto TikTok — TikTok Shop Studio

Cole o print de um produto do TikTok Shop e receba um vídeo vertical de venda (1080×1920) com cenas em movimento, narração em português e legendas, pronto para baixar em MP4.

Feito sobre o [Open Higgsfield](https://github.com/synvia-corp/Open-Higgsfield) (licença MIT, aviso em [`LICENSE`](LICENSE)). As ferramentas genéricas dele (troca de rosto, música, trocador de voz, estúdios de shorts, marketing e influenciador, recortes, Vibe Motion, editor de fluxos e modelos locais) foram retiradas; o código antigo fica no ramo `arquivo/open-higgsfield-legado` e o que ficou está em [`docs/LEGADO.md`](docs/LEGADO.md).

![Criar vídeo](docs/prints/1-criar.png)

## Como funciona

1. **Envie o print** (Ctrl+V, arrastar ou clicar) e, se quiser, informações que não aparecem nele.
2. A IA **lê o produto** e **sugere o roteiro** com gancho, pensado para retenção e conversão. Edite as falas ou peça outro.
3. A IA **grava a narração**. Você ouve e aprova (ou grava de novo).
4. Depois da aprovação, a IA **gera as cenas a partir da foto do produto** e monta o vídeo 1080×1920 com narração e legendas.
5. **Assista e baixe o MP4.**

O roteiro usa só o print e o que você escreveu. O app não inventa preço, característica, depoimento nem resultado.

## Inteligências artificiais e custo

O app escolhe sozinho os modelos de cada etapa conforme a **qualidade** escolhida no vídeo, os modelos disponíveis agora (conferidos nas APIs públicas dos provedores: status, licença comercial e preço) e as chaves do servidor. O vídeo é **híbrido**: poucas cenas curtas de IA a partir da foto do produto, intercaladas com a própria foto em movimento (zoom e pan), narração e legendas.

| Qualidade | Texto (OpenRouter) | Vídeo | Narração | Custo estimado (15 s / 30 s)* |
|---|---|---|---|---|
| Gratuito (teste) | Gemma 4 / Nemotron (`:free`) | MiniMax H3 Lite (Runware, só com bônus declarado) | Gemini 3.8 Flash-Lite TTS (projeto sem faturamento) | só cota gratuita e bônus comprovados |
| Econômico | Gemini 3.1 Flash Lite | LongCat 480p (fal.ai), 2 cenas a partir da foto original | Gemini 3.8 Flash Lite TTS (fal.ai) | R$ 0,25 / R$ 0,29 |
| Equilibrado | Gemini 3.8 Flash | LongCat 720p, 3 cenas | ElevenLabs v4 Turbo | R$ 1,12 / R$ 1,17 |
| Premium | Claude Sonnet 5.5 | Kling 3.0 / Veo 3.1 Fast | ElevenLabs v4 | R$ 8,60 / R$ 16,38 |

\* Só APIs, sem perdas nem infraestrutura, com US$ 1 = R$ 5,40 e o texto no limite máximo de tokens. O Econômico não cria imagem intermediária e nunca troca um modelo por um substituto que passe de `META_BRL` (R$ 0,33) por vídeo de 15 s: a etapa fica indisponível. O modo Gratuito só usa uma opção com gratuidade comprovada pelo administrador (veja `.env.example`) e nunca troca por um modelo pago; o plano gratuito da Magic Hour não permite uso comercial e só pode ser ativado no app local, para teste pessoal (o vídeo sai marcado). A criação (leitura do print e primeiro roteiro) também pede confirmação do custo; o custo real de cada vídeo aparece em **Inteligências artificiais → Custo real por vídeo** (administrador). Cada etapa paga mostra os créditos antes de gerar e não roda sem saldo. Testes sem rede: `python -m unittest discover -s tests`.

## Colocar online (Docker)

A imagem já traz ffmpeg, fontes e dependências. Em qualquer serviço que rode Docker (Render, Railway, Fly.io, um VPS):

1. Crie o serviço a partir deste repositório (ele usa o `Dockerfile`; porta **8080**).
2. Defina as variáveis de ambiente (modelo em [`.env.example`](.env.example)): pelo menos `OPENROUTER_API_KEY`, `FAL_KEY`, `ADMIN_TOKEN` e `HOSTS_PERMITIDOS` (o seu domínio; os outros recebem 403); ajuste créditos e margem. Atrás de um proxy HTTPS, ponha o IP dele em `FORWARDED_ALLOW_IPS`.
3. Monte um disco em `/data` (opcional: sem ele, os vídeos somem a cada reinício).

Num VPS: `cp .env.example .env`, preencha, rode `docker compose up -d --build` e aponte seu domínio com HTTPS para `127.0.0.1:8080` (a porta não fica aberta para fora).

No site, cada visitante tem uma sessão anônima e só vê os próprios vídeos e arquivos (outra sessão recebe 404 mesmo com o link), que são apagados depois de `TTL_HORAS`. Os envios são conferidos pelo conteúdo (assinatura, decodificação, pixels e duração) e limitados por tamanho, quantidade por hora e volume por dia. As chaves ficam só no servidor. Cada visitante gasta créditos (sem saldo, nada é gerado) e o site tem teto de gasto por dia. As ferramentas antigas do Open Higgsfield não existem mais no app. Para ver os modelos e o custo real e adicionar créditos, entre em **Configurações → Administração** com o `ADMIN_TOKEN`.

## Instalar no Windows

Baixe o **TikTok-Shop-Studio-instalador.exe** (em *Actions → Windows → Artifacts* ou em *Releases*), abra e avance. Ele cria o ícone na área de trabalho e já inclui tudo o que o app precisa (ffmpeg, fontes e o componente de janela). O app abre na própria janela, sem terminal nem navegador, e guarda os dados em `%APPDATA%\TikTok Shop Studio`, separado de outras instalações.

## Rodar pelo código (Windows, macOS ou Linux)

Precisa de Python 3.9+ e do [ffmpeg](https://ffmpeg.org).

```bash
git clone https://github.com/ericdalaporta/projeto-tiktok.git
cd projeto-tiktok
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pywebview
python desktop.py
```

`python app.py` também funciona: abra http://localhost:8787 no navegador. A área do cliente fica em `/`; o laboratório (só neste computador) em `/laboratorio`, com o estúdio técnico de anúncios em `/laboratorio/estudio`.

**Tecnologias:** Python + FastAPI, HTML/CSS/JavaScript puros, ffmpeg (montagem e legendas), pywebview (janela), PyInstaller + Inno Setup (instalador).
