# Projeto TikTok — TikTok Shop Studio

Cole o print de um produto do TikTok Shop e receba um vídeo vertical de venda (1080×1920) com cenas em movimento, narração em português e legendas, pronto para baixar em MP4.

Feito sobre o [Open Higgsfield](https://github.com/synvia-corp/Open-Higgsfield) (licença MIT).

![Criar vídeo](docs/prints/1-criar.png)

## Como funciona

1. **Cole o print** (Ctrl+V), arraste ou escolha a imagem.
2. A IA **lê o produto**: nome, preço, características e benefícios que aparecem no print, e recorta a foto do produto sem a interface do TikTok. Você pode corrigir tudo antes de gerar.
3. Escolha o **estilo** (Automático, POV em casa, UGC com apresentador, Demonstração com as mãos, Unboxing ou Cinematográfico) e a **duração** (15, 30 ou 45 s).
4. Clique em **Gerar meu vídeo**. O app mostra o custo estimado e só cobra depois da sua confirmação.
5. Ele escreve o roteiro com gancho, gera as cenas **a partir da foto do produto** (imagem → vídeo), grava a narração, sincroniza as legendas e monta o MP4.
6. **Baixe o MP4.** Se quiser, ajuste o texto ou refaça só uma cena.

O roteiro usa apenas o que está no print. O app não inventa preço, característica, depoimento nem resultado.

## Inteligências artificiais

Em **Inteligências artificiais**, conecte suas chaves. O app escolhe sozinho as IAs de cada etapa conforme o modo (**Econômico**, **Equilibrado** ou **Máxima qualidade**), as chaves que funcionam e o seu orçamento por vídeo.

![Inteligências artificiais](docs/prints/2-ias.png)

| Etapa | Opções |
|---|---|
| Análise do produto e roteiro | Google Gemini (cota gratuita), OpenAI, OpenRouter, Groq (só roteiro) |
| Geração de vídeo | Google Veo (Gemini), fal.ai (Kling, Seedance, Hailuo, Veo), OpenAI Sora, Replicate, OpenRouter |
| Narração | Google Gemini (cota gratuita), OpenAI, ElevenLabs |

**Para começar:** uma chave do Google Gemini já faz a análise, o roteiro e a narração. As cenas em vídeo são pagas em qualquer provedor (Veo pela conta Gemini com faturamento ativo, ou fal.ai, OpenAI etc.). As chaves ficam só no seu computador; no Windows, criptografadas.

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
