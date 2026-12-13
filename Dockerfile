# TikTok Shop Studio como site (modo web): ffmpeg, fontes e dependências incluídos.
#   docker build -t tiktok-shop-studio .
#   docker run -p 8080:8080 --env-file .env -v tss-dados:/data tiktok-shop-studio
# As chaves das IAs e os limites de gasto vêm das variáveis de ambiente (veja .env.example).
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir /data && chown app /data

USER app
ENV TSS_WEB=1 DATA_DIR=/data PORT=8080 PYTHONUNBUFFERED=1
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/saude' % os.environ.get('PORT', '8080'), timeout=4)"
# --proxy-headers: atrás do proxy HTTPS da hospedagem, os cookies saem com Secure
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*' --no-server-header --log-level warning"]
