# Jobviously backend: FastAPI, plus the two programs it calls (Tesseract reads scanned pages,
# Tectonic builds the PDF). Build from the backend folder:  docker build -t jobviously-backend backend

# ---- Stage 1: fetch Tectonic. Only the one program is copied into the final image. ----
FROM debian:bookworm-slim AS tectonic
ARG TARGETARCH
ARG TECTONIC_VERSION=0.15.0
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
# The checksums are for Tectonic 0.15.0. If you change TECTONIC_VERSION, change them too.
RUN set -eu; \
    case "$TARGETARCH" in \
      amd64) arch=x86_64;  sum=dfb82876f2986862996e564fa507a9e576e0c1e3bee63c2c1bd677c2543e6407 ;; \
      arm64) arch=aarch64; sum=1f59f9fb8eb65e8ba18658fc9016767e7d3e12488ded8b8fffa34254e51ce42c ;; \
      *) echo "Unsupported CPU: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/tectonic.tar.gz \
      "https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40${TECTONIC_VERSION}/tectonic-${TECTONIC_VERSION}-${arch}-unknown-linux-musl.tar.gz"; \
    echo "${sum}  /tmp/tectonic.tar.gz" | sha256sum -c -; \
    tar -xzf /tmp/tectonic.tar.gz -C /usr/local/bin tectonic

# ---- Stage 2: the app ----
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Tesseract (English) for scanned pages and photos. ca-certificates lets Tectonic download packages over HTTPS.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=tectonic /usr/local/bin/tectonic /usr/local/bin/tectonic

# The app never runs as root. /data holds the SQLite file and is the only place it writes for good.
RUN useradd --create-home --uid 10001 app \
    && mkdir /data \
    && chown app:app /data

# The code sits two folders below the root, so config.py's "repo root" is /srv/jobviously. No .env is ever
# copied into the image: settings come from environment variables (see docker-compose.yml).
WORKDIR /srv/jobviously/backend

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY scripts ./scripts

USER app
ENV HOME=/home/app \
    XDG_CACHE_HOME=/home/app/.cache \
    DATABASE_URL=sqlite:////data/app.db

# Build one resume now, so Tectonic downloads the LaTeX packages while the image is built (not on the first
# user's click). The build stops here if Tectonic is missing or cannot reach its package server.
RUN python -m scripts.warm_latex --require-engine tectonic

VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/api/health', timeout=3)"]

# One worker: the database is one SQLite file, and the app does little work itself (Gemini and LaTeX do the waiting).
# Hosting services such as Render say which port to use in $PORT. Without it (docker compose) the port is 8000.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]