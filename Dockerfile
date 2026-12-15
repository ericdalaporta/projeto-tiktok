# TikTok Shop Studio como site (modo web): ffmpeg, fontes e dependências incluídos.
#   docker build -t tiktok-shop-studio .            (com a camada de visão local: --build-arg VISAO=1)
#   docker run -p 127.0.0.1:8080:8080 --env-file .env -v tss-dados:/data tiktok-shop-studio
# HOSTS_PERMITIDOS (no .env) lista os domínios aceitos; os outros recebem 403.
# As chaves das IAs e os limites de gasto vêm das variáveis de ambiente (veja .env.example).

# 1) a área do cliente (React + TypeScript): checagem de tipos, testes e build em web/painel
FROM node:26-slim AS painel
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm test && npm run build

# 2) o app
FROM python:3.12-slim

# VISAO=1 inclui a camada de visão local opcional (OpenCV, ONNX, Whisper e Tesseract; imagem maior e
# ~560 MB de pesos baixados na primeira vez para /data/modelos). Sem ela o app funciona como antes.
ARG VISAO=0
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
       $( [ "$VISAO" = "1" ] && echo tesseract-ocr ) \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 app
WORKDIR /app
COPY requirements.txt requirements-visao.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && if [ "$VISAO" = "1" ]; then pip install --no-cache-dir -r requirements-visao.txt; fi
COPY . .
COPY --from=painel /src/web/painel /app/web/painel
RUN mkdir /data && chown app /data

USER app
ENV TSS_WEB=1 DATA_DIR=/data HOST=0.0.0.0 PORT=8080 PYTHONUNBUFFERED=1 FORWARDED_ALLOW_IPS=127.0.0.1
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/saude' % os.environ.get('PORT', '8080'), timeout=4)"
# --proxy-headers: atrás do proxy HTTPS da hospedagem, os cookies saem com Secure. Só os endereços de
# FORWARDED_ALLOW_IPS (o proxy) podem informar o IP e o esquema do visitante; ajuste para o IP do seu proxy.
CMD ["sh", "-c", "exec uvicorn app:app --host ${HOST:-0.0.0.0} --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips=\"${FORWARDED_ALLOW_IPS:-127.0.0.1}\" --no-server-header --log-level warning"]
