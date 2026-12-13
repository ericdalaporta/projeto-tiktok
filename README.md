# Projeto TikTok — TikTok Shop Studio

Crie vídeos de venda verticais (9:16) para o TikTok Shop a partir do seu produto. Você informa o produto e as fotos, e o app monta o roteiro, as cenas, a narração, as legendas e o MP4 final, em várias variações de uma vez.

Feito sobre o [Open Higgsfield](https://github.com/synvia-corp/Open-Higgsfield) (licença MIT), com interface em português para iniciantes.

![Três vídeos gerados para o mesmo produto](docs/prints/video-quadros.png)

## O que ele faz

- **Roteiros por estratégia de venda:** problema → solução, demonstração, depoimento, antes e depois, 3 motivos, oferta com urgência e comparação.
- **Cenas:** fotos do produto com movimento suave, imagens ou vídeos gerados por IA, ou um arquivo seu.
- **Narração e legendas** sincronizadas com a fala.
- **Montagem automática** em 1080×1920, com prévia, download em MP4 e legendas em `.srt`.
- **Várias variações** do mesmo produto, uma por estratégia.
- **Você escolhe o provedor de IA em cada etapa** e vê o custo antes de gerar. Nada pago roda sem sua confirmação.
- **Edição por partes:** dá para mudar, refazer ou trocar qualquer cena sem refazer o vídeo inteiro.

## Tecnologias

- **Python + FastAPI** no servidor
- **HTML, CSS e JavaScript puros** na interface, sem framework
- **ffmpeg** para montar o vídeo e gravar as legendas
- **Provedores de IA conectáveis:** OpenAI, Google Gemini, fal.ai, Replicate, ElevenLabs, Groq, Together, Runware, Hugging Face, OpenRouter, VideoRouter e Vercel AI Gateway
- **Modelos locais opcionais:** imagem e vídeo no seu computador, sem custo

## Como usar

**1. Instale** (precisa de Python 3.9+ e do [ffmpeg](https://ffmpeg.org)):

```bash
git clone https://github.com/ericdalaporta/projeto-tiktok.git
cd projeto-tiktok
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

No Windows, use `python` no lugar de `python3` e ative o ambiente com `.venv\Scripts\activate`.

**2. Abra** http://localhost:8787 e escolha **PT · Português** no canto superior direito.

**3. Clique em "Criar vídeos de venda"** no Início, ou em **TikTok Shop** no menu.

![Início](docs/prints/1-inicio.png)

**4. Preencha o produto:** nome, oferta, descrição, público-alvo e até 8 fotos.

![Produto](docs/prints/2-produto.png)

**5. Escolha quem faz cada etapa.** O padrão é grátis: roteiro pronto do app, fotos do produto e sem narração. Para usar IA, conecte sua chave em **Configurações → Central de APIs**.

![Como produzir](docs/prints/3-etapas.png)

**6. Marque as estratégias, clique em "Criar variações" e depois em "Produzir todas".** Se alguma etapa for paga, o app mostra o valor e pede confirmação antes.

**7. Revise e baixe.** Edite a fala ou o visual de qualquer cena, gere de novo só o que quiser e clique em **Baixar MP4**.

![Variações e vídeos](docs/prints/4-variacoes.png)

## Conectar provedores de IA

Em **Configurações → Central de APIs**, cole a chave do provedor e clique em **Testar e salvar**. As chaves ficam só no seu computador; no Windows, ficam criptografadas.

![Central de APIs](docs/prints/5-conexoes.png)

---

O README original do Open Higgsfield está em [docs/README-original.md](docs/README-original.md).
