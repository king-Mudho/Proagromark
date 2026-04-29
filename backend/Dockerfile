# ─── Stage 1: Base ────────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ─── Stage 2: Dependencies ────────────────────────────────────────────────────
FROM base AS dependencies

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# ─── Stage 3: Production ──────────────────────────────────────────────────────
FROM dependencies AS production

# Create non-root user
RUN groupadd -r proagromark && useradd -r -g proagromark proagromark

# Create required dirs
RUN mkdir -p /app/logs /app/media /app/staticfiles && \
    chown -R proagromark:proagromark /app

COPY --chown=proagromark:proagromark . .

USER proagromark

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/api/schema/ || exit 1
