# Projeto TikTok — TikTok Shop Studio

Cole o print de um produto do TikTok Shop e receba um vídeo vertical de venda (1080×1920) com cenas em movimento, narração em português e legendas, pronto para baixar em MP4.

Feito sobre o [Open Higgsfield](https://github.com/synvia-corp/Open-Higgsfield) (licença MIT).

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
| Gratuito (teste) | Gemma 4 / Nemotron (grátis) | MiniMax H3 Lite (Runware) ou LTX 2.5 (Magic Hour) | Gemini TTS (cota grátis) | só créditos promocionais |
| Econômico | Gemini 3.1 Flash Lite | LongCat 480p (fal.ai), 2 cenas | Gemini 3.8 Flash Lite TTS | R$ 0,30 / R$ 0,34 |
| Equilibrado | Gemini 3.8 Flash | LongCat 720p, 3 cenas | ElevenLabs v4 Turbo | R$ 1,12 / R$ 1,17 |
| Premium | Claude Sonnet 5.5 | Kling 3.0 / Veo 3.1 Fast | ElevenLabs v4 | R$ 8,60 / R$ 16,38 |

\* Teto com US$ 1 = R$ 5,40 e o texto no limite máximo de tokens; o custo real de cada vídeo aparece em **Inteligências artificiais → Custo real por vídeo** (administrador). Cada etapa paga mostra os créditos antes de gerar e não roda sem saldo. Testes sem rede: `python -m unittest discover -s tests`.

## Colocar online (Docker)

A imagem já traz ffmpeg, fontes e dependências. Em qualquer serviço que rode Docker (Render, Railway, Fly.io, um VPS):

1. Crie o serviço a partir deste repositório (ele usa o `Dockerfile`; porta **8080**).
2. Defina as variáveis de ambiente (modelo em [`.env.example`](.env.example)): pelo menos `OPENROUTER_API_KEY`, `FAL_KEY` e `ADMIN_TOKEN`; ajuste créditos e margem.
3. Monte um disco em `/data` (opcional: sem ele, os vídeos somem a cada reinício).

Num VPS: `cp .env.example .env`, preencha, rode `docker compose up -d --build` e aponte seu domínio com HTTPS para a porta 8080.

No site, cada visitante tem uma sessão anônima e só vê os próprios vídeos, que são apagados depois de `TTL_HORAS`. As chaves ficam só no servidor. Cada visitante gasta créditos (sem saldo, nada é gerado) e o site tem teto de gasto por dia. As ferramentas antigas (`/studio`) ficam desligadas. Para ver os modelos e o custo real e adicionar créditos, entre em **Configurações → Administração** com o `ADMIN_TOKEN`.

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

`python app.py` também funciona: abra http://localhost:8787 no navegador. As ferramentas antigas do Open Higgsfield continuam em `/studio`.

**Tecnologias:** Python + FastAPI, HTML/CSS/JavaScript puros, ffmpeg (montagem e legendas), pywebview (janela), PyInstaller + Inno Setup (instalador).
