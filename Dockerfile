# Production image: one process serves the API, the built dashboard and the job scheduler.

FROM node:24-slim AS web
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Firebase web config, passed in by docker-compose.yml from the server's .env (kept out of git).
ARG VITE_FIREBASE_API_KEY VITE_FIREBASE_AUTH_DOMAIN VITE_FIREBASE_PROJECT_ID VITE_FIREBASE_APP_ID
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/venv \
    PATH="/venv/bin:$PATH" \
    STATIC_DIR=/app/static \
    DATA_DIR=/data \
    TZ=America/Sao_Paulo
WORKDIR /app
# ffmpeg turns a draft's photos into a short video (services/slideshow.py); FluidSynth and the FluidR3 sound
# font play the music composed for it (services/music.py).
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fluidsynth fluid-soundfont-gm     && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
COPY --from=web /frontend/dist /app/static
# Unprivileged user; /data is created here so a fresh named volume inherits its owner.
RUN useradd --system --uid 10001 --home-dir /app hub && mkdir -p /data && chown hub:hub /data
USER hub
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=4).status==200 else 1)"
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
