FROM node:24-bookworm-slim AS frontend
WORKDIR /web
COPY web/package.json web/pnpm-lock.yaml ./
RUN npx --yes pnpm@10.15.1 install --frozen-lockfile
COPY web/ ./
RUN npx --yes pnpm@10.15.1 run build

FROM python:3.12-slim-bookworm AS deps
COPY --from=ghcr.io/astral-sh/uv:0.8.3 /uv /usr/local/bin/uv
WORKDIR /app
COPY uv.lock pyproject.toml ./
RUN uv sync --frozen --python /usr/local/bin/python3.12 --no-dev --no-cache

FROM python:3.12-slim-bookworm
ENV GEM_HOME=/data \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:${PATH}"
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-wqy-zenhei libgomp1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --user-group --create-home gem \
    && install -d -o gem -g gem -m 0700 /data
WORKDIR /app
COPY --from=deps /app/.venv ./.venv
COPY --from=frontend /web/dist ./web/dist
COPY gem/ ./gem/
USER gem
EXPOSE 8765
HEALTHCHECK --interval=10s --timeout=5s --start-period=15s --retries=6 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/health', timeout=3).close()"]
CMD ["python", "-m", "uvicorn", "gem.api:app", "--host", "0.0.0.0", "--port", "8765", "--workers", "1"]
