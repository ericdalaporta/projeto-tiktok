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

## Inteligências artificiais

Em **Inteligências artificiais**, conecte suas chaves. O app escolhe sozinho as IAs de cada etapa conforme o modo (**Econômico**, **Equilibrado** ou **Máxima qualidade**), as chaves que funcionam e o seu orçamento por vídeo.

![Inteligências artificiais](docs/prints/2-ias.png)

| Etapa | Opções |
|---|---|
| Análise do produto e roteiro | Google Gemini (cota gratuita), OpenAI, OpenRouter, Groq (só roteiro) |
| Geração de vídeo | Google Veo (Gemini), fal.ai (Kling, Seedance, Hailuo, Veo), OpenAI Sora, Replicate, OpenRouter |
| Narração | Google Gemini (cota gratuita), OpenAI, ElevenLabs |

**Para começar:** uma chave do Google Gemini já faz a análise, o roteiro e a narração. As cenas em vídeo são pagas em qualquer provedor (Veo pela conta Gemini com faturamento ativo, ou fal.ai, OpenAI etc.). No app instalado, as chaves ficam só no seu computador (no Windows, criptografadas); no site, só no servidor.

## Colocar online (Docker)

A imagem já traz ffmpeg, fontes e dependências. Em qualquer serviço que rode Docker (Render, Railway, Fly.io, um VPS):

1. Crie o serviço a partir deste repositório (ele usa o `Dockerfile`; porta **8080**).
2. Defina as variáveis de ambiente (modelo em [`.env.example`](.env.example)): pelo menos `GEMINI_API_KEY` e `ADMIN_TOKEN`; ajuste os limites de gasto.
3. Monte um disco em `/data` (opcional: sem ele, os vídeos somem a cada reinício).

Num VPS: `cp .env.example .env`, preencha, rode `docker compose up -d --build` e aponte seu domínio com HTTPS para a porta 8080.

No site, cada visitante tem uma sessão anônima e só vê os próprios vídeos, que são apagados depois de `TTL_HORAS`. As chaves ficam só no servidor. Os gastos com IA têm teto por vídeo, por visitante por dia e do site por dia. As ferramentas antigas (`/studio`) ficam desligadas. Para trocar chaves, modo e orçamento pelo site, entre em **Configurações → Administração** com o `ADMIN_TOKEN`.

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
