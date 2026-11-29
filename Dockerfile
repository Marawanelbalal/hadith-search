# ===== Stage 1: Build frontend =====
FROM node:22-slim AS frontend-builder
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
# Lint is run in CI; the image build typechecks and builds (fails on type errors)
RUN npm run build

# ===== Stage 2: Python runtime =====
FROM python:3.12-slim AS runtime

# INSTALL_SEARCH=0 (default): slim image for APP_MODE=annotation (accounts, admin, annotation rounds).
# INSTALL_SEARCH=1: full retrieval stack (torch CPU, sentence-transformers, camel_tools, NLTK data)
# for APP_MODE=search or research.
ARG INSTALL_SEARCH=0

WORKDIR /app
COPY requirements.txt requirements-base.txt ./

RUN if [ "$INSTALL_SEARCH" = "1" ]; then \
        apt-get update && apt-get install -y --no-install-recommends build-essential git \
        && rm -rf /var/lib/apt/lists/* \
        && pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
        && grep -v '^torch==' requirements.txt > /tmp/req.txt \
        && pip install --no-cache-dir -r /tmp/req.txt \
        && python -c "import nltk; [nltk.download(p, download_dir='/usr/local/share/nltk_data') for p in \
           ['punkt','punkt_tab','averaged_perceptron_tagger','averaged_perceptron_tagger_eng','wordnet','stopwords']]" \
        && (python -c "from camel_tools.disambig.mle import MLEDisambiguator; MLEDisambiguator.pretrained('calima-msa-r13')" \
            || echo "Warning: camel_tools MLE data download failed (will retry at runtime)"); \
    else \
        pip install --no-cache-dir -r requirements-base.txt; \
    fi

# Unprivileged user; it owns only the data volume mount point.
RUN groupadd --system --gid 10001 app && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

COPY backend/ ./backend/
COPY --from=frontend-builder /build/dist ./static
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh && chmod +x /app/docker-entrypoint.sh \
    && mkdir -p /app/backend/data && chown -R app:app /app/backend/data

WORKDIR /app/backend
ENV PYTHONPATH=/app/backend \
    PYTHONUNBUFFERED=1 \
    APP_MODE=annotation \
    STATIC_DIR=/app/static \
    FORWARDED_ALLOW_IPS=*

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status == 200 else 1)"

ENTRYPOINT ["/app/docker-entrypoint.sh"]
# Behind Traefik: trust X-Forwarded-* so client IPs (rate limiting, logs) and https are correct.
# FORWARDED_ALLOW_IPS=* is safe only because the container is reachable solely through the proxy network.
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips \"$FORWARDED_ALLOW_IPS\""]
