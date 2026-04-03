# ── Base ──────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

WORKDIR /app

# ── Dependencies ──────────────────────────────────────────────────────────────
FROM base AS deps

COPY pyproject.toml .
RUN uv pip install --system --no-cache -e ".[dev]"

# ── Development ───────────────────────────────────────────────────────────────
FROM deps AS development

COPY . .

# Create data dirs
RUN mkdir -p /data/images /data/audio

CMD ["uvicorn", "lifedirector.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "src"]

# ── Production ────────────────────────────────────────────────────────────────
FROM deps AS production

# Non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser
RUN mkdir -p /data/images /data/audio && chown -R appuser:appuser /data

COPY --chown=appuser:appuser . .

USER appuser

CMD ["uvicorn", "lifedirector.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
